"""Gerador do pacote completo de entregáveis de auditoria (ArchDecision).

Produz a partir de um snapshot auditado (`architecture_map` + `interventions`):
1. `google_docs_report.md`      — Relatório Markdown limpo para importação direta no Google Docs.
2. `executive_report.docx`      — Documento Word formatado com paleta e tipografia do template PDF.
3. `implementation_guide.md`    — Guia técnico-operacional de implementação por perfil e escopo.
4. `jira_tickets.csv/.json/.md` — Backlog completo de todas as lacunas arquiteturais pronto para Jira.
5. `executive_presentation.pptx`— Slides 16:9 seguindo fielmente o template PDF (cores, fontes e fluxo).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as PptxRGB
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches as PptxInches
from pptx.util import Pt as PptxPt

from archdecision.domain.security import sanitize_csv_cell
from archdecision.schemas import InterventionRecord

# Paleta extraída do template PDF de referência
HEX_ORANGE = "EA5A28"
HEX_DARK = "202935"
HEX_INK = "1F2937"
HEX_MUTED = "4B5563"
HEX_LIGHT_GRAY = "E5E7EB"
HEX_SUBTLE_BG = "F9FAFB"
HEX_AMBER = "F59E0B"
HEX_BLUE = "60A5FA"
HEX_YELLOW = "FDE047"
HEX_RED = "EF4444"
HEX_GREEN = "16A34A"
FONT_FAMILY = "Arial"


def _rgb_docx(hex_code: str) -> RGBColor:
    return RGBColor.from_string(hex_code)


def _rgb_pptx(hex_code: str) -> PptxRGB:
    return PptxRGB.from_string(hex_code)


# ---------------------------------------------------------------------------
# 1. Markdown para Google Docs (`google_docs_report.md`)
# ---------------------------------------------------------------------------
def build_google_docs_markdown(
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
    jira_tickets: list[dict[str, Any]],
) -> str:
    domain = arch_map["site_domain"]
    snap = arch_map["snapshot_id"]
    s = arch_map["summary"]
    mp = arch_map.get("indexability_money_pages_priority", {})
    url_aud = arch_map.get("url_architecture_and_facets", {})
    html_aud = arch_map.get("html_semantics_and_schema", {})
    nav_aud = arch_map.get("navigation_flow_vs_graph", {})
    ux_aud = arch_map.get("template_render_and_ux", {})
    crux_aud = arch_map.get("crux_core_web_vitals", {})
    tax = arch_map.get("taxonomy_vs_classification_vs_clusters", {})

    lines = [
        f"# Auditoria de Arquitetura da Informação & SEO — {domain}",
        "",
        f"**Snapshot:** `{snap}` · **Autor:** José SEO Ayres (`maciotaseo@gmail.com` · https://maciota.com.br)",
        "",
        "## Sumário Executivo",
        f"- **URLs HTTP 200 analisadas:** {s['total_urls_200']} (não-200: {s['non_200_urls']})",
        f"- **Páginas estratégicas sem link editorial contextual:** {s['strategic_pages_without_editorial_links']}",
        f"- **URLs de Valor (Money Pages) com lacuna crítica frente à Home:** {mp.get('critical_gaps_count', 0)} de {mp.get('money_pages_count', 0)}",
        f"- **Links internos para 3xx/4xx:** {url_aud.get('redirect_or_broken_inlinks_count', 0)} · **Facetas indexáveis sem demanda:** {url_aud.get('facet_indexable_waste_count', 0)}",
        f"- **Intervenções contextuais priorizadas:** {len(interventions)} · **Tickets estruturados (backlog):** {len(jira_tickets)}",
        "",
        "## Escopo de Evidência & Limites da Auditoria",
        "- **Verificado deterministicamente:** grafo de links por zona DOM, profundidade, status HTTP, canonical, hierarquia `H1→H2→H3`, `ALT`/filename de imagens, `JSON-LD` e URLs/facetas.",
        "- **Amostrado por template:** dependência de JS (`render_diff`), alvos táteis (Lei de Fitts / WCAG 24px) e violações automáticas ARIA (`axe-core`).",
        "- **Requer validação complementar fora do crawl:** logs do Googlebot, cobertura real de indexação no GSC, teste manual WCAG 2.2 AA (teclado + leitor de tela) e teste com usuários.",
        "",
        "## 1. Primeiro: Estrutura (URLs, Money Pages & Páginas)",
        "### 1.1 URLs de Valor / Money Pages (Peso Arquitetural >= Home)",
        f"Referência da Home/topo: **{mp.get('home_benchmark_total_inlinks', 0)}** inlinks totais · Média em páginas secundárias: **{mp.get('avg_secondary_total_inlinks', 0)}**.",
        "",
        "| URL de Valor | Profundidade | Links Editoriais | Links Totais | Veredicto |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for it in mp.get("items", []):
        if it.get("found_in_crawl", True):
            lines.append(
                f"| `{it['url']}` | {it['click_depth']} | {it['editorial_inlinks']} | {it['total_inlinks']} | `{it['verdict']}` |"
            )

    lines.extend(
        [
            "",
            "### 1.2 Higiene de URLs & Faceted Navigation",
            f"- URLs com letras maiúsculas: **{url_aud.get('uppercase_urls_count', 0)}**",
            f"- Inconsistências de trailing slash: **{len(url_aud.get('trailing_slash_inconsistencies', []))}**",
            f"- Cadeias de redirecionamento 3xx: **{url_aud.get('redirect_chains_count', 0)}**",
            f"- Facetas indexáveis com 0 cliques e <10 impressões no GSC (*crawl waste*): **{url_aud.get('facet_indexable_waste_count', 0)}**",
            "",
            "### 1.3 Exemplos de Correções de URLs (Arquitetura Ideal) & Alerta de Histórico",
            f"> **ALERTA CRÍTICO:** {url_aud.get('url_migration_risk_alert', 'URLs com histórico de desempenho, caso sejam alteradas, sofrerão queda de desempenho por mais de 3 meses.')}",
            "",
            "| URL Atual | URL Ideal Sugerida | Problema | Histórico | Recomendação |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for uex in url_aud.get("url_correction_examples", []):
        lines.append(
            f"| `{uex['current_url']}` | `{uex['ideal_url']}` | {uex['issue_type']} | {uex['performance_summary']} | {uex['recommendation']} |"
        )
    if not url_aud.get("url_correction_examples"):
        lines.append("| — | — | Nenhum desvio crítico amostrado | — | Manter monitoramento contínuo |")

    lines.extend(
        [
            "",
            "## 2. Segundo: Navegação (Links Editoriais, Taxonomia & Fluxo GA4)",
            "| URL Estratégica | Papel (GOV.UK) | Links Editoriais | Menu/Footer | Dep. Global | Diagnóstico |",
            "| :--- | :--- | :---: | :---: | :---: | :--- |",
        ]
    )
    for r in arch_map.get("question_1_strategic_findability", []):
        lines.append(
            f"| `{r['url']}` | {r['presentation_role']} | {r['editorial_inlinks']} | {r['global_nav_inlinks']} | {r['global_nav_dependency_ratio']*100:.0f}% | {r['finding']} |"
        )

    lines.extend(
        [
            "",
            f"- **Taxonomia SKOS:** {tax.get('controlled_concepts_count', 0)} conceitos aprovados · {len(tax.get('disagreements', []))} desacordo(s) entre curadoria editorial e modelo.",
        ]
    )
    if nav_aud.get("available"):
        lines.append(
            f"- **Fluxo GA4 × Grafo (`{nav_aud.get('evidence_source')}`):** `{json.dumps(nav_aud.get('summary_counts', {}), ensure_ascii=False)}`"
        )

    lines.extend(
        [
            "",
            "## 3. Terceiro: Indexabilidade (= Entendimento pela Máquina)",
        ]
    )
    if html_aud.get("available"):
        lines.extend(
            [
                f"- HTMLs auditados: **{html_aud['pages_audited']}** · Sem Schema.org (JSON-LD): **{html_aud['pages_without_schema']}**",
                f"- Saltos de heading (`h1→h3/h4`): **{html_aud['pages_with_heading_skips']}** · Headings genéricos: **{html_aud.get('pages_with_weak_headings', 0)}**",
                f"- Páginas com falha de contexto em imagens (`ALT` / `filename`): **{html_aud.get('pages_with_image_context_issues', 0)}** · Links não rastreáveis (`#`/JS): **{html_aud['pages_with_uncrawlable_links']}**",
            ]
        )
    if ux_aud.get("available"):
        lines.append(
            f"- **Dependência JS & Ergonomia (amostra):** {ux_aud.get('templates_audited', 0)} templates · Alto risco JS: **{ux_aud.get('high_js_dependency_count', 0)}** · Alvos < 44px/24px: **{ux_aud.get('total_fitts_or_wcag_target_issues', 0)}** · Violações axe/ARIA: **{ux_aud.get('total_axe_violations', 0)}**"
        )
    if crux_aud.get("available"):
        lines.append(
            f"- **Core Web Vitals (CrUX 28d):** {crux_aud.get('urls_with_crux', 0)} URLs · `poor`: **{crux_aud.get('poor_cwv_count', 0)}** · `needs_improvement`: **{crux_aud.get('needs_improvement_count', 0)}**"
        )

    # Taxonomia, Pilares & Topic Clusters (Site, Money Pages e Blog)
    tca = arch_map.get("taxonomy_and_clusters_analysis", {})
    if tca:
        stax = tca.get("site_taxonomy", {})
        bcl = tca.get("blog_clusters", {})
        lines.extend(
            [
                "",
                "## 3B. Taxonomia, Categorias, Pilares & Topic Clusters",
                f"- **Site como um Todo:** {stax.get('root_flat_pages', 0)} páginas na raiz plana (`/slug/`) · {stax.get('subdirectory_pages', 0)} em subdiretórios · {stax.get('cms_taxonomy_archives', 0)} arquivos CMS (`/categoria/`, `/autor/`, `/tag/`).",
                f"- **Blog / Editorial:** {bcl.get('total_editorial_pages', 0)} páginas editoriais, sendo **{bcl.get('disconnected_satellites', 0)} satélites desconectados** sem link contextual para as Money Pages.",
            ]
        )
        for p in stax.get("ponderation", []) + bcl.get("ponderation", []):
            lines.append(f"- **Ponderação:** {p}")

    # Breadcrumbs (Visuais vs JSON-LD BreadcrumbList por Modelo)
    bc_models = html_aud.get("breadcrumbs_by_model", {})
    if bc_models:
        lines.extend(
            [
                "",
                "## 3C. Auditoria de Breadcrumbs (Visuais no DOM × Dados Estruturados `BreadcrumbList`)",
                "| Modelo | Páginas | Breadcrumb Visual | JSON-LD `BreadcrumbList` | Alinhados | Status |",
                "| :--- | :---: | :---: | :---: | :---: | :--- |",
            ]
        )
        for m_name in ("home", "categoria", "produto", "servico", "blogpost"):
            info = bc_models.get(m_name, {})
            lines.append(
                f"| `{m_name}` | {info.get('pages_count', 0)} | {info.get('visual_present', 0)} | {info.get('schema_present', 0)} | {info.get('aligned_count', 0)} | {info.get('status', 'not_found_in_crawl')} |"
            )

    # Exemplos de Correção de Headings (1 página por modelo)
    h_examples = html_aud.get("heading_fix_examples_by_model", {})
    if h_examples or bc_models:
        lines.extend(
            [
                "",
                "## 3D. Exemplos de Correção de Headings (`H1 → H2 → H3`) por Modelo de Página",
            ]
        )
        for m_name in ("home", "categoria", "produto", "servico", "blogpost"):
            ex = h_examples.get(m_name)
            if not ex:
                lines.append(f"### Modelo `{m_name}`\n- *Não identificado neste crawl (0 URLs do modelo).*")
                continue
            cur = " | ".join(ex.get("current_headings", [])[:6]) or "Sem headings extraídos"
            rec = " | ".join(ex.get("recommended_headings", [])[:6])
            lines.extend(
                [
                    f"### Modelo `{m_name}` — `{ex['url']}`",
                    f"- **Antes (HTML atual):** `{cur}`",
                    f"- **Depois (Recomendado `H1 → H2 → H3`):** `{rec}`",
                ]
            )

    lines.extend(
        [
            "",
            "## 4. Plano de Ação Priorizado (Top Intervenções Verificáveis)",
            "| ID | Prioridade | Escopo | Origem | Destino | Relação | Âncora Sugerida |",
            "| :--- | :---: | :---: | :--- | :--- | :---: | :--- |",
        ]
    )
    for it in interventions[:20]:
        lines.append(
            f"| `{it.intervention_id}` | {it.business_priority_tier} ({it.editorial_quality_grade}) | {it.change_scope} | `{it.source_url}` | `{it.target_url}` | {it.relation_type} | {it.suggested_anchor} |"
        )

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 2. Documento Word Formatado (`executive_report.docx`) — Paleta & Fontes do PDF
# ---------------------------------------------------------------------------
def _set_cell_bg(cell: Any, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell: Any, top: int = 80, bottom: int = 80, left: int = 120, right: int = 120) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_styled_heading(doc: DocxDocument, text: str, level: int = 1) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    run.font.name = FONT_FAMILY
    run.font.bold = True
    if level == 1:
        run.font.size = Pt(18)
        run.font.color.rgb = _rgb_docx(HEX_ORANGE)
    elif level == 2:
        run.font.size = Pt(13)
        run.font.color.rgb = _rgb_docx(HEX_DARK)
    else:
        run.font.size = Pt(11)
        run.font.color.rgb = _rgb_docx(HEX_ORANGE)


def _add_body_paragraph(doc: DocxDocument, text: str, bold_prefix: str = "") -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = FONT_FAMILY
        r_pre.font.size = Pt(10.5)
        r_pre.font.bold = True
        r_pre.font.color.rgb = _rgb_docx(HEX_INK)
    run = p.add_run(text)
    run.font.name = FONT_FAMILY
    run.font.size = Pt(10.5)
    run.font.color.rgb = _rgb_docx(HEX_MUTED)


def _add_styled_table(doc: DocxDocument, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = table.rows[0].cells
    for idx, h in enumerate(headers):
        _set_cell_bg(hdr_cells[idx], HEX_DARK)
        _set_cell_margins(hdr_cells[idx])
        p = hdr_cells[idx].paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(h)
        run.font.name = FONT_FAMILY
        run.font.size = Pt(9.5)
        run.font.bold = True
        run.font.color.rgb = _rgb_docx("FFFFFF")

    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = HEX_SUBTLE_BG if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            _set_cell_bg(row_cells[c_idx], bg)
            _set_cell_margins(row_cells[c_idx])
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(val))
            run.font.name = FONT_FAMILY
            run.font.size = Pt(9)
            run.font.color.rgb = _rgb_docx(HEX_INK)


def write_executive_docx(
    output_path: Path,
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
    jira_tickets: list[dict[str, Any]],
) -> None:
    doc = DocxDocument()
    normal = doc.styles["Normal"]
    normal.font.name = FONT_FAMILY
    normal.font.size = Pt(10.5)

    # Faixa de Capa com cor laranja exata do template (#EA5A28)
    cover_tbl = doc.add_table(rows=1, cols=1)
    cover_cell = cover_tbl.rows[0].cells[0]
    _set_cell_bg(cover_cell, HEX_ORANGE)
    _set_cell_margins(cover_cell, top=320, bottom=320, left=280, right=280)
    p_brand = cover_cell.paragraphs[0]
    r_brand = p_brand.add_run("AUDITORIA DE ARQUITETURA DA INFORMAÇÃO")
    r_brand.font.name = FONT_FAMILY
    r_brand.font.size = Pt(10)
    r_brand.font.bold = True
    r_brand.font.color.rgb = _rgb_docx("FFFFFF")

    p_title = cover_cell.add_paragraph()
    p_title.paragraph_format.space_before = Pt(8)
    p_title.paragraph_format.space_after = Pt(6)
    r_title = p_title.add_run(f"Diagnóstico & Plano de Ação — {arch_map['site_domain']}")
    r_title.font.name = FONT_FAMILY
    r_title.font.size = Pt(22)
    r_title.font.bold = True
    r_title.font.color.rgb = _rgb_docx("FFFFFF")

    p_meta = cover_cell.add_paragraph()
    r_meta = p_meta.add_run(
        f"Snapshot: {arch_map['snapshot_id']}  |  Autor: José SEO Ayres (maciota.com.br)"
    )
    r_meta.font.name = FONT_FAMILY
    r_meta.font.size = Pt(10)
    r_meta.font.color.rgb = _rgb_docx("FFFFFF")

    s = arch_map["summary"]
    mp = arch_map.get("indexability_money_pages_priority", {})
    url_aud = arch_map.get("url_architecture_and_facets", {})
    html_aud = arch_map.get("html_semantics_and_schema", {})

    _add_styled_heading(doc, "1. Resumo Executivo", level=1)
    _add_body_paragraph(
        doc,
        "A auditoria combina recuperação semântica por seção, grafo real de links internos, "
        "fluxo comportamental (GSC + GA4) e entendimento pela máquina (H1→H2→H3, imagens e Schema.org).",
    )
    _add_styled_table(
        doc,
        ["Indicador", "Valor Medido", "Leitura Executiva"],
        [
            ["URLs HTTP 200 analisadas", str(s["total_urls_200"]), f"Não-200: {s['non_200_urls']}"],
            ["Páginas estratégicas sem link editorial", str(s["strategic_pages_without_editorial_links"]), "Dependem apenas de menu/footer ou órfãs"],
            ["Money Pages com lacuna crítica (>= Home)", f"{mp.get('critical_gaps_count', 0)} / {mp.get('money_pages_count', 0)}", f"Referência Home: {mp.get('home_benchmark_total_inlinks', 0)} inlinks"],
            ["Links internos para 3xx / 4xx", str(url_aud.get("redirect_or_broken_inlinks_count", 0)), "Desperdício de rastreamento e quebra de fluxo"],
            ["Intervenções verificáveis priorizadas", str(len(interventions)), f"Backlog Jira completo: {len(jira_tickets)} tickets"],
        ],
    )

    _add_styled_heading(doc, "2. Primeiro: Estrutura (URLs de Valor & Páginas)", level=1)
    mp_rows = [
        [
            it["url"],
            str(it.get("click_depth", "—")),
            str(it.get("editorial_inlinks", 0)),
            str(it.get("total_inlinks", 0)),
            it.get("verdict", it.get("status", "")),
        ]
        for it in mp.get("items", [])
    ]
    if mp_rows:
        _add_styled_table(
            doc,
            ["URL de Valor (Money Page)", "Profundidade", "Links Editoriais", "Links Totais", "Veredicto"],
            mp_rows,
        )

    _add_styled_heading(doc, "2B. Exemplos de Correção de URLs (Arquitetura Ideal) & Alerta (> 3 meses)", level=2)
    _add_body_paragraph(
        doc,
        url_aud.get(
            "url_migration_risk_alert",
            "URLs com histórico de desempenho, caso sejam alteradas, sofrerão queda de desempenho por mais de 3 meses.",
        ),
        bold_prefix="ALERTA CRÍTICO: ",
    )
    uex_rows = [
        [
            uex["current_url"],
            uex["ideal_url"],
            uex["issue_type"],
            uex["performance_summary"],
            uex["recommendation"],
        ]
        for uex in url_aud.get("url_correction_examples", [])
    ]
    if uex_rows:
        _add_styled_table(
            doc,
            ["URL Atual", "URL Ideal Sugerida", "Desvio", "Histórico GSC/GA4", "Recomendação"],
            uex_rows,
        )

    _add_styled_heading(doc, "3. Segundo: Navegação & Caminhos Estratégicos", level=1)
    nav_rows = [
        [
            r["url"],
            r["presentation_role"],
            str(r["editorial_inlinks"]),
            str(r["global_nav_inlinks"]),
            f"{r['global_nav_dependency_ratio']*100:.0f}%",
            r["finding"],
        ]
        for r in arch_map.get("question_1_strategic_findability", [])[:12]
    ]
    if nav_rows:
        _add_styled_table(
            doc,
            ["URL Estratégica", "Papel (GOV.UK)", "Editoriais", "Menu/Footer", "Dep. Global", "Diagnóstico"],
            nav_rows,
        )

    _add_styled_heading(doc, "4. Terceiro: Indexabilidade (= Entendimento pela Máquina)", level=1)
    if html_aud.get("available"):
        _add_body_paragraph(
            doc,
            f"HTMLs auditados: {html_aud['pages_audited']} | Sem Schema.org: {html_aud['pages_without_schema']} | "
            f"Saltos de heading: {html_aud['pages_with_heading_skips']} | Headings genéricos: {html_aud.get('pages_with_weak_headings', 0)} | "
            f"Páginas com falha de contexto em imagens (ALT/filename): {html_aud.get('pages_with_image_context_issues', 0)}.",
            bold_prefix="Diagnóstico Semântico: ",
        )

    bc_models = html_aud.get("breadcrumbs_by_model", {})
    if bc_models:
        _add_styled_heading(doc, "4B. Breadcrumbs (Visuais × JSON-LD) & Correções de Headings por Modelo", level=2)
        bc_rows = [
            [
                m_name,
                bc_models.get(m_name, {}).get("pages_count", 0),
                bc_models.get(m_name, {}).get("visual_present", 0),
                bc_models.get(m_name, {}).get("schema_present", 0),
                bc_models.get(m_name, {}).get("aligned_count", 0),
                bc_models.get(m_name, {}).get("status", "not_found_in_crawl"),
            ]
            for m_name in ("home", "categoria", "produto", "servico", "blogpost")
        ]
        _add_styled_table(
            doc,
            ["Modelo", "Páginas", "Visual (DOM)", "JSON-LD", "Alinhados", "Status"],
            bc_rows,
        )

    h_examples = html_aud.get("heading_fix_examples_by_model", {})
    if h_examples:
        ex_rows = []
        for m_name in ("home", "categoria", "produto", "servico", "blogpost"):
            ex = h_examples.get(m_name)
            if not ex:
                ex_rows.append([m_name, "—", "Não identificado neste crawl", "—"])
            else:
                ex_rows.append(
                    [
                        m_name,
                        ex["url"].replace(f"https://{arch_map['site_domain']}", "").replace(f"http://{arch_map['site_domain']}", "") or "/",
                        " | ".join(ex.get("current_headings", [])[:4]),
                        " | ".join(ex.get("recommended_headings", [])[:4]),
                    ]
                )
        _add_styled_table(
            doc,
            ["Modelo", "URL Exemplo", "Headings Atuais (Antes)", "Headings Recomendados (Depois)"],
            ex_rows,
        )

    _add_styled_heading(doc, "5. Próximos Passos & Backlog Priorizado", level=1)
    int_rows = [
        [
            it.intervention_id,
            f"{it.business_priority_tier} ({it.editorial_quality_grade})",
            it.change_scope,
            it.source_url.replace(f"https://{arch_map['site_domain']}", ""),
            it.target_url.replace(f"https://{arch_map['site_domain']}", ""),
            it.suggested_anchor,
        ]
        for it in interventions[:15]
    ]
    if int_rows:
        _add_styled_table(
            doc,
            ["ID", "Prioridade", "Escopo", "Origem", "Destino", "Âncora Sugerida"],
            int_rows,
        )

    doc.save(str(output_path))


# ---------------------------------------------------------------------------
# 3. Guia de Implementação (`implementation_guide.md`)
# ---------------------------------------------------------------------------
def build_implementation_guide_markdown(
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
    jira_tickets: list[dict[str, Any]],
) -> str:
    domain = arch_map["site_domain"]
    lines = [
        f"# Guia Prático de Implementação — {domain} (`{arch_map['snapshot_id']}`)",
        "",
        "**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · https://maciota.com.br)",
        "",
        "## Ordem de Execução Recomendada",
        "1. **Sprint 1 — Correções Estruturais & Impedimentos Técnicos** (links para `3xx`/`4xx`, Money Pages enterradas, facetas com *crawl waste*, dependência JS crítica).",
        "2. **Sprint 2 — Padrões de Template** (`H1→H2→H3`, `JSON-LD` dinâmico, `ALT` + `filename` de imagens, alvos táteis >= 44px e links contextuais recorrentes).",
        "3. **Sprint 3 — Intervenções Editoriais Pontuais & Medição** (inserção de links contextuais parágrafo a parágrafo + verificação pós-publicação + experimento).",
        "",
        "## 1. Checklist para Engenharia / Dev",
        "- Corrigir imediatamente links internos apontando para `301`/`404` trocando o `href` direto pela URL final `HTTP 200`.",
        "- Garantir que `H1` único represente o tema central da página no template, removendo `H2`/`H5` decorativos de carrinho, newsletter ou barra lateral.",
        "- Aplicar `noindex,follow` + canonical para o hub pai nas facetas sem demanda orgânica.",
        "- **ALERTA DE MIGRAÇÃO (> 3 meses):** nunca alterar o endereço de URLs com histórico de desempenho (GSC/GA4) sem necessidade extrema, pois a alteração provoca queda de desempenho por **mais de 3 meses**.",
        "- Incluir `JSON-LD` (`Article`, `Person`, `Organization`, `BreadcrumbList`, `Service`/`Product`) refletindo apenas autoria e datas visíveis na página.",
        "- Garantir botões e CTAs primários com altura mínima de `44px` e `<a>` rastreáveis com `href` real (nunca `<span onclick>` ou `href='#'`).",
        "- Implementar **breadcrumbs visuais (`<nav aria-label='breadcrumb'>`) espelhados com `BreadcrumbList` em JSON-LD** em categorias, produtos, serviços e blogposts.",
        "",
        "## 2. Checklist para Conteúdo / Editorial",
        "- Revisar a árvore `H1 → H2 → H3`: cada `H2` deve detalhar o `H1`, e cada `H3` deve especificar o seu `H2` (substituir títulos genéricos como *Introdução* ou *Saiba mais*).",
        "- Nomear arquivos de imagem de forma descritiva antes do upload (`checklist-redirects-301.webp`) e preencher `ALT text` contextualizando a imagem no tema da seção.",
        "- Ao inserir cada link contextual da tabela abaixo, manter âncora natural descritiva e **não alterar** o parágrafo fora da janela combinada.",
        "",
        "## 3. Verificação Pós-Publicação e Medição",
        "Após publicar o lote em produção, confirme no HTML renderizado:",
        "```powershell",
        "$env:PYTHONPATH = \"src\"",
        "python -m archdecision.cli --root . verify-html --intervention-id <INTERVENTION_ID> --live",
        "```",
        "",
        "## 4. Detalhamento das Intervenções da Fila",
    ]
    for it in interventions:
        lines.extend(
            [
                f"### `{it.intervention_id}` · [{it.business_priority_tier}] Escopo `{it.change_scope}` — `{it.intervention_type}`",
                f"- **Onde agir:** `{it.source_url}` → região `{it.page_region}`",
                f"- **Problema:** {it.observed_problem}",
                f"- **Ação exata:** inserir/atualizar `<a href=\"{it.target_url}\">{it.suggested_anchor}</a>` (relação: `{it.relation_type}`).",
                f"- **Alternativa descartada:** {it.discarded_alternative}",
                f"- **Validação:** {it.measurement_plan.early_signal}",
                "",
            ]
        )
    lines.append(f"_Total de tickets Jira vinculados a este guia: {len(jira_tickets)}._")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 4. Tickets Jira Completos de Todas as Lacunas Arquiteturais
# ---------------------------------------------------------------------------
def build_jira_tickets(
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
) -> list[dict[str, Any]]:
    domain = arch_map["site_domain"]
    snap = arch_map["snapshot_id"]
    tickets: list[dict[str, Any]] = []
    seq = 1

    def _add_ticket(
        summary: str,
        priority: str,
        issue_type: str,
        component: str,
        labels: list[str],
        context: str,
        evidence: str,
        action: str,
        discarded: str,
        acceptance: list[str],
    ) -> None:
        nonlocal seq
        key = f"ARCH-{seq:03d}"
        seq += 1
        desc = (
            f"h3. Contexto & Problema ({domain} / {snap})\n{context}\n\n"
            f"h3. Evidência Coletada\n{evidence}\n\n"
            f"h3. Ação Proposta\n{action}\n\n"
            f"h3. Alternativa Descartada\n{discarded}\n\n"
            f"h3. Critérios de Aceite & Validação\n"
            + "\n".join(f"* {c}" for c in acceptance)
        )
        tickets.append(
            {
                "ticket_key": key,
                "summary": summary,
                "issue_type": issue_type,
                "priority": priority,
                "component": component,
                "labels": ",".join(labels),
                "description": desc,
            }
        )

    # 1) Lacunas em URLs de Valor / Money Pages (>= Home)
    mp = arch_map.get("indexability_money_pages_priority", {})
    for item in mp.get("items", []):
        if item.get("issues"):
            _add_ticket(
                summary=f"[Money Page] Elevar peso arquitetural e links internos para {item['url']}",
                priority="Highest" if "critical" in str(item.get("verdict", item.get("status", ""))) else "High",
                issue_type="Story",
                component="Arquitetura & Linkagem Interna",
                labels=["money-page", "indexability-understanding", "seo-architecture"],
                context="URL de valor/dinheiro declarada para o negócio está com peso estrutural inferior ao necessário frente à Home e páginas secundárias.",
                evidence=f"Profundidade: {item.get('click_depth', '—')} | Links editoriais: {item.get('editorial_inlinks', 0)} | Totais: {item.get('total_inlinks', 0)} | Achados: {'; '.join(item['issues'])}",
                action="Aproximar a URL para profundidade <= 2 a partir da Home/hubs e adicionar links contextuais a partir das páginas de guia/comparativo do mesmo cluster.",
                discarded="Apenas adicionar link no rodapé sem contexto editorial — descartado pois dependência global não transfere contexto semântico suficiente.",
                acceptance=[
                    "click_depth <= 2 confirmado em novo crawl do Screaming Frog.",
                    "Pelo menos 3 links editoriais contextuais ativos (HTTP 200).",
                    "Verificação semântica mantida na aba Mapa & Taxonomia.",
                ],
            )

    # 2) Links internos apontando para 3xx / 4xx e Cadeias 3xx
    url_aud = arch_map.get("url_architecture_and_facets", {})
    if url_aud.get("redirect_or_broken_inlinks_count", 0) > 0:
        sample = url_aud.get("redirect_or_broken_inlinks", [])[:8]
        _add_ticket(
            summary=f"[Higiene de Links] Corrigir {url_aud['redirect_or_broken_inlinks_count']} link(s) internos apontando para 3xx/4xx",
            priority="Highest",
            issue_type="Bug",
            component="Engenharia / Conteúdo",
            labels=["crawl-hygiene", "redirect-fix", "broken-links"],
            context="Existem links internos no site apontando para URLs que redirecionam (301/302) ou retornam erro (4xx/5xx).",
            evidence="Amostra: " + "; ".join(f"{e['source_url']} -> {e['target_url']} (HTTP {e['target_http_status']})" for e in sample),
            action="Substituir o href de cada link listado diretamente pela URL canônica final HTTP 200.",
            discarded="Deixar o redirect 301 absorver indefinidamente — descartado por desperdiçar crawl budget e degradar latência de navegação.",
            acceptance=[
                "Zero links internos apontando para HTTP != 200 no próximo crawl.",
                "Validado via verify-html em cada seção alterada.",
            ],
        )

    # 3) Facetas indexáveis sem demanda (Crawl Waste)
    if url_aud.get("facet_indexable_waste_count", 0) > 0:
        _add_ticket(
            summary=f"[Faceted Navigation] Conter {url_aud['facet_indexable_waste_count']} faceta(s) indexáveis sem demanda (crawl waste)",
            priority="High",
            issue_type="Task",
            component="Engenharia / SEO Técnico",
            labels=["faceted-navigation", "crawl-budget"],
            context="URLs de filtro/faceta estão indexáveis apesar de não possuírem demanda orgânica mensurável no GSC.",
            evidence=json.dumps(url_aud.get("facet_indexable_waste", [])[:5], ensure_ascii=False),
            action="Aplicar meta robots noindex,follow e canonical apontando para o hub pai nas facetas puramente combinatórias sem demanda.",
            discarded="Bloquear tudo em robots.txt antes de remover do índice — descartado pois impede o Googlebot de ler o noindex.",
            acceptance=[
                "Facetas marcadas como Non-Indexable no Screaming Frog.",
                "Hub pai preservado como único destino indexável no modo SEO.",
            ],
        )

    # 4) Lacunas de HTML Semântico, Headings H1->H2->H3, Imagens ALT/filename e Schema.org
    html_aud = arch_map.get("html_semantics_and_schema", {})
    if html_aud.get("available"):
        if html_aud.get("pages_with_heading_skips", 0) > 0 or html_aud.get("pages_with_weak_headings", 0) > 0:
            _add_ticket(
                summary="[Entendimento HTML] Corrigir hierarquia H1->H2->H3 e headings genéricos nos templates",
                priority="High",
                issue_type="Story",
                component="Frontend / Editorial",
                labels=["semantic-html", "headings", "indexability-understanding"],
                context="Templates apresentam saltos de heading (ex.: h1->h4) ou subtítulos genéricos que não especificam o tema do pai.",
                evidence=f"Saltos: {html_aud.get('pages_with_heading_skips', 0)} página(s) | Headings genéricos: {html_aud.get('pages_with_weak_headings', 0)} página(s).",
                action="Padronizar H1 único como tema geral, H2 desdobrando o H1 e H3 especificando o H2; trocar headings decorativos de sidebar/carrinho por <span>/<p>.",
                discarded="Estilizar apenas via CSS mantendo tags H2/H5 erradas — descartado porque bots leem a árvore DOM semântica, não o tamanho da fonte.",
                acceptance=[
                    "Zero saltos de heading na auditoria html_semantics_schema.",
                    "H1 único por template validado.",
                ],
            )
        if html_aud.get("pages_with_image_context_issues", 0) > 0:
            _add_ticket(
                summary=f"[Imagens & Contexto] Corrigir ALT text e nomes de arquivo em {html_aud['pages_with_image_context_issues']} página(s)",
                priority="Medium",
                issue_type="Task",
                component="Editorial / CMS",
                labels=["image-seo", "accessibility", "indexability-understanding"],
                context="Imagens editoriais com ALT ausente/genérico ou filename opaco (ex.: IMG_XXXX) reduzem o entendimento da máquina e a acessibilidade.",
                evidence=f"Páginas afetadas: {html_aud['pages_with_image_context_issues']}.",
                action="Renomear arquivos com slug descritivo alinhado ao conteúdo e preencher ALT descrevendo o contexto visual da imagem na seção.",
                discarded="Preencher ALT com lista de palavras-chave — descartado por violar acessibilidade e diretrizes de busca.",
                acceptance=["Zero imagens editoriais com filename opaco ou ALT vazio/genérico."],
            )
        if html_aud.get("pages_without_schema", 0) > 0:
            _add_ticket(
                summary=f"[Schema.org] Implementar JSON-LD consistente em {html_aud['pages_without_schema']} página(s) sem marcação",
                priority="Medium",
                issue_type="Story",
                component="Engenharia / Backend",
                labels=["schema-org", "json-ld", "eeat"],
                context="Páginas sem JSON-LD deixam de fornecer representação explícita de entidade, autoria e tipo de conteúdo para buscadores e LLMs.",
                evidence=f"Páginas sem Schema.org: {html_aud['pages_without_schema']} de {html_aud['pages_audited']}.",
                action="Emitir JSON-LD no template (Article/Service/Product/BreadcrumbList/Person) espelhando estritamente autor e data visíveis na página.",
                discarded="Injetar propriedades ocultas não visíveis no HTML — descartado por risco de violação de diretrizes de dados estruturados.",
                acceptance=["JSON-LD válido sem erros de sintaxe e author_visible_match=true."],
            )

    # 4B) Lacunas de Breadcrumbs (Visual vs JSON-LD) por modelo
    bc_models = html_aud.get("breadcrumbs_by_model", {})
    bc_gaps = [m for m, info in bc_models.items() if m != "home" and info.get("status") == "visual_or_schema_gap"]
    if bc_gaps:
        _add_ticket(
            summary=f"[Breadcrumbs] Alinhar breadcrumb visual e JSON-LD BreadcrumbList nos modelos: {', '.join(bc_gaps)}",
            priority="High",
            issue_type="Task",
            component="Template / Schema.org",
            labels=["breadcrumbs", "json-ld", "navigation"],
            context="Modelos de página possuem divergência entre breadcrumb visual renderizado no HTML e dados estruturados BreadcrumbList.",
            evidence="; ".join(
                f"{m}: {bc_models[m]['visual_present']}/{bc_models[m]['pages_count']} visuais, {bc_models[m]['schema_present']}/{bc_models[m]['pages_count']} JSON-LD"
                for m in bc_gaps
            ),
            action="Renderizar <nav aria-label='breadcrumb'> visível refletindo a taxonomia oficial e espelhar os mesmos níveis em BreadcrumbList JSON-LD.",
            discarded="Manter apenas BreadcrumbList oculto no JSON-LD sem trilha visual — descartado por prejudicar orientação do usuário e consistência.",
            acceptance=[
                "100% das páginas de categoria, produto, serviço e blogpost com breadcrumb visual e JSON-LD alinhados.",
            ],
        )

    # 5) Dependência JS, Ergonomia Fitts/ARIA e CrUX
    ux_aud = arch_map.get("template_render_and_ux", {})
    if ux_aud.get("available") and (
        ux_aud.get("high_js_dependency_count", 0) > 0
        or ux_aud.get("total_fitts_or_wcag_target_issues", 0) > 0
        or ux_aud.get("total_axe_violations", 0) > 0
    ):
        _add_ticket(
            summary="[UX / JS / Acessibilidade] Reduzir dependência JS, ajustar alvos >= 44px e corrigir ARIA",
            priority="High",
            issue_type="Story",
            component="Frontend / Design System",
            labels=["js-rendering", "fitts-law", "accessibility", "aria"],
            context="Amostragem de templates detectou conteúdo/links dependentes de JS no cliente, alvos táteis pequenos ou barreiras de teclado/ARIA.",
            evidence=f"Templates alto risco JS: {ux_aud.get('high_js_dependency_count', 0)} | Alvos < 44px/24px: {ux_aud.get('total_fitts_or_wcag_target_issues', 0)} | Violações axe: {ux_aud.get('total_axe_violations', 0)}.",
            action="Garantir SSR/HTML inicial para conteúdo e links principais; ajustar CTAs primários para >= 44px; usar <button>/<a href> nativos.",
            discarded="Confiar apenas em renderização client-side — descartado pelo risco de indexação parcial e maior latência INP/LCP.",
            acceptance=["js_dependency_risk <= medium nos templates comerciais", "Zero alvos primários < 44px e zero violações axe críticas."],
        )

    crux_aud = arch_map.get("crux_core_web_vitals", {})
    if crux_aud.get("available") and crux_aud.get("poor_cwv_count", 0) > 0:
        _add_ticket(
            summary=f"[Core Web Vitals] Otimizar {crux_aud['poor_cwv_count']} URL(s) com status CrUX 'poor'",
            priority="High",
            issue_type="Story",
            component="Performance Web",
            labels=["cwv", "crux", "lcp-inp-cls"],
            context="Dados reais de campo (CrUX 28 dias) mostram páginas com LCP > 4s, INP > 500ms ou CLS > 0.25.",
            evidence=json.dumps([r for r in crux_aud.get("records", []) if r["overall_cwv"] == "poor"][:5], ensure_ascii=False),
            action="Priorizar imagem LCP (fetchpriority=high), quebrar long tasks de JS para INP e reservar dimensões de mídia/ads para CLS.",
            discarded="Otimizar apenas nota sintética local sem olhar CrUX — descartado pois usuários reais refletem o p75 de campo.",
            acceptance=["Transição de 'poor' para 'good' ou 'needs_improvement' na janela de 28 dias do CrUX."],
        )

    # 6) Taxonomia SKOS & Fluxo GA4
    tax = arch_map.get("taxonomy_vs_classification_vs_clusters", {})
    if tax.get("disagreements"):
        _add_ticket(
            summary=f"[Taxonomia SKOS] Revisar {len(tax['disagreements'])} desacordo(s) entre curadoria editorial e modelo",
            priority="Medium",
            issue_type="Task",
            component="Arquitetura de Informação",
            labels=["skos-taxonomy", "editorial-governance"],
            context="Páginas sem conceito editorial aprovado ou com divergência entre vocabulário da página e taxonomia controlada.",
            evidence=json.dumps(tax["disagreements"][:5], ensure_ascii=False),
            action="Revisar sugestões na aba Mapa & Taxonomia SKOS da Web UI e aprovar ou rejeitar editorialmente.",
            discarded="Sobrescrever taxonomia automaticamente via clustering — descartado conforme ADR-0003.",
            acceptance=["Zero desacordos pendentes de revisão editorial no snapshot."],
        )

    nav_aud = arch_map.get("navigation_flow_vs_graph", {})
    if nav_aud.get("available") and nav_aud.get("summary_counts", {}).get("clicked_but_dead_end", 0) > 0:
        dead_ends = [f for f in nav_aud.get("findings", []) if f["diagnosis"] == "clicked_but_dead_end"]
        _add_ticket(
            summary=f"[Jornada GA4] Corrigir {len(dead_ends)} transição(ões) clicadas que terminam em abandono",
            priority="High",
            issue_type="Story",
            component="CRO / Conteúdo",
            labels=["ga4-flow", "conversion-journey"],
            context="Usuários clicam no caminho oferecido, mas abandonam no destino sem avançar para eventos-chave.",
            evidence=json.dumps(dead_ends[:5], ensure_ascii=False),
            action="Alinhar promessa do trecho de origem ao destino e adicionar provas (casos, metodologia) + próximo passo claro no destino.",
            discarded="Apenas remover o link sem oferecer alternativa — descartado pois a demanda pelo próximo passo existe.",
            acceptance=["Queda do bounce_rate no destino e aumento de downstream_key_events no GA4."],
        )

    # 7) Tickets das intervenções contextuais priorizadas (P1/P2)
    for it in interventions:
        if it.business_priority_tier not in {"P1", "P2"}:
            continue
        prio_jira = "High" if it.business_priority_tier == "P1" else "Medium"
        _add_ticket(
            summary=f"[{it.change_scope.upper()}] {it.intervention_type}: {it.source_url.split('/')[-1]} -> {it.target_url.split('/')[-1]}",
            priority=prio_jira,
            issue_type="Task",
            component="Conteúdo / Linkagem Contextual",
            labels=[it.change_scope, it.relation_type, it.eligibility_mode],
            context=it.observed_problem,
            evidence=f"Qualidade editorial: {it.editorial_quality_grade} ({it.editorial_quality_score:.2f}) | Negócio: {it.business_priority_tier} ({it.business_priority_score:.2f}) | Região: {it.page_region}",
            action=f"Inserir/corrigir link para {it.target_url} com âncora '{it.suggested_anchor}'. {it.rationale}",
            discarded=it.discarded_alternative,
            acceptance=[
                f"Link presente na seção '{it.heading_path}' com âncora compatível (verify-html PASS).",
                it.measurement_plan.early_signal,
            ],
        )

    return tickets


def export_jira_artifacts(output_dir: Path, tickets: list[dict[str, Any]]) -> dict[str, str]:
    csv_path = output_dir / "jira_tickets.csv"
    json_path = output_dir / "jira_tickets.json"
    md_path = output_dir / "jira_tickets.md"

    json_path.write_text(json.dumps(tickets, indent=2, ensure_ascii=False), encoding="utf-8")

    headers = ["Issue Key", "Summary", "Issue Type", "Priority", "Component", "Labels", "Description"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        for t in tickets:
            row = [
                t["ticket_key"],
                t["summary"],
                t["issue_type"],
                t["priority"],
                t["component"],
                t["labels"],
                t["description"],
            ]
            writer.writerow([sanitize_csv_cell(v) for v in row])

    md_lines = [f"# Backlog de Tickets Jira ({len(tickets)} itens)", ""]
    for t in tickets:
        md_lines.extend(
            [
                f"## {t['ticket_key']} — {t['summary']}",
                f"- **Tipo:** {t['issue_type']} · **Prioridade:** {t['priority']} · **Componente:** {t['component']} · **Labels:** `{t['labels']}`",
                "",
                t["description"],
                "",
                "---",
                "",
            ]
        )
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    return {"jira_csv": str(csv_path), "jira_json": str(json_path), "jira_md": str(md_path)}


# ---------------------------------------------------------------------------
# 5. Apresentação de Slides (`executive_presentation.pptx`) — Template PDF
# ---------------------------------------------------------------------------
def _set_slide_bg(slide: Any, hex_color: str) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = _rgb_pptx(hex_color)


def _add_textbox(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    font_size: int = 14,
    bold: bool = False,
    color_hex: str = HEX_INK,
    align: PP_ALIGN = PP_ALIGN.LEFT,
) -> Any:
    box = slide.shapes.add_textbox(PptxInches(left), PptxInches(top), PptxInches(width), PptxInches(height))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = FONT_FAMILY
    run.font.size = PptxPt(font_size)
    run.font.bold = bold
    run.font.color.rgb = _rgb_pptx(color_hex)
    return box


def _add_template_header(slide: Any, title: str, subtitle: str, brand: str = "ARCHDECISION") -> None:
    _add_textbox(slide, 0.7, 0.35, 4.0, 0.35, brand, font_size=11, bold=False, color_hex=HEX_ORANGE)
    _add_textbox(slide, 0.7, 0.75, 11.8, 0.75, title, font_size=34, bold=True, color_hex=HEX_ORANGE)
    _add_textbox(slide, 0.7, 1.55, 11.8, 0.45, subtitle, font_size=15, bold=True, color_hex=HEX_INK)


def _add_kpi_card(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    value: str,
    label: str,
    accent_hex: str = HEX_ORANGE,
) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(left), PptxInches(top), PptxInches(width), PptxInches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = _rgb_pptx(HEX_SUBTLE_BG)
    card.line.color.rgb = _rgb_pptx(HEX_LIGHT_GRAY)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(left + 0.12), PptxInches(top + 0.1), PptxInches(width - 0.24), PptxInches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = _rgb_pptx(accent_hex)
    bar.line.fill.background()

    _add_textbox(slide, left + 0.12, top + 0.24, width - 0.24, 0.55, value, font_size=26, bold=True, color_hex=accent_hex, align=PP_ALIGN.CENTER)
    _add_textbox(slide, left + 0.12, top + 0.82, width - 0.24, height - 0.9, label, font_size=11, bold=False, color_hex=HEX_INK, align=PP_ALIGN.CENTER)


def _add_native_chart(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    categories: list[str],
    series_list: list[tuple[str, list[float], str]],
    chart_type: Any = XL_CHART_TYPE.COLUMN_CLUSTERED,
    title: str = "",
) -> None:
    chart_data = CategoryChartData()
    chart_data.categories = categories or ["Sem dados"]
    for s_name, vals, _ in series_list:
        chart_data.add_series(s_name, vals or [0])

    graphic_frame = slide.shapes.add_chart(
        chart_type, PptxInches(left), PptxInches(top), PptxInches(width), PptxInches(height), chart_data
    )
    chart = graphic_frame.chart
    chart.has_legend = len(series_list) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.font.size = PptxPt(10)
    if title:
        chart.has_title = True
        chart.chart_title.text_frame.text = title
        chart.chart_title.text_frame.paragraphs[0].font.size = PptxPt(12)
        chart.chart_title.text_frame.paragraphs[0].font.bold = True
    for idx, (_, _, col_hex) in enumerate(series_list):
        if idx < len(chart.series):
            chart.series[idx].format.fill.solid()
            chart.series[idx].format.fill.fore_color.rgb = _rgb_pptx(col_hex)


def _add_flow_node(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    subtitle: str,
    bg_hex: str,
    fg_hex: str = "FFFFFF",
) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(left), PptxInches(top), PptxInches(width), PptxInches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = _rgb_pptx(bg_hex)
    box.line.fill.background()
    _add_textbox(slide, left + 0.12, top + 0.14, width - 0.24, 0.4, title, font_size=14, bold=True, color_hex=fg_hex, align=PP_ALIGN.CENTER)
    _add_textbox(slide, left + 0.12, top + 0.56, width - 0.24, height - 0.65, subtitle, font_size=11, color_hex=fg_hex, align=PP_ALIGN.CENTER)


def _add_divider_slide(prs: Presentation, active_step: int, subtitle: str) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_slide_bg(slide, HEX_DARK)
    _add_textbox(slide, 0.8, 1.0, 11.5, 0.8, "Por onde começar?", font_size=36, bold=True, color_hex="FFFFFF")
    _add_textbox(slide, 0.8, 1.75, 11.5, 0.5, subtitle, font_size=15, bold=False, color_hex="D1D5DB")

    steps = [
        ("Primeiro:", "ESTRUTURA", 0.8),
        ("Segundo:", "NAVEGAÇÃO", 4.8),
        ("Terceiro:", "INDEXAÇÃO", 8.8),
    ]
    for idx, (label, name, x_pos) in enumerate(steps, start=1):
        is_active = idx == active_step
        _add_textbox(
            slide, x_pos, 3.2, 3.6, 0.5, label,
            font_size=24, bold=True, color_hex="FFFFFF" if is_active else "6B7280",
        )
        _add_textbox(
            slide, x_pos, 3.75, 3.6, 0.7, name,
            font_size=30, bold=True, color_hex=HEX_ORANGE if is_active else "6B7280",
        )


def write_executive_pptx(
    output_path: Path,
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
    jira_tickets: list[dict[str, Any]],
) -> None:
    prs = Presentation()
    prs.slide_width = PptxInches(13.333)
    prs.slide_height = PptxInches(7.5)
    blank = prs.slide_layouts[6]

    domain = arch_map["site_domain"]
    s = arch_map["summary"]
    mp = arch_map.get("indexability_money_pages_priority", {})
    url_aud = arch_map.get("url_architecture_and_facets", {})
    html_aud = arch_map.get("html_semantics_and_schema", {})
    nav_aud = arch_map.get("navigation_flow_vs_graph", {})
    ux_aud = arch_map.get("template_render_and_ux", {})
    crux_aud = arch_map.get("crux_core_web_vitals", {})

    # Slide 1 — Capa Laranja (#EA5A28) fiel ao template PDF
    s1 = prs.slides.add_slide(blank)
    _set_slide_bg(s1, HEX_ORANGE)
    _add_textbox(s1, 0.8, 0.45, 11.7, 0.4, "ARCHDECISION · SEO & ARQUITETURA", font_size=13, color_hex="FFFFFF", align=PP_ALIGN.CENTER)
    _add_textbox(s1, 0.8, 2.2, 11.7, 1.1, "Arquitetura da Informação", font_size=48, bold=True, color_hex="FFFFFF", align=PP_ALIGN.CENTER)

    badge_box = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(4.4), PptxInches(3.55), PptxInches(4.5), PptxInches(1.05))
    badge_box.fill.solid()
    badge_box.fill.fore_color.rgb = _rgb_pptx("FFFFFF")
    badge_box.line.color.rgb = _rgb_pptx(HEX_INK)
    tf = badge_box.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = domain
    r.font.name = FONT_FAMILY
    r.font.size = PptxPt(20)
    r.font.bold = True
    r.font.color.rgb = _rgb_pptx(HEX_DARK)

    _add_textbox(s1, 4.4, 5.7, 4.5, 0.7, "Criado por:\nJosé SEO Ayres", font_size=14, bold=True, color_hex=HEX_INK, align=PP_ALIGN.CENTER)

    # Indicador de Prioridade no canto inferior direito (igual slide 1 do PDF)
    _add_textbox(s1, 9.7, 5.75, 1.4, 0.35, "Prioridade:", font_size=12, bold=True, color_hex=HEX_INK)
    for idx, (lbl, col) in enumerate([("Baixa", HEX_BLUE), ("Média", HEX_YELLOW), ("Alta", HEX_RED)]):
        box = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(9.7 + idx * 1.0), PptxInches(6.15), PptxInches(1.0), PptxInches(0.45))
        box.fill.solid()
        box.fill.fore_color.rgb = _rgb_pptx(col)
        box.line.color.rgb = _rgb_pptx(HEX_INK)
        p_b = box.text_frame.paragraphs[0]
        p_b.alignment = PP_ALIGN.CENTER
        rb = p_b.add_run()
        rb.text = lbl
        rb.font.name = FONT_FAMILY
        rb.font.size = PptxPt(11)
        rb.font.bold = True
        rb.font.color.rgb = _rgb_pptx("111827")

    # Slide 2 — O que é Arquitetura da Informação? (4 pilares do PDF)
    s2 = prs.slides.add_slide(blank)
    _set_slide_bg(s2, "FFFFFF")
    _add_textbox(s2, 0.7, 0.35, 4.0, 0.35, "ARCHDECISION", font_size=11, color_hex=HEX_ORANGE)
    _add_textbox(s2, 0.7, 0.8, 10.0, 0.6, "O que é", font_size=34, bold=True, color_hex="111827")
    _add_textbox(s2, 0.7, 1.4, 11.5, 0.7, "Arquitetura da Informação?", font_size=36, bold=True, color_hex=HEX_ORANGE)
    _add_textbox(
        s2, 0.7, 2.2, 11.8, 0.75,
        "É como os conteúdos são agrupados, conectados e priorizados para que usuários e buscadores encontrem as páginas de maior valor com o menor atrito.",
        font_size=15, color_hex=HEX_MUTED,
    )
    cards = [
        ("CLASSIFICAÇÃO\ne HIERARQUIA", "Taxonomia SKOS, hubs e profundidade"),
        ("RÓTULOS\ne MARCAÇÃO", "H1→H2→H3, ALT, Schema.org"),
        ("NAVEGAÇÃO\ne SINALIZAÇÃO", "Links contextuais, menu e jornadas"),
        ("BUSCA\ne CONVERSÃO", "Demanda GSC + fluxo real GA4"),
    ]
    for idx, (c_title, c_sub) in enumerate(cards):
        sh = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(0.7 + idx * 2.45), PptxInches(3.6), PptxInches(2.25), PptxInches(2.7))
        sh.fill.solid()
        sh.fill.fore_color.rgb = _rgb_pptx(HEX_LIGHT_GRAY)
        sh.line.color.rgb = _rgb_pptx("9CA3AF")
        _add_textbox(s2, 0.82 + idx * 2.45, 4.15, 2.0, 0.9, c_title, font_size=14, bold=True, color_hex=HEX_INK, align=PP_ALIGN.CENTER)
        _add_textbox(s2, 0.82 + idx * 2.45, 5.15, 2.0, 0.9, c_sub, font_size=11, color_hex=HEX_MUTED, align=PP_ALIGN.CENTER)

    note = s2.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(10.65), PptxInches(3.6), PptxInches(2.0), PptxInches(2.7))
    note.fill.solid()
    note.fill.fore_color.rgb = _rgb_pptx(HEX_LIGHT_GRAY)
    note.line.color.rgb = _rgb_pptx("9CA3AF")
    _add_textbox(
        s2, 10.8, 3.9, 1.7, 2.2,
        "Ao cuidarmos da estrutura do site, elevamos entendimento pela máquina e conversão.",
        font_size=13, bold=True, color_hex=HEX_ORANGE,
    )

    # Slide 3 — Divisor 1: ESTRUTURA
    _add_divider_slide(prs, 1, "Criar confiança, clareza de negócio e engajamento através de SEO, UX e dados.")

    # Slide 4 — Arquitetura do Site & URLs de Valor (Money Pages) — Visual KPIs + Gráfico
    s4 = prs.slides.add_slide(blank)
    _set_slide_bg(s4, "FFFFFF")
    _add_template_header(
        s4,
        "Arquitetura do Site & URLs de Valor",
        f"Money Pages devem receber peso arquitetural >= Home ({mp.get('home_benchmark_total_inlinks', 0)} inlinks de referência).",
    )
    _add_kpi_card(s4, 0.7, 2.2, 2.75, 1.45, str(s["total_urls_200"]), "URLs HTTP 200", HEX_DARK)
    _add_kpi_card(s4, 3.65, 2.2, 2.75, 1.45, str(mp.get("money_pages_count", 0)), "Money Pages", HEX_ORANGE)
    _add_kpi_card(s4, 0.7, 3.85, 2.75, 1.45, str(mp.get("critical_gaps_count", 0)), "Lacunas Críticas", "DC2626" if mp.get("critical_gaps_count", 0) else HEX_GREEN)
    _add_kpi_card(s4, 3.65, 3.85, 2.75, 1.45, str(len(jira_tickets)), "Tickets Jira", HEX_BLUE)
    _add_textbox(
        s4, 0.7, 5.5, 5.7, 1.1,
        "Detalhamento completo de URLs e critérios técnicos no relatório DOCX/MD.",
        font_size=11, color_hex=HEX_MUTED,
    )

    mp_items = mp.get("items", [])[:5]
    mp_cats = [it["url"].replace("https://" + domain, "").replace("http://" + domain, "") or "/" for it in mp_items] or ["Home"]
    mp_ed_vals = [float(it.get("editorial_inlinks", 0)) for it in mp_items] or [0.0]
    mp_tot_vals = [float(it.get("total_inlinks", 0)) for it in mp_items] or [0.0]
    _add_native_chart(
        s4, 6.7, 2.2, 5.9, 4.5,
        categories=mp_cats,
        series_list=[
            ("Links Editoriais", mp_ed_vals, HEX_ORANGE),
            ("Links Totais (incl. Menu/Footer)", mp_tot_vals, HEX_DARK),
        ],
        chart_type=XL_CHART_TYPE.BAR_CLUSTERED,
        title="Peso das Money Pages: Editoriais vs Totais",
    )

    # Slide 5 — Anatomia & Saúde das URLs e Facetas (Visual + Gráfico)
    s5 = prs.slides.add_slide(blank)
    _set_slide_bg(s5, "FFFFFF")
    _add_template_header(s5, "Anatomia & Saúde das URLs", "Transmitir a informação de forma hierárquica, limpa e sem desperdício de rastreamento.")
    url_parts = [
        ("https://", "PROTOCOLO", HEX_ORANGE, 1.3),
        (domain, "DOMÍNIO", "7C3AED", 3.6),
        ("/categoria/", "PASTA / SILO", "2563EB", 2.4),
        ("pagina-descritiva", "PÁGINA", HEX_GREEN, 3.6),
    ]
    cur_x = 0.8
    for txt_seg, lbl_seg, col_seg, w_seg in url_parts:
        _add_textbox(s5, cur_x, 2.25, w_seg, 0.45, txt_seg, font_size=17, bold=True, color_hex=col_seg)
        pill = s5.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(cur_x), PptxInches(2.75), PptxInches(w_seg - 0.15), PptxInches(0.4))
        pill.fill.solid()
        pill.fill.fore_color.rgb = _rgb_pptx(col_seg)
        pill.line.fill.background()
        p_p = pill.text_frame.paragraphs[0]
        p_p.alignment = PP_ALIGN.CENTER
        rp = p_p.add_run()
        rp.text = lbl_seg
        rp.font.name = FONT_FAMILY
        rp.font.size = PptxPt(10)
        rp.font.bold = True
        rp.font.color.rgb = _rgb_pptx("FFFFFF")
        cur_x += w_seg

    _add_native_chart(
        s5, 0.8, 3.3, 11.7, 2.85,
        categories=["Links 3xx/4xx", "Facetas Crawl Waste", "URLs Maiúsculas", "Cadeias 3xx", "Barra Final"],
        series_list=[(
            "Ocorrências",
            [
                float(url_aud.get("redirect_or_broken_inlinks_count", 0)),
                float(url_aud.get("facet_indexable_waste_count", 0)),
                float(url_aud.get("uppercase_urls_count", 0)),
                float(url_aud.get("redirect_chains_count", 0)),
                float(len(url_aud.get("trailing_slash_inconsistencies", []))),
            ],
            HEX_ORANGE,
        )],
        chart_type=XL_CHART_TYPE.COLUMN_CLUSTERED,
        title="Saúde e Higiene de URLs no Crawl",
    )
    alert_box = s5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(0.8), PptxInches(6.28), PptxInches(11.7), PptxInches(0.68))
    alert_box.fill.solid()
    alert_box.fill.fore_color.rgb = _rgb_pptx("FEF3C7")
    alert_box.line.color.rgb = _rgb_pptx(HEX_AMBER)
    _add_textbox(
        s5, 0.95, 6.34, 11.4, 0.56,
        "ALERTA: URLs com histórico de desempenho (GSC/GA4), caso sejam alteradas, sofrerão queda por mais de 3 meses. Exemplos de URL ideal estão no DOCX/MD.",
        font_size=12, bold=True, color_hex="92400E", align=PP_ALIGN.CENTER,
    )

    # Slide 6 — Estrutura de Página (H1 -> H2 -> H3 & Imagens) — Gráfico + Diagrama Visual
    s6 = prs.slides.add_slide(blank)
    _set_slide_bg(s6, "FFFFFF")
    _add_template_header(s6, "Estrutura de Página (H1 → H2 → H3)", "Hierarquia visual e semântica para entendimento inequívoco pela máquina.")
    _add_native_chart(
        s6, 0.7, 2.25, 6.2, 4.4,
        categories=["Saltos H1→H3", "Headings Genéricos", "Imagens ALT/File", "Links #/JS"],
        series_list=[(
            "Páginas afetadas",
            [
                float(html_aud.get("pages_with_heading_skips", 0)),
                float(html_aud.get("pages_with_weak_headings", 0)),
                float(html_aud.get("pages_with_image_context_issues", 0)),
                float(html_aud.get("pages_with_uncrawlable_links", 0)),
            ],
            HEX_ORANGE,
        )],
        chart_type=XL_CHART_TYPE.COLUMN_CLUSTERED,
        title="Lacunas Semânticas nos Templates HTML",
    )
    _add_flow_node(s6, 7.2, 2.35, 5.3, 0.9, "H1 — Tema Central da Página", "Único por página; define o assunto principal", HEX_ORANGE)
    _add_flow_node(s6, 7.6, 3.4, 4.9, 0.9, "H2 — Subtemas que Desdobram o H1", "Responde às dúvidas-chave do tópico", HEX_DARK)
    _add_flow_node(s6, 8.0, 4.45, 4.5, 0.9, "H3 — Especificações do H2", "Sem saltos H1→H3 nem tags em widgets", HEX_BLUE)
    _add_flow_node(s6, 7.2, 5.55, 5.3, 0.85, "IMG — slug-descritivo.webp + ALT contextual", "Exemplos Antes/Depois no DOCX e MD", HEX_GREEN)

    # Slide 6B — Taxonomia, Categorias & Estrutura do Site como um Todo (Gráfico + Cards)
    tca = arch_map.get("taxonomy_and_clusters_analysis", {})
    site_tax = tca.get("site_taxonomy", {})
    mp_cl = tca.get("money_pages_clusters", {})
    blog_cl = tca.get("blog_clusters", {})

    s_tax = prs.slides.add_slide(blank)
    _set_slide_bg(s_tax, "FFFFFF")
    _add_template_header(
        s_tax,
        "Taxonomia & Categorias (Site)",
        "Distribuição estrutural entre raiz plana, subdiretórios, arquivos CMS (/categoria/) e idiomas.",
    )
    top_dirs = site_tax.get("top_directories", [])[:6]
    _add_native_chart(
        s_tax, 0.7, 2.25, 6.3, 4.4,
        categories=[d["prefix"] for d in top_dirs] or ["Sem dados"],
        series_list=[("Páginas HTTP 200", [float(d["count"]) for d in top_dirs] or [0.0], HEX_DARK)],
        chart_type=XL_CHART_TYPE.BAR_CLUSTERED,
        title="Distribuição de URLs por Diretório / Camada",
    )
    _add_kpi_card(s_tax, 7.3, 2.25, 2.5, 1.45, str(site_tax.get("root_flat_pages", 0)), "Raiz Plana (/slug/)", HEX_ORANGE)
    _add_kpi_card(s_tax, 10.0, 2.25, 2.5, 1.45, str(site_tax.get("cms_taxonomy_archives", 0)), "Arquivos CMS", HEX_DARK)
    site_pond_short = "\n".join(f"• {p[:115]}..." if len(p) > 115 else f"• {p}" for p in site_tax.get("ponderation", [])[:3])
    _add_textbox(
        s_tax, 7.3, 3.95, 5.2, 2.8,
        "Ponderação & Diretriz:\n\n" + (site_pond_short or "• Curar categorias estratégicas como Hubs."),
        font_size=12, color_hex=HEX_INK,
    )

    # Slide 6C — Pilares & Topic Clusters das Money Pages (Diagrama Visual + Cards)
    s_mpc = prs.slides.add_slide(blank)
    _set_slide_bg(s_mpc, "FFFFFF")
    _add_template_header(
        s_mpc,
        "Pilares & Money Pages",
        "Fluxo visual recomendado: Artigos Satélites alimentam Hubs, que concentram autoridade nas Money Pages.",
    )
    _add_flow_node(s_mpc, 0.7, 2.35, 3.4, 1.65, "1. Artigos Satélites", "Dúvidas específicas e atos/guias do blog\n(Links contextuais no corpo)", HEX_BLUE)
    _add_textbox(s_mpc, 4.15, 2.85, 0.6, 0.6, "→", font_size=28, bold=True, color_hex=HEX_ORANGE, align=PP_ALIGN.CENTER)
    _add_flow_node(s_mpc, 4.8, 2.35, 3.4, 1.65, "2. Hubs & Categorias", "Páginas pilares curadas (/categoria/ ou /hub/)\n(Organizam o cluster temático)", HEX_DARK)
    _add_textbox(s_mpc, 8.25, 2.85, 0.6, 0.6, "→", font_size=28, bold=True, color_hex=HEX_ORANGE, align=PP_ALIGN.CENTER)
    _add_flow_node(s_mpc, 8.9, 2.35, 3.6, 1.65, "3. Money Pages", "Serviços / Produtos / Conversão\n(Âncoras comerciais explícitas)", HEX_ORANGE)

    inbound_counts: dict[str, int] = {}
    for it in interventions:
        t_clean = it.target_url.split("?")[0].rstrip("/").lower()
        inbound_counts[t_clean] = inbound_counts.get(t_clean, 0) + 1
    mp_pages = mp_cl.get("pages", [])[:3]
    for idx, row in enumerate(mp_pages):
        ukey = row.get("url_key", "")
        opp = sum(v for k, v in inbound_counts.items() if ukey and ukey in k) or row.get("contextual_opportunities", 0)
        short_slug = "/" + ukey.split("/", 1)[1] if "/" in ukey else ukey
        _add_kpi_card(
            s_mpc,
            0.7 + idx * 4.0,
            4.4,
            3.75,
            2.1,
            f"{row.get('editorial_inlinks', 0)} ed. / {opp} op.",
            f"{short_slug}\n(Menu/Footer: {row.get('global_inlinks', 0)})",
            HEX_ORANGE,
        )

    # Slide 6D — Topic Clusters do Blog (Gráfico Conectados vs Desconectados)
    s_blog = prs.slides.add_slide(blank)
    _set_slide_bg(s_blog, "FFFFFF")
    _add_template_header(
        s_blog,
        "Topic Clusters do Blog",
        "Proporção de conteúdos conectados às Money Pages vs satélites desconectados por macrotema.",
    )
    top_cl = blog_cl.get("top_clusters", [])[:6]
    _add_native_chart(
        s_blog, 0.7, 2.25, 7.6, 4.5,
        categories=[c["cluster_topic"] for c in top_cl] or ["geral"],
        series_list=[
            ("Conectados a Money Pages", [float(c["linking_to_money_pages"]) for c in top_cl] or [0.0], HEX_GREEN),
            ("Satélites Desconectados", [float(c["disconnected_satellites"]) for c in top_cl] or [0.0], HEX_ORANGE),
        ],
        chart_type=XL_CHART_TYPE.BAR_STACKED,
        title="Satélites Conectados vs Desconectados por Cluster",
    )
    _add_kpi_card(s_blog, 8.6, 2.25, 3.9, 1.55, f"{blog_cl.get('disconnected_ratio', 0):.0%}", "Satélites sem link p/ Money Pages", HEX_ORANGE)
    _add_textbox(
        s_blog, 8.6, 4.05, 3.9, 2.7,
        f"Total editorial: {blog_cl.get('total_editorial_pages', 0)} páginas\n\n"
        "• Conectar artigos informacionais de alta demanda às Money Pages.\n"
        "• Curar hubs temáticos e consolidar sobreposições.",
        font_size=12, color_hex=HEX_DARK,
    )

    # Slide 6E — Breadcrumbs (Visuais vs JSON-LD BreadcrumbList por Modelo)
    s_bc = prs.slides.add_slide(blank)
    _set_slide_bg(s_bc, "FFFFFF")
    _add_template_header(
        s_bc,
        "Breadcrumbs: Visual × JSON-LD",
        "Consistência da trilha hierárquica na tela e nos dados estruturados por modelo de página.",
    )
    bc_models = html_aud.get("breadcrumbs_by_model", {})
    bc_labels = ["home", "categoria", "produto", "servico", "blogpost"]
    _add_native_chart(
        s_bc, 0.7, 2.25, 7.4, 4.5,
        categories=bc_labels,
        series_list=[
            ("Breadcrumb Visual (DOM)", [float(bc_models.get(m, {}).get("visual_present", 0)) for m in bc_labels], HEX_BLUE),
            ("JSON-LD BreadcrumbList", [float(bc_models.get(m, {}).get("schema_present", 0)) for m in bc_labels], HEX_DARK),
        ],
        chart_type=XL_CHART_TYPE.COLUMN_CLUSTERED,
        title="Cobertura de Breadcrumbs por Modelo",
    )
    _add_flow_node(s_bc, 8.4, 2.35, 4.1, 1.35, "Trilha Visual Recomendada", "Home  ›  Serviços  ›  Certificação ANATEL\n(ou Home › Categoria › Produto/Post)", HEX_DARK)
    _add_flow_node(s_bc, 8.4, 4.0, 4.1, 1.45, "Espelho JSON-LD", "@type: BreadcrumbList\nitemListElement alinhado 1:1 com o DOM", HEX_ORANGE)
    _add_textbox(
        s_bc, 8.4, 5.65, 4.1, 0.9,
        "Tabela completa por modelo e exemplos de headings no DOCX/MD.",
        font_size=11, color_hex=HEX_MUTED,
    )

    # Slide 7 — Divisor 2: NAVEGAÇÃO
    _add_divider_slide(prs, 2, "Conduzir o leitor e os buscadores do conteúdo informativo às páginas de prova e oferta.")

    # Slide 8 — Navegação, Links Contextuais & Fluxo Observado
    s8 = prs.slides.add_slide(blank)
    _set_slide_bg(s8, "FFFFFF")
    _add_template_header(s8, "Navegação & Fluxo Real", "Separar caminhos editoriais de menu/footer e cruzar grafo oferecido com comportamento GA4.")
    top_ints = "\n".join(
        f"• [{it.business_priority_tier}] {it.source_url.split('/')[-1]} → {it.target_url.split('/')[-1]} ({it.relation_type}: \"{it.suggested_anchor}\")"
        for it in interventions[:6]
    )
    _add_textbox(
        s8, 0.8, 2.2, 11.7, 4.6,
        f"• Intervenções contextuais prontas para revisão: {len(interventions)}\n"
        f"• Fluxo GA4 × Grafo ({nav_aud.get('evidence_source', 'não informado')}): {json.dumps(nav_aud.get('summary_counts', {}), ensure_ascii=False)}\n\n"
        f"Top oportunidades priorizadas:\n{top_ints}",
        font_size=14, color_hex=HEX_INK,
    )

    # Slide 9 — Divisor 3: INDEXAÇÃO
    _add_divider_slide(prs, 3, "Facilitar o entendimento do conteúdo pela máquina: Schema.org, renderização e velocidade.")

    # Slide 10 — Indexabilidade (= Entendimento), JS, ARIA & CrUX
    s10 = prs.slides.add_slide(blank)
    _set_slide_bg(s10, "FFFFFF")
    _add_template_header(s10, "Indexabilidade & Experiência", "Sinais estruturados, renderização previsível, ergonomia de alvos e Core Web Vitals reais.")
    _add_textbox(
        s10, 0.8, 2.3, 11.7, 4.5,
        f"• Schema.org (JSON-LD): {html_aud.get('pages_without_schema', 0)} página(s) sem marcação estruturada\n"
        f"• Dependência JS (amostra de templates): {ux_aud.get('high_js_dependency_count', 0)} template(s) com alto risco\n"
        f"• Ergonomia & Acessibilidade (amostra): {ux_aud.get('total_fitts_or_wcag_target_issues', 0)} alvo(s) < 44px/24px · {ux_aud.get('total_axe_violations', 0)} violação(ões) axe/ARIA\n"
        f"• Core Web Vitals (CrUX 28 dias): {crux_aud.get('poor_cwv_count', 0)} URL(s) 'poor' · {crux_aud.get('needs_improvement_count', 0)} 'needs_improvement'\n\n"
        "Nota: conformidade WCAG 2.2 AA e intuitividade final requerem auditoria manual complementar.",
        font_size=15, color_hex=HEX_INK,
    )

    # Slide 11 — Quais são os próximos passos? (Fundo #202935 com ★ em #F59E0B, igual slide 21 do PDF)
    s11 = prs.slides.add_slide(blank)
    _set_slide_bg(s11, HEX_DARK)
    _add_textbox(s11, 0.8, 0.65, 11.5, 0.75, "Quais são os próximos passos?", font_size=36, bold=True, color_hex="FFFFFF")
    _add_textbox(s11, 0.8, 1.35, 11.5, 0.45, "Organizar a hierarquia e executar o backlog verificável em produção", font_size=15, color_hex="D1D5DB")

    next_items = [
        ("Corrigir links internos 3xx/4xx e elevar peso das Money Pages", f"Executar {len([t for t in jira_tickets if t['priority'] == 'Highest'])} ticket(s) críticos de higiene e profundidade."),
        ("Padronizar H1→H2→H3, imagens ALT/filename e JSON-LD nos templates", "Garantir entendimento inequívoco por buscadores e LLMs."),
        ("Publicar lote aprovado de links contextuais e validar no HTML", "Medir cliques na transição GA4, cobertura GSC e geração de leads."),
        ("Conter facetas sem demanda e otimizar templates CrUX 'poor'", "Eliminar crawl waste e reduzir atrito mobile."),
    ]
    for idx, (n_title, n_desc) in enumerate(next_items):
        y = 2.15 + idx * 1.15
        _add_textbox(s11, 0.8, y, 0.5, 0.5, "★", font_size=22, bold=True, color_hex=HEX_AMBER)
        _add_textbox(s11, 1.35, y, 11.0, 0.4, n_title, font_size=17, bold=True, color_hex=HEX_AMBER)
        _add_textbox(s11, 1.35, y + 0.4, 11.0, 0.45, n_desc, font_size=13, color_hex="E5E7EB")

    # Slide 12 — Obrigado! (Laranja #EA5A28, igual slide 22 do PDF)
    s12 = prs.slides.add_slide(blank)
    _set_slide_bg(s12, HEX_ORANGE)
    _add_textbox(s12, 0.8, 0.45, 11.7, 0.4, "ARCHDECISION", font_size=13, color_hex="FFFFFF")
    _add_textbox(s12, 0.8, 2.9, 11.7, 1.0, "Obrigado!", font_size=50, bold=True, color_hex="FFFFFF", align=PP_ALIGN.CENTER)
    _add_textbox(s12, 0.8, 4.1, 11.7, 0.6, "José SEO Ayres · maciotaseo@gmail.com · https://maciota.com.br", font_size=15, color_hex="FFFFFF", align=PP_ALIGN.CENTER)

    prs.save(str(output_path))


# ---------------------------------------------------------------------------
# Orquestrador único do Pacote Completo de Entregáveis
# ---------------------------------------------------------------------------
def export_deliverables_bundle(
    output_dir: str | Path,
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
) -> dict[str, str]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    jira_tickets = build_jira_tickets(arch_map, interventions)
    jira_paths = export_jira_artifacts(out, jira_tickets)

    gdocs_path = out / "google_docs_report.md"
    gdocs_path.write_text(
        build_google_docs_markdown(arch_map, interventions, jira_tickets),
        encoding="utf-8",
    )

    guide_path = out / "implementation_guide.md"
    guide_path.write_text(
        build_implementation_guide_markdown(arch_map, interventions, jira_tickets),
        encoding="utf-8",
    )

    docx_path = out / "executive_report.docx"
    write_executive_docx(docx_path, arch_map, interventions, jira_tickets)

    pptx_path = out / "executive_presentation.pptx"
    write_executive_pptx(pptx_path, arch_map, interventions, jira_tickets)

    return {
        "google_docs_md": str(gdocs_path),
        "executive_docx": str(docx_path),
        "implementation_guide_md": str(guide_path),
        "executive_pptx": str(pptx_path),
        **jira_paths,
        "jira_tickets_count": str(len(jira_tickets)),
    }
