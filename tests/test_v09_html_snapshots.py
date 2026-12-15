"""Testes da Etapa I (v0.9.0): automação de snapshots HTML e guarda anti-SSRF.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

from archdecision.ingest.html_snapshots import (
    build_html_manifest_from_dir,
    collect_priority_urls,
    fetch_html_snapshots,
)


def test_build_html_manifest_from_dir_canonical_og_and_slug_fallback(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    snaps = raw / "html_snapshots"
    snaps.mkdir(parents=True)

    (raw / "internal_html.csv").write_text(
        "Address,Status Code\nhttps://acme.com.br/servicos/seo,200\n",
        encoding="utf-8",
    )

    (snaps / "01_home.html").write_text(
        '<html><head><link rel="canonical" href="https://acme.com.br/"></head><body>Home</body></html>',
        encoding="utf-8",
    )
    (snaps / "02_sobre.html").write_text(
        '<html><head><meta property="og:url" content="https://acme.com.br/sobre"></head><body>Sobre</body></html>',
        encoding="utf-8",
    )
    (snaps / "servicos_seo.html").write_text(
        "<html><head><title>SEO</title></head><body>Sem canonical</body></html>",
        encoding="utf-8",
    )
    (snaps / "desconhecido.html").write_text(
        "<html><head><title>Orfao</title></head><body>Sem pista</body></html>",
        encoding="utf-8",
    )

    result = build_html_manifest_from_dir(raw)
    assert result["mapped_count"] == 3
    assert result["unmapped_count"] == 1
    assert result["unmapped_files"] == ["desconhecido.html"]

    manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest == {
        "https://acme.com.br/": "html_snapshots/01_home.html",
        "https://acme.com.br/sobre": "html_snapshots/02_sobre.html",
        "https://acme.com.br/servicos/seo": "html_snapshots/servicos_seo.html",
    }


def test_collect_priority_urls_orders_money_gsc_ga4_and_filters_non_200(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir(parents=True)

    (raw / "gsc_pages.csv").write_text(
        "landing_url,clicks\nhttps://acme.com.br/blog/guia,120\nhttps://acme.com.br/preco,90\n",
        encoding="utf-8",
    )
    (raw / "ga4_landing_pages.csv").write_text(
        "landing_url,sessions\nhttps://acme.com.br/contato,50\nhttps://acme.com.br/blog/guia,40\n",
        encoding="utf-8",
    )
    (raw / "internal_html.csv").write_text(
        "Address,Status Code\nhttps://acme.com.br/erro,404\nhttps://acme.com.br/sobre,200\n",
        encoding="utf-8",
    )

    urls = collect_priority_urls(raw, extra_urls=["https://acme.com.br/preco"], max_urls=10)
    assert urls == [
        "https://acme.com.br/preco",
        "https://acme.com.br/blog/guia",
        "https://acme.com.br/contato",
        "https://acme.com.br/sobre",
    ]


def test_fetch_html_snapshots_with_mock_transport_and_ssrf_guard(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir(parents=True)

    def _handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://acme.com.br/":
            return httpx.Response(200, text="<html><body><h1>Acme</h1></body></html>")
        return httpx.Response(404, text="Not Found")

    client = httpx.Client(transport=httpx.MockTransport(_handler))
    res = fetch_html_snapshots(
        raw,
        urls=["https://acme.com.br/", "https://acme.com.br/missing"],
        client=client,
    )
    assert res["fetched_count"] == 1
    assert res["error_count"] == 1
    manifest = json.loads(Path(res["manifest_path"]).read_text(encoding="utf-8"))
    assert "https://acme.com.br/" in manifest
    saved_html = raw / manifest["https://acme.com.br/"]
    assert saved_html.exists()
    assert "<h1>Acme</h1>" in saved_html.read_text(encoding="utf-8")

    with pytest.raises(ValueError):
        fetch_html_snapshots(raw, urls=["http://127.0.0.1/admin"], client=client)

    with pytest.raises(ValueError):
        fetch_html_snapshots(raw, urls=["http://169.254.169.254/latest/meta-data/"], client=client)


def test_cli_build_html_manifest_command(tmp_path: Path) -> None:
    audit_dir = tmp_path / "Acme" / "Arquitetura" / "2026-12"
    snaps = audit_dir / "raw" / "html_snapshots"
    snaps.mkdir(parents=True)
    (snaps / "home.html").write_text(
        '<html><head><link rel="canonical" href="https://acme.com.br/"></head><body>OK</body></html>',
        encoding="utf-8",
    )

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "archdecision.cli",
            "--audit-dir",
            str(audit_dir),
            "build-html-manifest",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["mapped_count"] == 1
    assert (audit_dir / "raw" / "html_manifest.json").exists()
