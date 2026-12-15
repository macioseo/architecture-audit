"""Testes da Etapa B (v0.2.0): segurança SSRF/CSV, identidade GOV.UK, taxonomia SKOS/Annif,
migração idempotente do Ledger, 7 campos padronizados e os 2 artefatos canônicos de auditoria.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from archdecision.cli import run_seed_pilot
from archdecision.domain import (
    ConceptAssignment,
    DetectedCluster,
    TaxonomyConcept,
    audit_taxonomy_disagreements,
    reconcile_document_id,
    sanitize_csv_cell,
    suggest_concept_assignments,
    validate_safe_public_url,
)
from archdecision.schemas import PageRecord
from archdecision.storage.ledger import GovernanceLedger
from archdecision.verify.html_checker import verify_intervention_in_html
from archdecision.web.api import create_app


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8088/api/summary",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://[::1]/secret",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://service.internal/health",
    ],
)
def test_ssrf_guard_blocks_internal_and_non_http_urls(unsafe_url: str):
    with pytest.raises(ValueError):
        validate_safe_public_url(unsafe_url, resolve_dns=False)

    # Garante que o verificador HTML ao vivo também rejeita antes de fazer qualquer requisição
    with pytest.raises(ValueError):
        verify_intervention_in_html(
            {"source_url": unsafe_url, "target_url": "https://example.com/dest"},
            fetch_live=True,
        )


def test_csv_formula_injection_sanitization():
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("+SUM(A1:A2)").startswith("'")
    assert sanitize_csv_cell("-2+3").startswith("'")
    assert sanitize_csv_cell("@HYPERLINK(...)").startswith("'")
    assert sanitize_csv_cell("âncora normal em pt-BR") == "âncora normal em pt-BR"


def test_govuk_document_identity_survives_301_migration_and_url_change():
    original_url = "https://site.com.br/blog/guia-migracao-antigo"
    new_url = "https://site.com.br/guias/migracao-wordpress"
    content_hash = "abc123hash999"

    doc_v1 = reconcile_document_id(
        url=original_url,
        canonical_url=original_url,
        content_hash=content_hash,
    )
    # Cenário 1: redirect 301 apontando para URL conhecida
    doc_via_redirect = reconcile_document_id(
        url=new_url,
        canonical_url=new_url,
        content_hash="hash_modificado",
        existing_by_url={original_url: doc_v1},
        redirect_target_by_url={new_url: original_url},
    )
    assert doc_via_redirect == doc_v1

    # Cenário 2: conteúdo movido para novo slug preservando content_hash
    doc_via_hash = reconcile_document_id(
        url=new_url,
        canonical_url=new_url,
        content_hash=content_hash,
        existing_by_hash={content_hash: doc_v1},
    )
    assert doc_via_hash == doc_v1


def test_skos_taxonomy_separation_and_disagreement_detection():
    concepts = [
        TaxonomyConcept(
            concept_id="con_cwv",
            pref_label="Core Web Vitals",
            alt_labels=["lcp", "inp", "cls"],
            editorial_owner="José SEO Ayres",
        ),
        TaxonomyConcept(
            concept_id="con_silos",
            pref_label="Arquitetura de Silos",
            alt_labels=["linkagem interna", "hubs temáticos"],
            editorial_owner="Marina Costa",
        ),
    ]
    pages = [
        PageRecord(
            snapshot_id="s1",
            document_id="doc_1",
            url="https://site.com/guia-cwv",
            title="Como melhorar LCP e INP no Core Web Vitals",
            editorial_text="Otimização de LCP, INP e CLS.",
        ),
        PageRecord(
            snapshot_id="s1",
            document_id="doc_2",
            url="https://site.com/guia-silos",
            title="Arquitetura de silos e hubs temáticos",
            editorial_text="Como conectar hubs temáticos com linkagem interna.",
        ),
    ]
    # Apenas doc_2 tem classificação editorial aprovada; doc_1 fica sem classificação editorial
    editorial = [
        ConceptAssignment(
            assignment_id="asg_ed_2",
            document_id="doc_2",
            url="https://site.com/guia-silos",
            concept_id="con_silos",
            source="editorial_approved",
            status="accepted",
        )
    ]
    suggested = suggest_concept_assignments(pages, concepts)
    clusters = [
        DetectedCluster(
            cluster_id="cl_misto",
            label="Cluster Misto",
            member_urls=["https://site.com/guia-cwv", "https://site.com/guia-silos"],
        )
    ]

    report = audit_taxonomy_disagreements(pages, concepts, editorial, suggested, clusters)
    types = {d["type"] for d in report["disagreements"]}
    assert "missing_editorial_classification" in types


def test_idempotent_sqlite_migration_from_v01_schema(tmp_path: Path):
    db_file = tmp_path / "legacy_v01.sqlite"
    with sqlite3.connect(db_file) as conn:
        conn.executescript(
            """
            CREATE TABLE snapshots (
                snapshot_id TEXT PRIMARY KEY, site_domain TEXT NOT NULL, source_system TEXT NOT NULL,
                extraction_version TEXT NOT NULL, embedding_model_id TEXT NOT NULL,
                reranker_model_id TEXT NOT NULL, created_at TEXT NOT NULL, notes TEXT DEFAULT ''
            );
            CREATE TABLE interventions (
                intervention_id TEXT PRIMARY KEY, snapshot_id TEXT NOT NULL, site_domain TEXT NOT NULL,
                intervention_type TEXT NOT NULL, eligibility_mode TEXT NOT NULL,
                source_url TEXT NOT NULL, source_template TEXT NOT NULL, source_role TEXT NOT NULL,
                section_uid TEXT NOT NULL, heading_path TEXT NOT NULL, excerpt TEXT NOT NULL,
                current_target_url TEXT, target_url TEXT NOT NULL, target_role TEXT NOT NULL,
                relation_type TEXT NOT NULL, suggested_anchor TEXT NOT NULL, rationale TEXT NOT NULL,
                contraindications_json TEXT NOT NULL, semantic_evidence_json TEXT NOT NULL,
                structural_evidence_json TEXT NOT NULL, behavioral_evidence_json TEXT NOT NULL,
                business_editorial_json TEXT NOT NULL, editorial_quality_score REAL NOT NULL,
                editorial_quality_grade TEXT NOT NULL, business_priority_score REAL NOT NULL,
                business_priority_tier TEXT NOT NULL, measurement_plan_json TEXT NOT NULL,
                experiment_group TEXT DEFAULT 'unassigned', status TEXT NOT NULL DEFAULT 'proposed',
                reviewer TEXT DEFAULT '', rejection_reason_code TEXT DEFAULT '', review_notes TEXT DEFAULT '',
                model_version TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            """
        )

    # Inicializar GovernanceLedger sobre banco v0.1 deve adicionar todas as colunas v0.2 sem erro
    ledger = GovernanceLedger(db_file)
    with sqlite3.connect(db_file) as conn:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(interventions)").fetchall()}
    for col in (
        "document_id",
        "analyzed_unit",
        "observed_problem",
        "proposed_decision",
        "discarded_alternative",
        "page_region",
        "change_scope",
    ):
        assert col in cols
    assert ledger.list_taxonomy_concepts() == []


def test_v02_pilot_artifacts_7_fields_inconclusive_and_api(tmp_path: Path):
    res = run_seed_pilot(tmp_path, snapshot_id="pilot_v2")
    assert res["documents_registered"] >= 18
    assert res["taxonomy_concepts"] == 5
    assert res["taxonomy_disagreements"] >= 1

    # Confirma criação dos 2 artefatos canônicos em JSON, Markdown e CSV sanitizado
    art = res["audit_artifacts"]
    for key in (
        "architecture_map_json",
        "architecture_map_md",
        "interventions_queue_json",
        "interventions_queue_md",
        "interventions_queue_csv",
    ):
        p = Path(art[key])
        assert p.exists() and p.stat().st_size > 100

    arch_map = json.loads(Path(art["architecture_map_json"]).read_text(encoding="utf-8"))
    assert arch_map["summary"]["strategic_pages_without_editorial_links"] >= 1
    assert len(arch_map["question_1_strategic_findability"]) >= 5

    # Valida os 7 campos padronizados + status 'inconclusive' + novos endpoints API
    app = create_app(tmp_path)
    client = TestClient(app)

    r_list = client.get("/api/interventions?status=proposed")
    assert r_list.status_code == 200
    first = r_list.json()["items"][0]
    assert first["document_id"].startswith("doc_")
    assert first["analyzed_unit"] == "passage"
    assert first["observed_problem"]
    assert first["proposed_decision"] == "interligar"
    assert first["discarded_alternative"]
    assert first["page_region"]
    assert first["change_scope"] in {"pontual", "template", "estrutural"}

    # Marca caso como inconclusivo (aceitos, rejeitados e inconclusivos — ADR-0004)
    r_inc = client.post(
        f"/api/interventions/{first['intervention_id']}/review",
        json={"status": "inconclusive", "reviewer": "jose", "review_notes": "Aguardar volume de sessões."},
    )
    assert r_inc.status_code == 200
    assert r_inc.json()["status"] == "inconclusive"

    r_map = client.get("/api/architecture-map")
    assert r_map.status_code == 200
    assert r_map.json()["available"] is True

    r_tax = client.get("/api/taxonomy")
    assert r_tax.status_code == 200
    assert len(r_tax.json()["concepts"]) == 5
    assert len(r_tax.json()["editorial_assignments"]) >= 10
    assert len(r_tax.json()["model_suggestions"]) >= 10
