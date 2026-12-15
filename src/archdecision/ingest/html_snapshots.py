"""Automação segura de `raw/html_snapshots/` e `raw/html_manifest.json`.

Contextualização de uso:
- Permite substituir a extração de embeddings via API gratuita do Gemini no Screaming Frog
  (que sofre com limites de RPM/429) por extração HTML local + embeddings Python no ArchDecision.
- `build_html_manifest_from_dir`: lê arquivos `.html` exportados pelo Screaming Frog
  (Config -> Spider -> Extraction -> Store HTML -> Bulk Export -> Web -> All Page Source)
  e gera `html_manifest.json` automaticamente via canonical, og:url ou slug em `internal_html.csv`.
- `fetch_html_snapshots`: alternativa segura (com guarda anti-SSRF e teto de 5 MB) para baixar
  HTMLs do recorte prioritário (GSC + GA4 + Money Pages) quando não foram exportados do Spider.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import pandas as pd
from bs4 import BeautifulSoup

from archdecision.domain.security import validate_safe_public_url

MAX_HTML_BYTES = 5 * 1024 * 1024


def safe_read_html_text(path: Path) -> str:
    """Lê arquivo HTML com suporte a caminhos longos no Windows (`\\\\?\\`) e fallback UTF-8."""
    target = path
    if os.name == "nt":
        resolved = str(path.resolve())
        if len(resolved) >= 245 and not resolved.startswith("\\\\?\\"):
            target = Path("\\\\?\\" + resolved)
    return target.read_text(encoding="utf-8", errors="ignore")


def _extract_url_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for link in soup.find_all("link"):
        rel = link.get("rel")
        rels = [rel] if isinstance(rel, str) else list(rel or [])
        if any(str(r).strip().lower() == "canonical" for r in rels) and link.get("href"):
            return str(link["href"]).strip()
    og = soup.find("meta", property="og:url")
    if og and og.get("content"):
        return str(og["content"]).strip()
    return ""


def _slug_hint(url: str) -> str:
    path = (urlparse(url).path or "/").strip("/")
    return path.replace("/", "_") or "home"


def build_html_manifest_from_dir(raw_dir: str | Path) -> dict[str, Any]:
    """Gera `raw/html_manifest.json` automaticamente a partir de `raw/html_snapshots/*.html`."""
    rdir = Path(raw_dir)
    html_dir = rdir / "html_snapshots"
    if not html_dir.exists():
        raise FileNotFoundError(f"Pasta não encontrada: {html_dir}")

    # Mapa opcional de slug -> URL a partir de internal_html.csv para HTMLs sem canonical
    slug_to_url: dict[str, str] = {}
    internal_csv = rdir / "internal_html.csv"
    if internal_csv.exists():
        df = pd.read_csv(internal_csv, encoding="utf-8-sig", sep=None, engine="python").fillna("")
        url_col = next((c for c in df.columns if c.strip().lower() in {"address", "url", "endereço"}), None)
        if url_col:
            for u in df[url_col].astype(str):
                u_clean = u.strip()
                if u_clean:
                    slug_to_url[_slug_hint(u_clean).lower()] = u_clean

    manifest: dict[str, str] = {}
    unmapped: list[str] = []
    for html_file in sorted(html_dir.glob("*.html")):
        try:
            content = safe_read_html_text(html_file)
        except OSError:
            unmapped.append(html_file.name)
            continue
        detected_url = _extract_url_from_html(content)
        if not detected_url:
            stem = html_file.stem.lower()
            detected_url = slug_to_url.get(stem, "")
        if detected_url:
            manifest[detected_url] = f"html_snapshots/{html_file.name}"
        else:
            unmapped.append(html_file.name)

    manifest_path = rdir / "html_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "manifest_path": str(manifest_path),
        "mapped_count": len(manifest),
        "unmapped_count": len(unmapped),
        "unmapped_files": unmapped[:20],
    }


def collect_priority_urls(
    raw_dir: str | Path,
    extra_urls: list[str] | None = None,
    max_urls: int = 150,
) -> list[str]:
    """Reúne URLs prioritárias na ordem: Money Pages -> GSC -> GA4 -> internal_html (HTTP 200)."""
    rdir = Path(raw_dir)
    ordered: list[str] = []
    seen: set[str] = set()

    def _add(u: str) -> None:
        clean = (u or "").strip()
        if clean.startswith(("http://", "https://")) and clean not in seen:
            seen.add(clean)
            ordered.append(clean)

    for u in extra_urls or []:
        _add(u)

    for fname, cols in (
        ("gsc_pages.csv", {"landing_url", "page", "url"}),
        ("ga4_landing_pages.csv", {"landing_url", "landingpageplusquerystring", "url"}),
        ("internal_html.csv", {"address", "url", "endereço"}),
    ):
        fpath = rdir / fname
        if not fpath.exists():
            continue
        df = pd.read_csv(fpath, encoding="utf-8-sig", sep=None, engine="python").fillna("")
        u_col = next((c for c in df.columns if c.strip().lower() in cols), None)
        if not u_col:
            continue
        st_col = next((c for c in df.columns if c.strip().lower() in {"status code", "código de status", "http_status"}), None)
        for rec in df.to_dict(orient="records"):
            if st_col and str(rec.get(st_col, "")).strip() not in {"", "200", "200.0"}:
                continue
            _add(str(rec[u_col]))
            if len(ordered) >= max_urls:
                return ordered
    return ordered[:max_urls]


def fetch_html_snapshots(
    raw_dir: str | Path,
    urls: list[str] | None = None,
    max_urls: int = 150,
    timeout_s: float = 10.0,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Baixa HTMLs de URLs públicas (anti-SSRF + teto 5 MB) para `raw/html_snapshots/` e gera `html_manifest.json`."""
    rdir = Path(raw_dir)
    html_dir = rdir / "html_snapshots"
    html_dir.mkdir(parents=True, exist_ok=True)

    target_urls = urls if urls is not None else collect_priority_urls(rdir, max_urls=max_urls)
    manifest: dict[str, str] = {}
    errors: list[dict[str, str]] = []

    own_client = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=timeout_s)
    try:
        for idx, url in enumerate(target_urls[:max_urls]):
            validate_safe_public_url(url, resolve_dns=client is None)
            try:
                resp = http_client.get(url)
                if resp.status_code != 200:
                    errors.append({"url": url, "error": f"HTTP {resp.status_code}"})
                    continue
                if len(resp.content) > MAX_HTML_BYTES:
                    errors.append({"url": url, "error": f"Excede teto de {MAX_HTML_BYTES} bytes"})
                    continue
                slug = _slug_hint(url)[:40]
                short_h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
                fname = f"page_{idx:03d}_{slug}_{short_h}.html"
                (html_dir / fname).write_text(resp.text, encoding="utf-8")
                manifest[url] = f"html_snapshots/{fname}"
            except Exception as exc:
                errors.append({"url": url, "error": str(exc)})
    finally:
        if own_client:
            http_client.close()

    manifest_path = rdir / "html_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "manifest_path": str(manifest_path),
        "fetched_count": len(manifest),
        "error_count": len(errors),
        "errors": errors[:20],
    }
