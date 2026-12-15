"""Vocabulário controlado SKOS mínimo, sugestão automática de conceitos e auditoria de desacordos.

Implementa ADR-0003 (padrão Skosmos + Annif): vocabulário aprovado, classificação sugerida
e clusters detectados produzem saídas independentes para expor desacordos sem entregar
autoridade editorial ao algoritmo.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections import defaultdict
from typing import TYPE_CHECKING, Any

from archdecision.domain.models import ConceptAssignment, DetectedCluster, TaxonomyConcept

if TYPE_CHECKING:
    from archdecision.schemas import PageRecord


def _fold_pt(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def suggest_concept_assignments(
    pages: list[PageRecord],
    concepts: list[TaxonomyConcept],
    min_score: float = 0.35,
) -> list[ConceptAssignment]:
    """Sugere conceitos do vocabulário controlado por evidência lexical ponderada (modelo Annif-style).

    Nunca sobrescreve atribuições com `source='editorial_approved'`.
    """
    approved_concepts = [c for c in concepts if c.status == "approved"]
    suggestions: list[ConceptAssignment] = []

    for page in pages:
        if page.http_status != 200:
            continue
        head_text = _fold_pt(f"{page.title} {page.h1} {page.url}")
        body_text = _fold_pt(page.editorial_text)

        scored: list[tuple[TaxonomyConcept, float, list[str]]] = []
        for concept in approved_concepts:
            labels = [concept.pref_label, *concept.alt_labels]
            hits: list[str] = []
            raw_pts = 0.0
            for lbl in labels:
                needle = _fold_pt(lbl)
                if not needle:
                    continue
                if needle in head_text:
                    raw_pts += 0.55
                    hits.append(lbl)
                elif needle in body_text:
                    raw_pts += 0.30
                    hits.append(lbl)
            score = min(0.98, round(raw_pts, 4))
            if score >= min_score:
                scored.append((concept, score, list(dict.fromkeys(hits))))

        scored.sort(key=lambda x: x[1], reverse=True)
        for concept, score, hits in scored[:2]:
            aid = "asg_" + hashlib.sha1(f"{page.document_id}|{concept.concept_id}|model".encode("utf-8")).hexdigest()[:12]
            suggestions.append(
                ConceptAssignment(
                    assignment_id=aid,
                    document_id=page.document_id or page.url,
                    url=page.url,
                    concept_id=concept.concept_id,
                    source="model_suggested",
                    confidence=score,
                    evidence_terms=hits,
                    status="pending_review",
                )
            )
    return suggestions


def audit_taxonomy_disagreements(
    pages: list[PageRecord],
    concepts: list[TaxonomyConcept],
    editorial_assignments: list[ConceptAssignment],
    suggested_assignments: list[ConceptAssignment],
    detected_clusters: list[DetectedCluster],
) -> dict[str, Any]:
    """Compara os 3 planos (editorial aprovado × modelo sugerido × cluster detectado) e lista desacordos."""
    concept_by_id = {c.concept_id: c for c in concepts}
    ed_by_url: dict[str, set[str]] = defaultdict(set)
    for a in editorial_assignments:
        if a.source == "editorial_approved":
            ed_by_url[a.url].add(a.concept_id)

    sug_by_url: dict[str, list[ConceptAssignment]] = defaultdict(list)
    for a in suggested_assignments:
        if a.source == "model_suggested":
            sug_by_url[a.url].append(a)

    cluster_by_url: dict[str, str] = {}
    for cl in detected_clusters:
        for u in cl.member_urls:
            cluster_by_url[u] = cl.cluster_id

    disagreements: list[dict[str, Any]] = []
    for p in pages:
        if p.http_status != 200:
            continue
        ed_ids = ed_by_url.get(p.url, set())
        sug_list = sug_by_url.get(p.url, [])
        sug_ids = {s.concept_id for s in sug_list}

        if not ed_ids and sug_ids:
            disagreements.append(
                {
                    "type": "missing_editorial_classification",
                    "url": p.url,
                    "editorial_concepts": [],
                    "suggested_concepts": [concept_by_id[c].pref_label for c in sug_ids if c in concept_by_id],
                    "detected_cluster": cluster_by_url.get(p.url, ""),
                    "action": "Revisar sugestão de conceito controlado e aprovar ou rejeitar editorialmente.",
                }
            )
        elif ed_ids and sug_ids and not (ed_ids & sug_ids):
            disagreements.append(
                {
                    "type": "editorial_vs_model_mismatch",
                    "url": p.url,
                    "editorial_concepts": [concept_by_id[c].pref_label for c in ed_ids if c in concept_by_id],
                    "suggested_concepts": [concept_by_id[c].pref_label for c in sug_ids if c in concept_by_id],
                    "detected_cluster": cluster_by_url.get(p.url, ""),
                    "action": "Investigar se o vocabulário da página diverge da classificação editorial esperada.",
                }
            )

    # Detecta clusters vetoriais que misturam múltiplos conceitos aprovados (possível oportunidade de hub transversal)
    cross_concept_clusters: list[dict[str, Any]] = []
    for cl in detected_clusters:
        concepts_in_cluster: set[str] = set()
        for u in cl.member_urls:
            concepts_in_cluster.update(ed_by_url.get(u, set()))
        if len(concepts_in_cluster) >= 2:
            cross_concept_clusters.append(
                {
                    "cluster_id": cl.cluster_id,
                    "label": cl.label,
                    "approved_concepts_mixed": [
                        concept_by_id[c].pref_label for c in sorted(concepts_in_cluster) if c in concept_by_id
                    ],
                    "note": "Agrupamento semântico cruza múltiplos conceitos; pode revelar oportunidade de hub ou coleção sem alterar a taxonomia pai.",
                }
            )

    return {
        "controlled_concepts_count": len(concepts),
        "editorial_assignments_count": len(editorial_assignments),
        "model_suggestions_count": len(suggested_assignments),
        "detected_clusters_count": len(detected_clusters),
        "disagreements": disagreements,
        "cross_concept_clusters": cross_concept_clusters,
    }
