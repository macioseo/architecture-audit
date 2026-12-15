-- ArchDecision — Schema Operacional do Piloto (SQLite)
-- Projetado com tipos e chaves compatíveis com migração direta para Postgres + pgvector.
-- Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id TEXT PRIMARY KEY,
    site_domain TEXT NOT NULL,
    source_system TEXT NOT NULL, -- screaming_frog | pilot_synthetic | manual
    extraction_version TEXT NOT NULL,
    embedding_model_id TEXT NOT NULL,
    reranker_model_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS interventions (
    intervention_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL REFERENCES snapshots(snapshot_id),
    site_domain TEXT NOT NULL,
    document_id TEXT NOT NULL DEFAULT '',
    intervention_type TEXT NOT NULL, -- add_contextual_link | fix_wrong_target_link
    eligibility_mode TEXT NOT NULL,  -- seo | ux
    analyzed_unit TEXT NOT NULL DEFAULT 'passage', -- site | section | template | cluster | page | passage
    observed_problem TEXT NOT NULL DEFAULT '',
    proposed_decision TEXT NOT NULL DEFAULT 'interligar', -- manter | investigar | interligar | diferenciar | consolidar | criar_hub | mudar_navegacao
    discarded_alternative TEXT NOT NULL DEFAULT '',
    page_region TEXT NOT NULL DEFAULT '',
    change_scope TEXT NOT NULL DEFAULT 'pontual', -- pontual | template | estrutural
    source_url TEXT NOT NULL,
    source_template TEXT NOT NULL,
    source_role TEXT NOT NULL,
    section_uid TEXT NOT NULL,
    heading_path TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    current_target_url TEXT,         -- preenchido apenas em fix_wrong_target_link
    target_url TEXT NOT NULL,
    target_role TEXT NOT NULL,
    relation_type TEXT NOT NULL,     -- explica | compara | comprova | resolve_objecao | leva_a_oferta | leva_ao_suporte | nenhum_link
    suggested_anchor TEXT NOT NULL,
    rationale TEXT NOT NULL,
    contraindications_json TEXT NOT NULL,
    -- Separação explícita das 4 camadas (nunca colapsadas num score opaco)
    semantic_evidence_json TEXT NOT NULL,
    structural_evidence_json TEXT NOT NULL,
    behavioral_evidence_json TEXT NOT NULL,
    business_editorial_json TEXT NOT NULL,
    -- Separação explícita entre qualidade editorial e prioridade de negócio
    editorial_quality_score REAL NOT NULL,
    editorial_quality_grade TEXT NOT NULL, -- A | B | C | REJECT
    business_priority_score REAL NOT NULL,
    business_priority_tier TEXT NOT NULL,  -- P1 | P2 | P3 | HOLD
    measurement_plan_json TEXT NOT NULL,
    experiment_group TEXT DEFAULT 'unassigned', -- treatment | control | unassigned
    -- Governança e ciclo de vida
    status TEXT NOT NULL DEFAULT 'proposed', -- proposed | approved | rejected | published | verified | verification_failed
    reviewer TEXT DEFAULT '',
    rejection_reason_code TEXT DEFAULT '',
    review_notes TEXT DEFAULT '',
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_interventions_snapshot ON interventions(snapshot_id);
CREATE INDEX IF NOT EXISTS idx_interventions_status ON interventions(status);
CREATE INDEX IF NOT EXISTS idx_interventions_source ON interventions(source_url);
CREATE INDEX IF NOT EXISTS idx_interventions_target ON interventions(target_url);

CREATE TABLE IF NOT EXISTS intervention_events (
    event_id TEXT PRIMARY KEY,
    intervention_id TEXT NOT NULL REFERENCES interventions(intervention_id),
    event_type TEXT NOT NULL, -- created | approved | rejected | edited | published | verified | verification_failed | llm_enriched
    actor TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_intervention ON intervention_events(intervention_id);

CREATE TABLE IF NOT EXISTS evaluation_labels (
    label_id TEXT PRIMARY KEY,
    site_domain TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_template TEXT NOT NULL,
    section_uid TEXT NOT NULL,
    heading_path TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    target_url TEXT NOT NULL, -- '__NONE__' quando o rótulo indica que nenhum link deve ser inserido
    relevance_grade INTEGER NOT NULL, -- 0=irrelevante/inelegivel, 1=marginal, 2=bom, 3=excelente proximo passo
    expected_relation TEXT NOT NULL,
    negative_type TEXT DEFAULT '', -- '' | thematic_neighbor_useless | target_ineligible | self_contained_no_link
    eligibility_mode TEXT NOT NULL DEFAULT 'seo',
    split TEXT NOT NULL DEFAULT 'test', -- train | test (sempre separado por cluster/site)
    cluster_id TEXT NOT NULL DEFAULT '',
    annotator TEXT NOT NULL DEFAULT 'editorial',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_labels_section ON evaluation_labels(section_uid);
CREATE INDEX IF NOT EXISTS idx_labels_split ON evaluation_labels(split);

CREATE TABLE IF NOT EXISTS verification_runs (
    verification_id TEXT PRIMARY KEY,
    intervention_id TEXT NOT NULL REFERENCES interventions(intervention_id),
    checked_at TEXT NOT NULL,
    source_http_status INTEGER,
    link_found_in_page INTEGER NOT NULL,    -- 0 | 1
    link_found_in_section INTEGER NOT NULL, -- 0 | 1
    anchor_matched INTEGER NOT NULL,        -- 0 | 1
    found_anchor TEXT DEFAULT '',
    target_http_status INTEGER,
    passed INTEGER NOT NULL,                -- 0 | 1
    details_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS benchmark_runs (
    run_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL,
    executed_at TEXT NOT NULL,
    dataset_size INTEGER NOT NULL,
    results_json TEXT NOT NULL
);

-- Identidade editorial estável (ADR-0002 — padrão GOV.UK)
CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    site_domain TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    current_url TEXT NOT NULL,
    presentation_role TEXT NOT NULL DEFAULT 'guide',
    first_seen_snapshot TEXT NOT NULL,
    latest_snapshot TEXT NOT NULL,
    latest_content_hash TEXT NOT NULL,
    known_urls_json TEXT NOT NULL DEFAULT '[]'
);

-- Vocabulário controlado SKOS mínimo (ADR-0003 — padrão Skosmos/Annif)
CREATE TABLE IF NOT EXISTS taxonomy_concepts (
    concept_id TEXT PRIMARY KEY,
    pref_label TEXT NOT NULL,
    alt_labels_json TEXT NOT NULL DEFAULT '[]',
    broader_ids_json TEXT NOT NULL DEFAULT '[]',
    related_ids_json TEXT NOT NULL DEFAULT '[]',
    editorial_owner TEXT NOT NULL DEFAULT 'SEO + Editorial',
    status TEXT NOT NULL DEFAULT 'approved',
    hub_url TEXT NOT NULL DEFAULT ''
);

-- Separação explícita entre classificação editorial aprovada e sugestão automática
CREATE TABLE IF NOT EXISTS concept_assignments (
    assignment_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    url TEXT NOT NULL,
    concept_id TEXT NOT NULL REFERENCES taxonomy_concepts(concept_id),
    source TEXT NOT NULL, -- editorial_approved | model_suggested
    confidence REAL NOT NULL DEFAULT 1.0,
    evidence_terms_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'pending_review'
);

