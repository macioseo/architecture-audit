"""Camada de adaptadores de I/O e provedores intercambiáveis (ARCHITECTURE.md: adapters)."""

from archdecision.decisions.antigravity_bridge import export_evidence_pack, import_llm_annotations
from archdecision.ingest.behavior import join_gsc_ga4_at_url_period
from archdecision.ingest.screaming_frog import ingest_screaming_frog_export
from archdecision.ingest.sections import compute_section_uid, extract_sections_from_html
from archdecision.retrieval.embeddings import EmbeddingProvider, create_embedding_provider
from archdecision.retrieval.reranker import NextStepReranker, create_reranker
from archdecision.storage.analytical import AnalyticalStore
from archdecision.storage.ledger import GovernanceLedger

__all__ = [
    "AnalyticalStore",
    "EmbeddingProvider",
    "GovernanceLedger",
    "NextStepReranker",
    "compute_section_uid",
    "create_embedding_provider",
    "create_reranker",
    "export_evidence_pack",
    "extract_sections_from_html",
    "import_llm_annotations",
    "ingest_screaming_frog_export",
    "join_gsc_ga4_at_url_period",
]
