"""Testes da Etapa D (v0.4.0): salvaguardas neurais (safetensors/trust_remote_code=False),
benchmark comparativo de modelos, adaptador Postgres/pgvector e export BigQuery NDJSON.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from archdecision.adapters.bigquery_export import export_bigquery_ndjson
from archdecision.adapters.postgres_pgvector import PostgresPgvectorRepository, format_pgvector_literal
from archdecision.cli import run_seed_pilot
from archdecision.eval.model_benchmark import compare_embedding_models
from archdecision.retrieval.embeddings import SentenceTransformerEmbeddingProvider
from archdecision.retrieval.reranker import CrossEncoderNextStepReranker
from archdecision.schemas import InterventionRecord
from archdecision.storage.analytical import AnalyticalStore
from archdecision.storage.ledger import GovernanceLedger


def test_neural_providers_enforce_safetensors_and_no_remote_code(monkeypatch):
    captured: list[dict] = []

    class FakeST:
        def __init__(self, model_name_or_path, **kwargs):
            captured.append({"cls": "SentenceTransformer", "model": model_name_or_path, "kwargs": kwargs})

    class FakeCE:
        def __init__(self, model_name, **kwargs):
            captured.append({"cls": "CrossEncoder", "model": model_name, "kwargs": kwargs})

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=FakeST, CrossEncoder=FakeCE),
    )

    emb = SentenceTransformerEmbeddingProvider(model_id="BAAI/bge-m3", revision="sha-pinned-test")
    emb._ensure_loaded()

    ce = CrossEncoderNextStepReranker(model_id="Qwen/Qwen3-Reranker-0.6B", revision="sha-pinned-test")
    ce._ensure_loaded()

    assert len(captured) == 2
    st_call, ce_call = captured
    assert st_call["kwargs"]["trust_remote_code"] is False
    assert st_call["kwargs"]["model_kwargs"]["use_safetensors"] is True
    assert st_call["kwargs"]["revision"] == "sha-pinned-test"

    assert ce_call["kwargs"]["trust_remote_code"] is False
    assert ce_call["kwargs"]["automodel_args"]["use_safetensors"] is True
    assert ce_call["kwargs"]["revision"] == "sha-pinned-test"


def test_model_comparison_benchmark_and_cost_benefit_recommendation(tmp_path: Path):
    run_seed_pilot(tmp_path, snapshot_id="bench_v4")
    store = AnalyticalStore(tmp_path / "data" / "processed")
    ledger = GovernanceLedger(tmp_path / "data" / "ledger.sqlite")

    res = compare_embedding_models(
        pages=store.load_pages("bench_v4"),
        sections=store.load_sections("bench_v4"),
        labels=ledger.list_labels(split="all", limit=1000),
        sf_baseline=store.load_sf_baseline("bench_v4"),
        backends=["tfidf_svd"],
    )
    assert res["winner_backend"] == "tfidf_svd"
    assert res["models_compared"][0]["full_pipeline_ndcg10"] >= 0.90
    assert "Manter 'tfidf_svd'" in res["recommendation"]


def test_postgres_pgvector_repository_uses_exact_cosine_and_parameterized_sql():
    recorded_queries: list[tuple[str, tuple]] = []

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query: str, params=None):
            recorded_queries.append((query, tuple(params or ())))

        def fetchall(self):
            return [("https://site.com/alvo", "checklist", "Checklist 301", 200, True, 0.91)]

    class FakeConn:
        def __init__(self):
            self.committed = False

        def cursor(self):
            return FakeCursor()

        def commit(self):
            self.committed = True

    conn = FakeConn()
    repo = PostgresPgvectorRepository(connection=conn)

    upserted = repo.upsert_section_vectors(
        "snap_1",
        [
            {
                "section_uid": "sec_1",
                "url": "https://site.com/a",
                "heading_path": "H1 > H2",
                "section_index": 0,
                "text_content": "Texto editorial",
                "text_hash": "hash1",
                "embedding": [0.1, 0.2, 0.3],
            }
        ],
    )
    assert upserted == 1
    assert conn.committed is True
    assert "%s::vector" in recorded_queries[0][0]

    hits = repo.search_similar_pages_exact("snap_1", [0.1, 0.2, 0.3], exclude_url="https://site.com/a", top_k=5)
    assert len(hits) == 1
    assert hits[0]["cosine_similarity"] == 0.91
    assert "<=>" in recorded_queries[1][0]
    assert format_pgvector_literal([0.1, 0.2]) == "[0.100000,0.200000]"


def test_bigquery_ndjson_export_preserves_grain_and_contracts(tmp_path: Path):
    run_seed_pilot(tmp_path, snapshot_id="bq_v4")
    store = AnalyticalStore(tmp_path / "data" / "processed")
    ledger = GovernanceLedger(tmp_path / "data" / "ledger.sqlite")

    ints = [InterventionRecord(**r) for r in ledger.list_interventions(snapshot_id="bq_v4", limit=200)]
    files = export_bigquery_ndjson(
        output_dir=tmp_path / "bq_out",
        snapshot_id="bq_v4",
        pages=store.load_pages("bq_v4"),
        edges=store.load_edges("bq_v4"),
        behavior=store.load_behavior("bq_v4"),
        interventions=ints,
    )
    assert set(files.keys()) == {"bq_pages", "bq_edges", "bq_behavior_url_period", "bq_interventions"}

    beh_lines = Path(files["bq_behavior_url_period"]).read_text(encoding="utf-8").splitlines()
    assert len(beh_lines) >= 10
    first_beh = json.loads(beh_lines[0])
    assert first_beh["grain"] == "landing_url_period"
