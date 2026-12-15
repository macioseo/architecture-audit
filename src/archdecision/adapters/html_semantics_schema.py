"""Auditor determinístico de HTML Semântico (landmarks, headings) e Schema.org (JSON-LD).

Opera sobre `html_snapshots` locais (sem depender de navegador ou LLM) para detectar:
- Ausência de landmarks semânticos (<main>, <nav>, <header>, <footer>) e atributo <html lang>.
- Ausência ou duplicidade de <h1> e saltos na hierarquia de headings (ex.: h1 -> h4).
- Links não rastreáveis / dependentes de JS (<a href="#">, javascript:..., elementos com onclick).
- Blocos JSON-LD (Schema.org): @types declarados, erros de sintaxe JSON, presença de author/dateModified
  e verificação básica se o autor declarado em Schema aparece no texto visível da página.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from archdecision.retrieval.lexical import fold_pt


def _extract_jsonld_items(soup: BeautifulSoup) -> tuple[list[dict[str, Any]], list[str]]:
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"JSON-LD inválido: {exc.msg} (linha {exc.lineno})")
            continue
        if isinstance(parsed, list):
            items.extend(x for x in parsed if isinstance(x, dict))
        elif isinstance(parsed, dict):
            if "@graph" in parsed and isinstance(parsed["@graph"], list):
                items.extend(x for x in parsed["@graph"] if isinstance(x, dict))
            else:
                items.append(parsed)
    return items, errors


def _collect_schema_types(items: list[dict[str, Any]]) -> list[str]:
    types: list[str] = []
    for it in items:
        t = it.get("@type")
        if isinstance(t, str):
            types.append(t)
        elif isinstance(t, list):
            types.extend(str(x) for x in t)
    return list(dict.fromkeys(types))


def _extract_schema_authors(items: list[dict[str, Any]]) -> list[str]:
    authors: list[str] = []
    for it in items:
        auth = it.get("author")
        if isinstance(auth, dict) and auth.get("name"):
            authors.append(str(auth["name"]))
        elif isinstance(auth, list):
            for a in auth:
                if isinstance(a, dict) and a.get("name"):
                    authors.append(str(a["name"]))
                elif isinstance(a, str):
                    authors.append(a)
        elif isinstance(auth, str):
            authors.append(auth)
        if it.get("@type") == "Person" and it.get("name"):
            authors.append(str(it["name"]))
    return list(dict.fromkeys(authors))


def audit_single_html_document(url: str, html: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")

    html_tag = soup.find("html")
    lang_attr = str(html_tag.get("lang") or "").strip() if html_tag else ""

    landmarks = {
        "main": soup.find("main") is not None,
        "nav": soup.find("nav") is not None,
        "header": soup.find("header") is not None,
        "footer": soup.find("footer") is not None,
    }
    missing_landmarks = [k for k, present in landmarks.items() if not present]

    # Hierarquia de headings (h1..h6)
    headings = [(int(tag.name[1]), tag.get_text(" ", strip=True)) for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]
    h1_count = sum(1 for lvl, _ in headings if lvl == 1)
    heading_skips: list[str] = []
    prev_lvl = 0
    for lvl, txt in headings:
        if prev_lvl > 0 and lvl > prev_lvl + 1:
            heading_skips.append(f"h{prev_lvl} -> h{lvl} ('{txt[:40]}')")
        prev_lvl = lvl

    # Links falsos / dependentes de JS
    uncrawlable_links: list[dict[str, str]] = []
    for a in soup.find_all("a"):
        href = str(a.get("href") or "").strip()
        if not href or href == "#" or href.lower().startswith("javascript:"):
            uncrawlable_links.append(
                {"tag": "a", "href": href or "(ausente)", "text": a.get_text(" ", strip=True)[:50]}
            )
    for elem in soup.find_all(attrs={"onclick": True}):
        if elem.name not in {"button", "input"}:
            uncrawlable_links.append(
                {"tag": elem.name, "href": "onclick", "text": elem.get_text(" ", strip=True)[:50]}
            )

    # Schema.org (JSON-LD)
    jsonld_items, jsonld_errors = _extract_jsonld_items(soup)
    schema_types = _collect_schema_types(jsonld_items)
    schema_authors = _extract_schema_authors(jsonld_items)
    has_date_modified = any("dateModified" in it or "datePublished" in it for it in jsonld_items)

    visible_folded = fold_pt(soup.get_text(" ", strip=True))
    author_visible_match = all(fold_pt(a) in visible_folded for a in schema_authors) if schema_authors else None

    issues: list[str] = []
    if not lang_attr:
        issues.append("Atributo <html lang> ausente.")
    if missing_landmarks:
        issues.append(f"Landmarks semânticos ausentes: {', '.join(missing_landmarks)}.")
    if h1_count != 1:
        issues.append(f"Contagem de <h1> fora do padrão ({h1_count} encontrados).")
    if heading_skips:
        issues.append(f"Salto na hierarquia de headings: {heading_skips[0]}.")
    if uncrawlable_links:
        issues.append(f"{len(uncrawlable_links)} link(s) não rastreável(is) (#, javascript: ou onclick).")
    if jsonld_errors:
        issues.extend(jsonld_errors)
    if not jsonld_items:
        issues.append("Nenhum bloco Schema.org (JSON-LD) encontrado.")
    elif author_visible_match is False:
        issues.append("Autor declarado no JSON-LD não aparece no texto visível da página.")

    return {
        "url": url,
        "lang": lang_attr,
        "missing_landmarks": missing_landmarks,
        "h1_count": h1_count,
        "heading_skips": heading_skips,
        "uncrawlable_links_count": len(uncrawlable_links),
        "uncrawlable_links": uncrawlable_links[:10],
        "schema_types": schema_types,
        "schema_authors": schema_authors,
        "has_date_signal": has_date_modified,
        "author_visible_match": author_visible_match,
        "jsonld_errors": jsonld_errors,
        "issues": issues,
    }


def audit_html_snapshots_directory(raw_dir: str | Path) -> dict[str, Any]:
    """Audita todos os HTMLs declarados em `html_manifest.json` dentro de `raw_dir`."""
    rdir = Path(raw_dir)
    manifest_path = rdir / "html_manifest.json"
    if not manifest_path.exists():
        return {"available": False, "pages_audited": 0, "pages": []}

    manifest: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))
    page_reports: list[dict[str, Any]] = []
    schema_type_counts: Counter[str] = Counter()
    issue_counts: Counter[str] = Counter()

    for url, rel_path in manifest.items():
        html_file = rdir / rel_path
        if not html_file.exists():
            continue
        rep = audit_single_html_document(url, html_file.read_text(encoding="utf-8"))
        page_reports.append(rep)
        for t in rep["schema_types"]:
            schema_type_counts[t] += 1
        for iss in rep["issues"]:
            issue_counts[iss.split(":")[0]] += 1

    return {
        "available": True,
        "pages_audited": len(page_reports),
        "pages_without_schema": sum(1 for r in page_reports if not r["schema_types"]),
        "pages_with_heading_skips": sum(1 for r in page_reports if r["heading_skips"]),
        "pages_with_uncrawlable_links": sum(1 for r in page_reports if r["uncrawlable_links_count"] > 0),
        "schema_types_distribution": dict(schema_type_counts),
        "top_issues": dict(issue_counts.most_common(10)),
        "pages": page_reports,
    }
