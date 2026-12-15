-- ArchDecision — DDL de Evolução para Postgres + pgvector e Views BigQuery
-- Usar quando o app avançar do Piloto (SQLite/DuckDB+Parquet) para operação multi-cliente.
-- Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id TEXT PRIMARY KEY,
    site_domain TEXT NOT NULL,
    source_system TEXT NOT NULL,
    extraction_version TEXT NOT NULL,
    embedding_model_id TEXT NOT NULL,
    reranker_model_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS pages (
    snapshot_id TEXT NOT NULL REFERENCES snapshots(snapshot_id),
    url TEXT NOT NULL,
    canonical_url TEXT,
    http_status INTEGER NOT NULL,
    indexable BOOLEAN NOT NULL,
    meta_robots TEXT,
    title TEXT,
    h1 TEXT,
    template TEXT NOT NULL,
    page_role TEXT NOT NULL,
    cluster_id TEXT,
    click_depth INTEGER,
    inlinks_count INTEGER DEFAULT 0,
    outlinks_count INTEGER DEFAULT 0,
    word_count INTEGER DEFAULT 0,
    content_hash TEXT NOT NULL,
    page_embedding VECTOR(1024), -- ajustar dimensão conforme modelo vencedor do benchmark (BGE-M3 / Qwen3-0.6B)
    PRIMARY KEY (snapshot_id, url)
);

CREATE TABLE IF NOT EXISTS sections (
    snapshot_id TEXT NOT NULL REFERENCES snapshots(snapshot_id),
    section_uid TEXT NOT NULL,
    url TEXT NOT NULL,
    dom_zone TEXT NOT NULL,
    heading_path TEXT NOT NULL,
    section_index INTEGER NOT NULL,
    text_content TEXT NOT NULL,
    text_hash TEXT NOT NULL,
    implicit_question TEXT,
    section_embedding VECTOR(1024),
    PRIMARY KEY (snapshot_id, section_uid)
);

-- No piloto em Postgres, começar por busca exata (<=>) antes de ativar HNSW.
-- Quando o volume de seções passar de ~50k:
-- CREATE INDEX idx_sections_embedding_hnsw ON sections USING hnsw (section_embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS link_edges (
    snapshot_id TEXT NOT NULL REFERENCES snapshots(snapshot_id),
    source_url TEXT NOT NULL,
    target_url TEXT NOT NULL,
    anchor_text TEXT,
    dom_zone TEXT NOT NULL,
    link_type TEXT NOT NULL DEFAULT 'hyperlink',
    target_http_status INTEGER,
    is_follow BOOLEAN NOT NULL DEFAULT TRUE
);

-- Camada Comportamental (GSC + GA4 unidos estritamente no grão landing_url + período)
CREATE TABLE IF NOT EXISTS behavioral_metrics (
    site_domain TEXT NOT NULL,
    landing_url TEXT NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    gsc_impressions BIGINT DEFAULT 0,
    gsc_clicks BIGINT DEFAULT 0,
    gsc_avg_position DOUBLE PRECISION,
    ga4_sessions BIGINT DEFAULT 0,
    ga4_engaged_sessions BIGINT DEFAULT 0,
    ga4_key_events BIGINT DEFAULT 0,
    internal_link_clicks BIGINT DEFAULT 0,
    estimated_lead_value_brl DOUBLE PRECISION DEFAULT 0,
    PRIMARY KEY (site_domain, landing_url, period_start, period_end)
);

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    site_domain TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    current_url TEXT NOT NULL,
    presentation_role TEXT NOT NULL DEFAULT 'guide',
    first_seen_snapshot TEXT NOT NULL,
    latest_snapshot TEXT NOT NULL,
    latest_content_hash TEXT NOT NULL,
    known_urls JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS taxonomy_concepts (
    concept_id TEXT PRIMARY KEY,
    pref_label TEXT NOT NULL,
    alt_labels JSONB NOT NULL DEFAULT '[]'::jsonb,
    broader_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    related_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    editorial_owner TEXT NOT NULL DEFAULT 'SEO + Editorial',
    status TEXT NOT NULL DEFAULT 'approved',
    hub_url TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS concept_assignments (
    assignment_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(document_id),
    url TEXT NOT NULL,
    concept_id TEXT NOT NULL REFERENCES taxonomy_concepts(concept_id),
    source TEXT NOT NULL,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    evidence_terms JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'pending_review'
);

-- Ledger de Intervenções Verificáveis (mesmo contrato do pilot_sqlite.sql com JSONB)
CREATE TABLE IF NOT EXISTS interventions (
    intervention_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL REFERENCES snapshots(snapshot_id),
    site_domain TEXT NOT NULL,
    document_id TEXT NOT NULL DEFAULT '',
    intervention_type TEXT NOT NULL,
    eligibility_mode TEXT NOT NULL,
    analyzed_unit TEXT NOT NULL DEFAULT 'passage',
    observed_problem TEXT NOT NULL DEFAULT '',
    proposed_decision TEXT NOT NULL DEFAULT 'interligar',
    discarded_alternative TEXT NOT NULL DEFAULT '',
    page_region TEXT NOT NULL DEFAULT '',
    change_scope TEXT NOT NULL DEFAULT 'pontual',
    source_url TEXT NOT NULL,
    source_template TEXT NOT NULL,
    source_role TEXT NOT NULL,
    section_uid TEXT NOT NULL,
    heading_path TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    current_target_url TEXT,
    target_url TEXT NOT NULL,
    target_role TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    suggested_anchor TEXT NOT NULL,
    rationale TEXT NOT NULL,
    contraindications JSONB NOT NULL DEFAULT '[]'::jsonb,
    semantic_evidence JSONB NOT NULL,
    structural_evidence JSONB NOT NULL,
    behavioral_evidence JSONB NOT NULL,
    business_editorial JSONB NOT NULL,
    editorial_quality_score DOUBLE PRECISION NOT NULL,
    editorial_quality_grade TEXT NOT NULL,
    business_priority_score DOUBLE PRECISION NOT NULL,
    business_priority_tier TEXT NOT NULL,
    measurement_plan JSONB NOT NULL,
    experiment_group TEXT NOT NULL DEFAULT 'unassigned',
    status TEXT NOT NULL DEFAULT 'proposed',
    reviewer TEXT DEFAULT '',
    rejection_reason_code TEXT DEFAULT '',
    review_notes TEXT DEFAULT '',
    model_version TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
