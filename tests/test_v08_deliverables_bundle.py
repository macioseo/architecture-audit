"""Testes da Etapa H (v0.8.0): geração e integridade do pacote de entregáveis
(Google Docs MD, DOCX formatado, Guia de Implementação, Tickets Jira e Slides PPTX).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from docx import Document as DocxDocument
from pptx import Presentation

from archdecision.cli import run_seed_pilot


def test_deliverables_bundle_generates_valid_gdocs_docx_guide_jira_and_pptx(tmp_path: Path):
    res = run_seed_pilot(tmp_path, snapshot_id="pilot_v8")
    deliv = res["deliverables"]

    gdocs_md = Path(deliv["google_docs_md"]).read_text(encoding="utf-8")
    assert "Sumário Executivo" in gdocs_md
    assert "URLs de Valor / Money Pages" in gdocs_md

    guide_md = Path(deliv["implementation_guide_md"]).read_text(encoding="utf-8")
    assert "Checklist para Engenharia / Dev" in guide_md
    assert "verify-html" in guide_md

    # Valida Tickets Jira (CSV sanitizado + JSON + MD)
    jira_list = json.loads(Path(deliv["jira_json"]).read_text(encoding="utf-8"))
    assert len(jira_list) >= 8
    keys = {t["ticket_key"] for t in jira_list}
    assert "ARCH-001" in keys
    summaries = " | ".join(t["summary"] for t in jira_list)
    assert "[Money Page]" in summaries
    assert "[Higiene de Links]" in summaries

    with Path(deliv["jira_csv"]).open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ["Issue Key", "Summary", "Issue Type", "Priority", "Component", "Labels", "Description"]
    assert len(rows) == 1 + len(jira_list)

    # Valida DOCX abre corretamente e usa a fonte Arial e paleta do template
    doc = DocxDocument(deliv["executive_docx"])
    assert len(doc.tables) >= 3
    assert doc.styles["Normal"].font.name == "Arial"
    full_docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Resumo Executivo" in full_docx_text

    # Valida PPTX tem os 16 slides (incluindo Taxonomia, Pilares, Topic Clusters, Breadcrumbs) e gráficos nativos
    prs = Presentation(deliv["executive_pptx"])
    assert len(prs.slides) == 16
    slide_texts = []
    chart_count = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                slide_texts.append(shape.text_frame.text)
            if shape.has_chart:
                chart_count += 1
    assert chart_count >= 5
    joined_slides = "\n".join(slide_texts)
    assert "Arquitetura da Informação" in joined_slides
    assert "Taxonomia & Categorias (Site)" in joined_slides
    assert "Pilares & Money Pages" in joined_slides
    assert "Topic Clusters do Blog" in joined_slides
    assert "Breadcrumbs: Visual × JSON-LD" in joined_slides
    assert "Quais são os próximos passos?" in joined_slides
    assert "Obrigado!" in joined_slides
    assert "mais de 3 meses" in joined_slides.lower()
    assert "nível gerencial" not in joined_slides.lower()

    gdocs_txt = Path(deliv["google_docs_md"]).read_text(encoding="utf-8")
    assert "Exemplos de Correções de URLs" in gdocs_txt
    assert "mais de 3 meses" in gdocs_txt.lower()
