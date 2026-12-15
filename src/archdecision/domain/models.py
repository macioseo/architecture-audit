"""Modelos de domínio v0.2 — Separação GOV.UK (Document/Edition/Route/Presentation) e SKOS/Annif.

Implementa ADR-0002, ADR-0003 e ADR-0004.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

PresentationRole = Literal[
    "topic_hub",
    "editorial_collection",
    "step_by_step_journey",
    "facet",
    "guide",
    "checklist",
    "case_study",
    "comparison",
    "pricing",
    "service",
    "support",
    "conversion_form",
    "glossary",
]

AnalyzedUnit = Literal["site", "section", "template", "cluster", "page", "passage"]
ProposedDecision = Literal[
    "manter",
    "investigar",
    "interligar",
    "diferenciar",
    "consolidar",
    "criar_hub",
    "mudar_navegacao",
]
ChangeScope = Literal["pontual", "template", "estrutural"]


class DocumentRecord(BaseModel):
    """Identidade editorial estável (ADR-0002): sobrevive a trocas de URL e migrações 301."""

    document_id: str
    site_domain: str
    canonical_url: str
    current_url: str
    presentation_role: PresentationRole = "guide"
    first_seen_snapshot: str
    latest_snapshot: str
    latest_content_hash: str
    known_urls: list[str] = Field(default_factory=list)


class TaxonomyConcept(BaseModel):
    """Vocabulário controlado mínimo compatível com SKOS (ADR-0003)."""

    concept_id: str
    pref_label: str
    alt_labels: list[str] = Field(default_factory=list)
    broader_ids: list[str] = Field(default_factory=list)
    related_ids: list[str] = Field(default_factory=list)
    editorial_owner: str = "SEO + Editorial"
    status: Literal["approved", "draft", "deprecated"] = "approved"
    hub_url: str = ""


class ConceptAssignment(BaseModel):
    """Separação rígida entre classificação editorial aprovada e sugestão automática."""

    assignment_id: str
    document_id: str
    url: str
    concept_id: str
    source: Literal["editorial_approved", "model_suggested"]
    confidence: float = 1.0
    evidence_terms: list[str] = Field(default_factory=list)
    status: Literal["accepted", "pending_review", "rejected"] = "pending_review"


class DetectedCluster(BaseModel):
    """Cluster não supervisionado (diagnóstico exploratório — nunca altera taxonomia aprovada)."""

    cluster_id: str
    label: str
    member_urls: list[str] = Field(default_factory=list)
    top_terms: list[str] = Field(default_factory=list)
    hub_candidate_url: str = ""
    cohesion_score: float = 0.0
    disagreement_notes: list[str] = Field(default_factory=list)
