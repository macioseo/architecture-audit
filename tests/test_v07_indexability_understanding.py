"""Testes da Etapa G (v0.7.0): Indexabilidade = Entendimento (H1->H2->H3, ALT/filename e Money Pages >= Home).

Valida ADR-0005 e a diretriz global `profile/standards/seo-indexability-consensus.md`.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from archdecision.adapters.html_semantics_schema import audit_single_html_document
from archdecision.cli import run_seed_pilot
from archdecision.domain.indexability_understanding import audit_money_pages_priority
from archdecision.schemas import LinkEdgeRecord, PageRecord


def test_heading_coherence_and_image_alt_filename_context_audit():
    weak_html = """
    <!doctype html><html lang="pt-BR"><head><title>Guia SEO</title>
      <script type="application/ld+json">{"@context":"https://schema.org","@type":"Article","headline":"Guia SEO"}</script>
    </head>
    <body>
      <header><nav><a href="/">Home</a></nav></header>
      <main><article>
        <h1>Guia de Migração WordPress</h1>
        <h2>Introdução</h2>
        <img src="/uploads/IMG_99812.jpg" alt="imagem">
        <img src="/uploads/whatsapp-image-2026.jpeg" alt="">
        <img src="/uploads/checklist-redirects-301-wordpress.webp" alt="Fluxograma de validação de redirects 301 em migração WordPress">
      </article></main>
      <footer><a href="/contato">Contato</a></footer>
    </body></html>
    """
    rep = audit_single_html_document("https://site.com/guia", weak_html)
    assert len(rep["generic_or_weak_headings"]) == 1
    img_aud = rep["images_audit"]
    assert img_aud["total_editorial_images"] == 3
    assert img_aud["contextual_ok"] == 1
    assert img_aud["missing_alt"] == 1
    assert img_aud["generic_alt"] == 1
    assert img_aud["opaque_filename"] == 2


def test_money_pages_priority_flags_buried_and_underlinked_pages_vs_home():
    pages = [
        PageRecord(snapshot_id="s1", document_id="doc_home", url="https://site.com/", click_depth=0, page_role="topic_hub"),
        PageRecord(snapshot_id="s1", document_id="doc_money_bad", url="https://site.com/servico-principal", click_depth=3, page_role="service"),
        PageRecord(snapshot_id="s1", document_id="doc_money_good", url="https://site.com/consultoria-seo", click_depth=1, page_role="service"),
        PageRecord(snapshot_id="s1", document_id="doc_post1", url="https://site.com/blog/post-1", click_depth=2, page_role="guide"),
        PageRecord(snapshot_id="s1", document_id="doc_post2", url="https://site.com/blog/post-2", click_depth=2, page_role="guide"),
    ]
    edges = [
        # Home recebe 2 links; consultoria-seo recebe 2 links editoriais; servico-principal recebe 0
        LinkEdgeRecord(snapshot_id="s1", source_url="https://site.com/blog/post-1", target_url="https://site.com/", dom_zone="Header"),
        LinkEdgeRecord(snapshot_id="s1", source_url="https://site.com/blog/post-2", target_url="https://site.com/", dom_zone="Header"),
        LinkEdgeRecord(snapshot_id="s1", source_url="https://site.com/blog/post-1", target_url="https://site.com/consultoria-seo", dom_zone="Content"),
        LinkEdgeRecord(snapshot_id="s1", source_url="https://site.com/blog/post-2", target_url="https://site.com/consultoria-seo", dom_zone="Content"),
    ]

    report = audit_money_pages_priority(
        pages=pages,
        edges=edges,
        money_page_urls=[
            "https://site.com/servico-principal",
            "https://site.com/consultoria-seo",
        ],
    )
    assert report["explicit_money_pages_declared"] is True
    assert report["money_pages_count"] == 2
    assert report["critical_gaps_count"] == 1

    by_url = {i["url"]: i for i in report["items"]}
    assert by_url["https://site.com/servico-principal"]["verdict"] == "critical_priority_gap"
    assert by_url["https://site.com/consultoria-seo"]["verdict"] == "aligned_with_home_or_above"


def test_pilot_v07_architecture_map_reports_money_pages_and_image_context(tmp_path: Path):
    res = run_seed_pilot(tmp_path, snapshot_id="pilot_v7")
    arch_map = json.loads(Path(res["audit_artifacts"]["architecture_map_json"]).read_text(encoding="utf-8"))

    mp = arch_map["indexability_money_pages_priority"]
    assert mp["explicit_money_pages_declared"] is True
    assert mp["money_pages_count"] == 4
    assert mp["critical_gaps_count"] >= 1

    arch_md = Path(res["audit_artifacts"]["architecture_map_md"]).read_text(encoding="utf-8")
    assert "URLs de Valor / Money Pages" in arch_md
    assert "Indexabilidade (= Entendimento pela Máquina)" in arch_md
