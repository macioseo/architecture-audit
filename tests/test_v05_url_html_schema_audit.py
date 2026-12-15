"""Testes da Etapa E (v0.5.0): Arquitetura de URLs, Facetas, Cadeias 3xx, HTML Semântico e Schema.org (JSON-LD).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from archdecision.adapters.html_semantics_schema import audit_single_html_document
from archdecision.cli import run_seed_pilot
from archdecision.domain.url_architecture import audit_url_architecture_and_facets
from archdecision.schemas import BehavioralRecord, LinkEdgeRecord, PageRecord


def test_url_architecture_detects_facet_waste_uppercase_slash_and_redirect_chains():
    pages = [
        PageRecord(
            snapshot_id="s1",
            url="https://site.com/Vagas/SEO-Tecnico?modalidade=remoto&utm_source=ads",
            http_status=200,
            indexable=True,
            page_role="facet",
            presentation_role="facet",
        ),
        PageRecord(
            snapshot_id="s1",
            url="https://site.com/guia",
            http_status=200,
            indexable=True,
        ),
        PageRecord(
            snapshot_id="s1",
            url="https://site.com/guia/",
            http_status=200,
            indexable=True,
        ),
        PageRecord(
            snapshot_id="s1",
            url="https://site.com/old-1",
            canonical_url="https://site.com/old-2",
            http_status=301,
            indexable=False,
        ),
        PageRecord(
            snapshot_id="s1",
            url="https://site.com/old-2",
            canonical_url="https://site.com/guia",
            http_status=302,
            indexable=False,
        ),
    ]
    edges = [
        LinkEdgeRecord(
            snapshot_id="s1",
            source_url="https://site.com/guia",
            target_url="https://site.com/old-1",
            anchor_text="link para 301",
            dom_zone="Content",
        )
    ]
    behavior = [
        BehavioralRecord(
            site_domain="site.com",
            landing_url="https://site.com/Vagas/SEO-Tecnico?modalidade=remoto&utm_source=ads",
            period_start="2026-11-01",
            period_end="2026-11-30",
            gsc_impressions=0,
            gsc_clicks=0,
        )
    ]

    report = audit_url_architecture_and_facets(pages, edges, behavior)
    assert report["uppercase_urls_count"] == 1
    assert len(report["trailing_slash_inconsistencies"]) == 1
    assert len(report["tracking_param_urls"]) == 1
    assert report["facet_indexable_waste_count"] == 1
    assert report["redirect_or_broken_inlinks_count"] == 1
    assert report["redirect_chains_count"] == 1


def test_html_semantics_and_schema_jsonld_audit():
    bad_html = """
    <html><head><title>Sem lang e JSON-LD quebrado</title>
      <script type="application/ld+json">{invalid json</script>
    </head>
    <body>
      <h1>Título 1</h1>
      <h4>Salto direto para H4</h4>
      <a href="#">Link falso</a>
      <span onclick="go()">Clique JS</span>
    </body></html>
    """
    rep_bad = audit_single_html_document("https://site.com/bad", bad_html)
    assert rep_bad["lang"] == ""
    assert "main" in rep_bad["missing_landmarks"]
    assert len(rep_bad["heading_skips"]) == 1
    assert rep_bad["uncrawlable_links_count"] == 2
    assert len(rep_bad["jsonld_errors"]) == 1

    good_html = """
    <!doctype html><html lang="pt-BR"><head><title>Bom</title>
      <script type="application/ld+json">
      {"@context":"https://schema.org","@type":"Article","headline":"Guia","author":{"@type":"Person","name":"José SEO Ayres"},"dateModified":"2026-11-20"}
      </script>
    </head>
    <body>
      <header><nav><a href="/home">Home</a></nav></header>
      <main><article><h1>Guia</h1><p>Por José SEO Ayres</p><h2>Passo 1</h2><p>Conteúdo.</p></article></main>
      <footer><a href="/contato">Contato</a></footer>
    </body></html>
    """
    rep_good = audit_single_html_document("https://site.com/good", good_html)
    assert rep_good["lang"] == "pt-BR"
    assert rep_good["missing_landmarks"] == []
    assert rep_good["heading_skips"] == []
    assert rep_good["uncrawlable_links_count"] == 0
    assert "Article" in rep_good["schema_types"]
    assert rep_good["author_visible_match"] is True
    assert rep_good["issues"] == []


def test_pilot_architecture_map_includes_url_facet_html_and_schema_audits(tmp_path: Path):
    res = run_seed_pilot(tmp_path, snapshot_id="pilot_v5")
    arch_map = json.loads(Path(res["audit_artifacts"]["architecture_map_json"]).read_text(encoding="utf-8"))

    assert arch_map["url_architecture_and_facets"]["redirect_or_broken_inlinks_count"] >= 1
    html_aud = arch_map["html_semantics_and_schema"]
    assert html_aud["available"] is True
    assert html_aud["pages_audited"] >= 20
    assert html_aud["schema_types_distribution"].get("Article", 0) >= 10
    assert html_aud["pages_without_schema"] >= 1  # páginas 301/404 não recebem JSON-LD
