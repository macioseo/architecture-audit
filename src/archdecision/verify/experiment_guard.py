"""Guardião de experimentos em produção: evita contaminação entre grupos de tratamento e controle.

Detecta links existentes ou intervenções aprovadas que cruzam fronteiras entre tratamento e controle,
e propõe partições por cluster para experimentos mais limpos (inspirado em testes de grupos comparáveis).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from archdecision.schemas import LinkEdgeRecord, PageRecord


def propose_non_leaking_split(
    pages: list[PageRecord],
    behavior_clicks_by_url: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Propõe divisão tratamento vs controle por cluster inteiro para minimizar vazamento de links."""
    clicks = behavior_clicks_by_url or {}
    by_cluster: dict[str, list[PageRecord]] = defaultdict(list)
    for p in pages:
        if p.http_status == 200 and p.cluster_id != "cluster_conversao":
            by_cluster[p.cluster_id].append(p)

    # Ordena clusters por volume orgânico e alterna tratamento/controle para balancear tráfego
    cluster_weights = sorted(
        by_cluster.items(),
        key=lambda kv: sum(clicks.get(p.url, 0) for p in kv[1]),
        reverse=True,
    )
    treatment_urls: list[str] = []
    control_urls: list[str] = []
    treatment_clicks = 0
    control_clicks = 0
    assignments: dict[str, str] = {}

    for cid, c_pages in cluster_weights:
        w = sum(clicks.get(p.url, 0) for p in c_pages)
        if treatment_clicks <= control_clicks:
            group = "treatment"
            treatment_clicks += w
            treatment_urls.extend(p.url for p in c_pages)
        else:
            group = "control"
            control_clicks += w
            control_urls.extend(p.url for p in c_pages)
        assignments[cid] = group

    return {
        "cluster_assignments": assignments,
        "treatment_urls": treatment_urls,
        "control_urls": control_urls,
        "treatment_gsc_clicks": treatment_clicks,
        "control_gsc_clicks": control_clicks,
        "note": "Divisão por cluster minimiza contaminação cruzada; conferir alertas de arestas antes de publicar.",
    }


def audit_experiment_split(
    treatment_urls: set[str],
    control_urls: set[str],
    existing_edges: list[LinkEdgeRecord],
    planned_interventions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verifica vazamentos (arestas existentes ou planejadas conectando tratamento <-> controle)."""
    planned_leaks: list[dict[str, Any]] = []
    for item in planned_interventions:
        src = item["source_url"]
        tgt = item["target_url"]
        if (src in treatment_urls and tgt in control_urls) or (src in control_urls and tgt in treatment_urls):
            planned_leaks.append(
                {
                    "intervention_id": item["intervention_id"],
                    "source_url": src,
                    "target_url": tgt,
                    "direction": "treatment->control" if src in treatment_urls else "control->treatment",
                    "severity": "blocking",
                    "action": "Remover deste lote experimental ou mover ambos os clusters para o mesmo braço.",
                }
            )

    existing_editorial_cross = []
    for e in existing_edges:
        if e.dom_zone.lower() not in {"content", "main", "article", "editorial"}:
            continue
        if (e.source_url in treatment_urls and e.target_url in control_urls) or (
            e.source_url in control_urls and e.target_url in treatment_urls
        ):
            existing_editorial_cross.append(
                {"source_url": e.source_url, "target_url": e.target_url, "anchor": e.anchor_text}
            )

    clean = len(planned_leaks) == 0
    return {
        "is_clean_for_launch": clean,
        "treatment_count": len(treatment_urls),
        "control_count": len(control_urls),
        "planned_leak_count": len(planned_leaks),
        "planned_leaks": planned_leaks,
        "existing_editorial_cross_edges": existing_editorial_cross,
        "verdict": (
            "Aprovado para piloto controlado (sem vazamento nas intervenções planejadas)."
            if clean
            else "Atenção: há intervenções conectando tratamento e controle — corrigir antes de lançar."
        ),
    }
