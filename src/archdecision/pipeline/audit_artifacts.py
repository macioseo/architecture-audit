"""Gerador dos 2 artefatos canônicos de cada auditoria (ADR-0004):

1. Mapa da Arquitetura Atual (`architecture_map.json` + `architecture_map.md`):
   - Responde Pergunta 1 pelo grafo real: páginas estratégicas são encontráveis pelos caminhos certos
     ou dependem exclusivamente de menu/footer (navegação global)?
   - Expõe papéis de apresentação GOV.UK (`topic_hub`, `editorial_collection`, `step_by_step_journey`, `facet`).
   - Expõe desacordos entre Taxonomia Controlada (SKOS), Classificação Sugerida e Clusters Detectados.

2. Fila Padronizada de Intervenções (`interventions_queue.json` + `interventions_queue.md` + `.csv` sanitizado):
   - Apresenta os 7 campos canônicos separados por escopo (`estrutural`, `template`, `pontual`).
   - Aplica sanitização anti-CSV Formula Injection em todas as células exportadas.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from archdecision.domain.indexability_understanding import audit_money_pages_priority
from archdecision.domain.models import ConceptAssignment, DetectedCluster, TaxonomyConcept
from archdecision.domain.security import sanitize_csv_cell
from archdecision.domain.taxonomy import audit_taxonomy_disagreements
from archdecision.domain.url_architecture import audit_url_architecture_and_facets
from archdecision.pipeline.topic_clusters_audit import analyze_site_taxonomy_and_clusters
from archdecision.schemas import BehavioralRecord, InterventionRecord, LinkEdgeRecord, PageRecord

EDITORIAL_ZONES = {"content", "main", "article", "editorial"}
STRATEGIC_ROLES = {
    "topic_hub",
    "service",
    "pricing",
    "case_study",
    "checklist",
    "comparison",
    "support",
    "step_by_step_journey",
}


def build_architecture_map(
    snapshot_id: str,
    site_domain: str,
    pages: list[PageRecord],
    edges: list[LinkEdgeRecord],
    behavior: list[BehavioralRecord],
    three_maps: dict[str, Any],
    concepts: list[TaxonomyConcept],
    editorial_assignments: list[ConceptAssignment],
    suggested_assignments: list[ConceptAssignment],
    detected_clusters: list[DetectedCluster],
    html_schema_audit: dict[str, Any] | None = None,
    navigation_flow_audit: dict[str, Any] | None = None,
    template_ux_audit: dict[str, Any] | None = None,
    crux_audit: dict[str, Any] | None = None,
    money_page_urls: list[str] | None = None,
) -> dict[str, Any]:
    beh_by_url = {b.landing_url: b for b in behavior}
    editorial_in: dict[str, int] = defaultdict(int)
    global_in: dict[str, int] = defaultdict(int)
    editorial_sources: dict[str, set[str]] = defaultdict(set)

    for e in edges:
        if e.source_url == e.target_url:
            continue
        if e.dom_zone.lower() in EDITORIAL_ZONES:
            editorial_in[e.target_url] += 1
            editorial_sources[e.target_url].add(e.source_url)
        else:
            global_in[e.target_url] += 1

    strategic_findability: list[dict[str, Any]] = []
    role_counts: Counter[str] = Counter()

    for p in pages:
        if p.http_status != 200:
            continue
        role_counts[p.presentation_role] += 1
        ed_cnt = editorial_in.get(p.url, 0)
        gl_cnt = global_in.get(p.url, 0)
        tot = ed_cnt + gl_cnt
        global_dep = round(gl_cnt / tot, 4) if tot > 0 else 1.0
        beh = beh_by_url.get(p.url)

        if p.page_role in STRATEGIC_ROLES or p.presentation_role in STRATEGIC_ROLES:
            if ed_cnt == 0 and gl_cnt > 0:
                finding = "dependente_apenas_de_navegacao_global"
            elif ed_cnt == 0 and gl_cnt == 0:
                finding = "orfa_estrutural"
            elif global_dep >= 0.80:
                finding = "alta_dependencia_menu_footer"
            else:
                finding = "encontravel_em_contexto_editorial"

            strategic_findability.append(
                {
                    "document_id": p.document_id,
                    "url": p.url,
                    "page_role": p.page_role,
                    "presentation_role": p.presentation_role,
                    "cluster_id": p.cluster_id,
                    "click_depth": p.click_depth,
                    "editorial_inlinks": ed_cnt,
                    "global_nav_inlinks": gl_cnt,
                    "global_nav_dependency_ratio": global_dep,
                    "gsc_clicks": beh.gsc_clicks if beh else 0,
                    "ga4_key_events": beh.ga4_key_events if beh else 0,
                    "finding": finding,
                }
            )

    strategic_findability.sort(key=lambda r: (r["editorial_inlinks"], -r["ga4_key_events"]))

    taxonomy_audit = audit_taxonomy_disagreements(
        pages=pages,
        concepts=concepts,
        editorial_assignments=editorial_assignments,
        suggested_assignments=suggested_assignments,
        detected_clusters=detected_clusters,
    )
    url_facet_audit = audit_url_architecture_and_facets(
        pages=pages,
        edges=edges,
        behavior=behavior,
    )
    money_pages_audit = audit_money_pages_priority(
        pages=pages,
        edges=edges,
        money_page_urls=money_page_urls,
    )
    tax_clusters_audit = analyze_site_taxonomy_and_clusters(
        pages=pages,
        edges=edges,
        money_page_urls=money_page_urls,
    )

    return {
        "snapshot_id": snapshot_id,
        "site_domain": site_domain,
        "summary": {
            "total_urls_200": sum(1 for p in pages if p.http_status == 200),
            "non_200_urls": sum(1 for p in pages if p.http_status != 200),
            "presentation_roles": dict(role_counts),
            "strategic_pages_without_editorial_links": sum(
                1 for r in strategic_findability if r["editorial_inlinks"] == 0
            ),
            "redirect_or_broken_inlinks_count": url_facet_audit["redirect_or_broken_inlinks_count"],
            "facet_indexable_waste_count": url_facet_audit["facet_indexable_waste_count"],
            "money_pages_declared": money_pages_audit["money_pages_count"],
            "money_pages_critical_gaps": money_pages_audit["critical_gaps_count"],
        },
        "question_1_strategic_findability": strategic_findability,
        "indexability_money_pages_priority": money_pages_audit,
        "taxonomy_vs_classification_vs_clusters": taxonomy_audit,
        "taxonomy_and_clusters_analysis": tax_clusters_audit,
        "url_architecture_and_facets": url_facet_audit,
        "html_semantics_and_schema": html_schema_audit or {"available": False},
        "navigation_flow_vs_graph": navigation_flow_audit or {"available": False},
        "template_render_and_ux": template_ux_audit or {"available": False},
        "crux_core_web_vitals": crux_audit or {"available": False},
        "three_maps": three_maps,
    }


def render_architecture_map_markdown(arch_map: dict[str, Any]) -> str:
    s = arch_map["summary"]
    lines = [
        f"# Mapa da Arquitetura Atual — {arch_map['site_domain']} (`{arch_map['snapshot_id']}`)",
        "",
        "## Resumo Estrutural",
        f"- URLs HTTP 200 analisadas: **{s['total_urls_200']}** (não-200: **{s['non_200_urls']}**)",
        f"- Páginas estratégicas sem nenhum link editorial (dependentes apenas de menu/footer ou órfãs): **{s['strategic_pages_without_editorial_links']}**",
        f"- Distribuição por papel de apresentação (GOV.UK): `{json.dumps(s['presentation_roles'], ensure_ascii=False)}`",
        "",
        "## Pergunta 1 — Páginas estratégicas são encontráveis pelos caminhos certos? (Grafo Real)",
        "",
        "| URL | Papel | Links Editoriais | Menu/Footer | Dep. Global | Diagnóstico |",
        "| :--- | :--- | :---: | :---: | :---: | :--- |",
    ]
    for r in arch_map["question_1_strategic_findability"]:
        lines.append(
            f"| `{r['url']}` | {r['presentation_role']} | {r['editorial_inlinks']} | {r['global_nav_inlinks']} "
            f"| {r['global_nav_dependency_ratio']*100:.0f}% | {r['finding']} |"
        )

    tax = arch_map["taxonomy_vs_classification_vs_clusters"]
    lines.extend(
        [
            "",
            "## Separação Taxonomia Controlada (SKOS) × Classificação Sugerida × Clusters Detectados",
            f"- Conceitos aprovados: **{tax['controlled_concepts_count']}** · Atribuições editoriais: **{tax['editorial_assignments_count']}** · Sugestões automáticas: **{tax['model_suggestions_count']}** · Clusters detectados: **{tax['detected_clusters_count']}**",
            "",
        ]
    )
    if tax["disagreements"]:
        lines.append("### Desacordos detectados (onde taxonomia editorial e modelo discordam)")
        for d in tax["disagreements"]:
            lines.append(
                f"- `{d['url']}` (**{d['type']}**): editorial={d['editorial_concepts']} vs sugerido={d['suggested_concepts']} → {d['action']}"
            )
    else:
        lines.append("- Nenhum desacordo crítico entre classificação editorial e sugestões automáticas.")

    if tax["cross_concept_clusters"]:
        lines.append("")
        lines.append("### Clusters vetoriais cruzando múltiplos conceitos (oportunidades de hub/coleção)")
        for c in tax["cross_concept_clusters"]:
            lines.append(
                f"- **{c['label']}** (`{c['cluster_id']}`): mistura {c['approved_concepts_mixed']} — {c['note']}"
            )

    url_aud = arch_map.get("url_architecture_and_facets", {})
    if url_aud:
        lines.extend(
            [
                "",
                "## Arquitetura de URLs, Facetas & Cadeias de Redirecionamento",
                f"- Links internos apontando para destinos não-200 (3xx/4xx): **{url_aud.get('redirect_or_broken_inlinks_count', 0)}**",
                f"- Facetas indexáveis sem demanda orgânica (risco de crawl waste): **{url_aud.get('facet_indexable_waste_count', 0)}**",
                f"- URLs com letras maiúsculas: **{url_aud.get('uppercase_urls_count', 0)}** · Cadeias 3xx: **{url_aud.get('redirect_chains_count', 0)}**",
            ]
        )

    html_aud = arch_map.get("html_semantics_and_schema", {})
    if html_aud.get("available"):
        lines.extend(
            [
                "",
                "## Indexabilidade (= Entendimento pela Máquina): HTML Semântico, Imagens & Schema.org",
                f"- HTMLs auditados: **{html_aud['pages_audited']}** · Sem Schema.org (JSON-LD): **{html_aud['pages_without_schema']}**",
                f"- Saltos de heading (`h1->h3/h4`): **{html_aud['pages_with_heading_skips']}** · Headings genéricos (não detalham pai): **{html_aud.get('pages_with_weak_headings', 0)}**",
                f"- Páginas com lacuna de contexto em imagens (ALT/filename): **{html_aud.get('pages_with_image_context_issues', 0)}** · Links não rastreáveis (`#`/JS): **{html_aud['pages_with_uncrawlable_links']}**",
                f"- Tipos Schema.org encontrados: `{json.dumps(html_aud.get('schema_types_distribution', {}), ensure_ascii=False)}`",
            ]
        )

    mp_aud = arch_map.get("indexability_money_pages_priority", {})
    if mp_aud and mp_aud.get("items"):
        lines.extend(
            [
                "",
                "## URLs de Valor / Money Pages (Peso Arquitetural >= Home — ADR-0005)",
                f"- Declaradas explicitamente na auditoria: **{mp_aud['explicit_money_pages_declared']}** · Total avaliado: **{mp_aud['money_pages_count']}** · Lacunas críticas: **{mp_aud['critical_gaps_count']}**",
                f"- Referência Home/topo: **{mp_aud['home_benchmark_total_inlinks']}** inlinks totais (média secundárias: **{mp_aud['avg_secondary_total_inlinks']}**)",
                "",
                "| URL de Valor | Profundidade | Links Editoriais | Links Totais | Veredicto |",
                "| :--- | :---: | :---: | :---: | :--- |",
            ]
        )
        for it in mp_aud["items"]:
            if not it.get("found_in_crawl", True):
                lines.append(f"| `{it['url']}` | — | 0 | 0 | `critical_missing_from_crawl` |")
            else:
                lines.append(
                    f"| `{it['url']}` | {it['click_depth']} | {it['editorial_inlinks']} | {it['total_inlinks']} | `{it['verdict']}` |"
                )

    nav_aud = arch_map.get("navigation_flow_vs_graph", {})
    if nav_aud.get("available"):
        lines.extend(
            [
                "",
                "## Fluxo de Navegação Observado × Grafo Oferecido",
                f"- Fonte: `{nav_aud.get('evidence_source')}` · Transições únicas: **{nav_aud.get('transitions_count', 0)}**",
                f"- Diagnóstico: `{json.dumps(nav_aud.get('summary_counts', {}), ensure_ascii=False)}`",
                f"- Nota metodológica: {nav_aud.get('limitation_note', '')}",
            ]
        )

    ux_aud = arch_map.get("template_render_and_ux", {})
    if ux_aud.get("available"):
        lines.extend(
            [
                "",
                "## Dependência de JavaScript, ARIA & Ergonomia (Amostragem por Template)",
                f"- Templates auditados: **{ux_aud.get('templates_audited', 0)}** · Alto risco JS: **{ux_aud.get('high_js_dependency_count', 0)}**",
                f"- Alvos táteis abaixo do padrão (WCAG 24px / Fitts 44px): **{ux_aud.get('total_fitts_or_wcag_target_issues', 0)}** · Violações axe/ARIA: **{ux_aud.get('total_axe_violations', 0)}**",
            ]
        )

    crux_aud = arch_map.get("crux_core_web_vitals", {})
    if crux_aud.get("available"):
        lines.extend(
            [
                "",
                "## Core Web Vitals Reais (CrUX 28 dias)",
                f"- URLs com CrUX: **{crux_aud.get('urls_with_crux', 0)}** · Status `poor`: **{crux_aud.get('poor_cwv_count', 0)}** · `needs_improvement`: **{crux_aud.get('needs_improvement_count', 0)}**",
            ]
        )

    return "\n".join(lines) + "\n"


def render_interventions_queue_markdown(
    snapshot_id: str,
    site_domain: str,
    interventions: list[InterventionRecord],
) -> str:
    by_scope: dict[str, list[InterventionRecord]] = defaultdict(list)
    for item in interventions:
        by_scope[item.change_scope].append(item)

    lines = [
        f"# Fila Padronizada de Intervenções — {site_domain} (`{snapshot_id}`)",
        "",
        f"Total de intervenções propostas: **{len(interventions)}** "
        f"(estrutural: **{len(by_scope['estrutural'])}**, template: **{len(by_scope['template'])}**, pontual: **{len(by_scope['pontual'])}**)",
        "",
    ]

    for scope in ("estrutural", "template", "pontual"):
        items = by_scope.get(scope, [])
        if not items:
            continue
        lines.append(f"## Escopo: {scope.capitalize()} ({len(items)})")
        lines.append("")
        for it in items:
            lines.extend(
                [
                    f"### `{it.intervention_id}` — {it.proposed_decision} ({it.business_priority_tier} · Qualidade {it.editorial_quality_grade})",
                    f"- **Unidade analisada:** `{it.analyzed_unit}` (`{it.document_id}` · `{it.source_template}`)",
                    f"- **Problema observado:** {it.observed_problem}",
                    f"- **Evidência (4 camadas):** Semântica RRF={it.semantic_evidence.hybrid_rrf_score:.2f} / Reranker={it.semantic_evidence.reranker_score:.2f} ({it.relation_type}) | Estrutural HTTP {it.structural_evidence.target_http_status}, link editorial={it.structural_evidence.edge_exists_in_editorial} | Comportamental {it.behavioral_evidence.source_gsc_clicks} cliques GSC / {it.behavioral_evidence.source_ga4_sessions} sessões GA4 ({it.behavioral_evidence.grain}) | Comercial R$ {it.business_editorial.estimated_lead_value_brl:.0f} / {it.business_editorial.target_proof_count} provas.",
                    f"- **Decisão proposta:** `{it.proposed_decision}` ({it.intervention_type} · modo `{it.eligibility_mode}`) → destino `{it.target_url}` com âncora `\"{it.suggested_anchor}\"`. ",
                    f"- **Alternativa descartada:** {it.discarded_alternative}",
                    f"- **Implementação:** região `{it.page_region}` · origem `{it.source_url}` · responsável `{it.business_editorial.owner}`.",
                    f"- **Validação:** {it.measurement_plan.early_signal} KPI: {it.measurement_plan.business_kpi}",
                    "",
                ]
            )
    return "\n".join(lines) + "\n"


def export_audit_artifacts(
    output_dir: str | Path,
    arch_map: dict[str, Any],
    interventions: list[InterventionRecord],
) -> dict[str, str]:
    """Grava os 2 artefatos canônicos em JSON, Markdown e CSV sanitizado (anti-Formula Injection)."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    arch_json = out / "architecture_map.json"
    arch_md = out / "architecture_map.md"
    queue_json = out / "interventions_queue.json"
    queue_md = out / "interventions_queue.md"
    queue_csv = out / "interventions_queue.csv"

    arch_json.write_text(json.dumps(arch_map, indent=2, ensure_ascii=False), encoding="utf-8")
    arch_md.write_text(render_architecture_map_markdown(arch_map), encoding="utf-8")

    queue_json.write_text(
        json.dumps([i.model_dump() for i in interventions], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    queue_md.write_text(
        render_interventions_queue_markdown(arch_map["snapshot_id"], arch_map["site_domain"], interventions),
        encoding="utf-8",
    )

    csv_headers = [
        "intervention_id",
        "document_id",
        "change_scope",
        "analyzed_unit",
        "eligibility_mode",
        "intervention_type",
        "proposed_decision",
        "editorial_quality_grade",
        "editorial_quality_score",
        "business_priority_tier",
        "business_priority_score",
        "source_url",
        "page_region",
        "current_target_url",
        "target_url",
        "relation_type",
        "suggested_anchor",
        "observed_problem",
        "discarded_alternative",
        "owner",
        "early_signal",
        "business_kpi",
    ]
    with queue_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(csv_headers)
        for it in interventions:
            row = [
                it.intervention_id,
                it.document_id,
                it.change_scope,
                it.analyzed_unit,
                it.eligibility_mode,
                it.intervention_type,
                it.proposed_decision,
                it.editorial_quality_grade,
                it.editorial_quality_score,
                it.business_priority_tier,
                it.business_priority_score,
                it.source_url,
                it.page_region,
                it.current_target_url or "",
                it.target_url,
                it.relation_type,
                it.suggested_anchor,
                it.observed_problem,
                it.discarded_alternative,
                it.business_editorial.owner,
                it.measurement_plan.early_signal,
                it.measurement_plan.business_kpi,
            ]
            writer.writerow([sanitize_csv_cell(v) for v in row])

    return {
        "architecture_map_json": str(arch_json),
        "architecture_map_md": str(arch_md),
        "interventions_queue_json": str(queue_json),
        "interventions_queue_md": str(queue_md),
        "interventions_queue_csv": str(queue_csv),
    }
