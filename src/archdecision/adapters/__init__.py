"""Camada de adaptadores de I/O e provedores intercambiáveis (ARCHITECTURE.md: adapters)."""

from archdecision.decisions.antigravity_bridge import export_evidence_pack, import_llm_annotations
from archdecision.ingest.behavior import join_gsc_ga4_at_url_period
from archdecision.ingest.screaming_frog import ingest_screaming_frog_export
from archdecision.ingest.sections import compute_section_uid, extract_sections_from_html
from archdecision.retrieval.embeddings import EmbeddingProvider, create_embedding_provider
from archdecision.retrieval.reranker import NextStepReranker, create_reranker
from archdecision.storage.analytical import AnalyticalStore
from archdecision.storage.ledger import GovernanceLedger
from .bigquery_export import export_bigquery_ndjson
from .browser_ux_audit import (
    audit_template_samples_from_dir,
    compute_render_diff,
    evaluate_fitts_and_aria_elements,
    sample_url_with_playwright,
)
from .crux_client import classify_cwv_status, fetch_crux_record, load_crux_csv
from .html_semantics_schema import audit_html_snapshots_directory, audit_single_html_document
from .postgres_pgvector import PostgresPgvectorRepository, format_pgvector_literal

__all__ = [
    "AnalyticalStore",
    "EmbeddingProvider",
    "GovernanceLedger",
    "NextStepReranker",
    "PostgresPgvectorRepository",
    "audit_html_snapshots_directory",
    "audit_single_html_document",
    "audit_template_samples_from_dir",
    "classify_cwv_status",
    "compute_render_diff",
    "compute_section_uid",
    "create_embedding_provider",
    "create_reranker",
    "evaluate_fitts_and_aria_elements",
    "export_bigquery_ndjson",
    "export_evidence_pack",
    "extract_sections_from_html",
    "fetch_crux_record",
    "format_pgvector_literal",
    "import_llm_annotations",
    "ingest_screaming_frog_export",
    "join_gsc_ga4_at_url_period",
    "load_crux_csv",
    "sample_url_with_playwright",
]
