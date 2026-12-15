"""Contratos de dados das 4 camadas e da unidade de valor (Intervenção Verificável).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field

from archdecision.domain.models import (
    AnalyzedUnit,
    ChangeScope,
    PresentationRole,
    ProposedDecision,
)

EligibilityMode = Literal["seo", "ux"]
InterventionType = Literal["add_contextual_link", "fix_wrong_target_link"]
RelationType = Literal[
    "explica",
    "compara",
    "comprova",
    "resolve_objecao",
    "leva_a_oferta",
    "leva_ao_suporte",
    "nenhum_link",
]
EditorialGrade = Literal["A", "B", "C", "REJECT"]
PriorityTier = Literal["P1", "P2", "P3", "HOLD"]
InterventionStatus = Literal[
    "proposed",
    "approved",
    "rejected",
    "inconclusive",
    "published",
    "verified",
    "verification_failed",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class PageRecord(BaseModel):
    snapshot_id: str
    document_id: str = ""  # Identidade editorial estável (ADR-0002)
    url: str
    canonical_url: str = ""
    http_status: int = 200
    indexable: bool = True
    meta_robots: str = "index,follow"
    title: str = ""
    h1: str = ""
    template: str = "generic"
    page_role: str = "guide"  # guide | checklist | case_study | comparison | service | pricing | conversion_form | support | glossary | topic_hub | editorial_collection | step_by_step_journey | facet
    presentation_role: PresentationRole = "guide"
    cluster_id: str = "unclustered"
    click_depth: int = 0
    inlinks_count: int = 0
    outlinks_count: int = 0
    word_count: int = 0
    content_hash: str = ""
    editorial_text: str = ""
    # Dados comerciais e editoriais de nível de página (camada 4)
    offer_name: str = ""
    segment: str = "b2b"
    lead_value_brl: float = 0.0
    proof_inventory_count: int = 0
    author_name: str = ""
    author_credential: str = ""
    last_reviewed_at: str = ""


class SectionRecord(BaseModel):
    snapshot_id: str
    section_uid: str
    url: str
    dom_zone: str = "Content"
    heading_path: str
    section_index: int
    text_content: str
    text_hash: str
    implicit_question: str = ""
    existing_links: list[dict[str, str]] = Field(default_factory=list)


class LinkEdgeRecord(BaseModel):
    snapshot_id: str
    source_url: str
    target_url: str
    anchor_text: str = ""
    dom_zone: str = "Content"
    link_type: str = "hyperlink"
    target_http_status: int = 200
    is_follow: bool = True


class BehavioralRecord(BaseModel):
    """Métricas GSC + GA4 unidas estritamente no grão (landing_url, período).

    Nunca atribui consulta agregada do GSC a uma sessão individual do GA4.
    """

    site_domain: str
    landing_url: str
    period_start: str
    period_end: str
    grain: Literal["landing_url_period"] = "landing_url_period"
    gsc_impressions: int = 0
    gsc_clicks: int = 0
    gsc_avg_position: float = 0.0
    top_queries: list[str] = Field(default_factory=list)
    ga4_sessions: int = 0
    ga4_engaged_sessions: int = 0
    ga4_key_events: int = 0
    internal_link_clicks: int = 0
    bounce_rate: float = 0.0


class SemanticEvidence(BaseModel):
    lexical_bm25_score: float
    dense_cosine_score: float
    hybrid_rrf_score: float
    reranker_score: float
    baseline_sf_similarity: float | None = None
    matched_terms: list[str] = Field(default_factory=list)
    implicit_question: str = ""
    relation_type: RelationType
    relation_confidence: float


class StructuralEvidence(BaseModel):
    edge_exists_in_editorial: bool
    edge_exists_in_nav_or_footer: bool
    source_click_depth: int
    target_click_depth: int
    target_inlinks_count: int
    target_http_status: int
    target_canonical_ok: bool
    target_indexable: bool
    current_link_issue: str = ""  # preenchido em fix_wrong_target_link


class BehavioralEvidence(BaseModel):
    grain: Literal["landing_url_period"] = "landing_url_period"
    period_label: str = ""
    source_gsc_clicks: int = 0
    source_ga4_sessions: int = 0
    source_internal_click_rate: float = 0.0
    target_ga4_key_events: int = 0
    diagnosis_bucket: str = "no_path_yet"  # no_path_yet | path_unclicked | clicked_low_progress | wrong_target


class BusinessEditorialEvidence(BaseModel):
    offer_name: str = ""
    segment: str = "b2b"
    estimated_lead_value_brl: float = 0.0
    target_proof_count: int = 0
    target_author: str = ""
    effort: Literal["baixo", "medio", "alto"] = "baixo"
    risk: Literal["baixo", "medio", "alto"] = "baixo"
    owner: str = "SEO + Editorial"
    eeat_notes: list[str] = Field(default_factory=list)


class MeasurementPlan(BaseModel):
    early_signal: str
    organic_metric: str
    business_kpi: str
    attribution_note: str


class InterventionRecord(BaseModel):
    intervention_id: str
    snapshot_id: str
    site_domain: str
    document_id: str = ""  # Identidade editorial estável do documento de origem (ADR-0002)
    intervention_type: InterventionType
    eligibility_mode: EligibilityMode
    # 7 campos canônicos da Decisão de Arquitetura Padronizada (ADR-0004)
    analyzed_unit: AnalyzedUnit = "passage"
    observed_problem: str = ""
    proposed_decision: ProposedDecision = "interligar"
    discarded_alternative: str = ""
    page_region: str = ""
    change_scope: ChangeScope = "pontual"
    source_url: str
    source_template: str
    source_role: str
    section_uid: str
    heading_path: str
    excerpt: str
    current_target_url: str | None = None
    target_url: str
    target_role: str
    relation_type: RelationType
    suggested_anchor: str
    rationale: str
    contraindications: list[str] = Field(default_factory=list)
    semantic_evidence: SemanticEvidence
    structural_evidence: StructuralEvidence
    behavioral_evidence: BehavioralEvidence
    business_editorial: BusinessEditorialEvidence
    # Mantidos estritamente separados
    editorial_quality_score: float
    editorial_quality_grade: EditorialGrade
    business_priority_score: float
    business_priority_tier: PriorityTier
    measurement_plan: MeasurementPlan
    experiment_group: str = "unassigned"
    status: InterventionStatus = "proposed"
    reviewer: str = ""
    rejection_reason_code: str = ""
    review_notes: str = ""
    model_version: str
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class EvaluationLabelRecord(BaseModel):
    label_id: str
    site_domain: str
    source_url: str
    source_template: str
    section_uid: str
    heading_path: str
    excerpt: str
    target_url: str  # "__NONE__" quando o trecho não deve receber link
    relevance_grade: int = Field(ge=0, le=3)
    expected_relation: RelationType
    negative_type: str = ""
    eligibility_mode: EligibilityMode = "seo"
    split: Literal["train", "test"] = "test"
    cluster_id: str = ""
    annotator: str = "editorial"
    notes: str = ""
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
