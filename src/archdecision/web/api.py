"""API FastAPI para operação da fila de intervenções, rotulagem pt-BR, ablação e governança.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from archdecision.decisions.antigravity_bridge import export_evidence_pack
from archdecision.eval.ablation import run_ablation_benchmark
from archdecision.retrieval.embeddings import create_embedding_provider
from archdecision.retrieval.hybrid import HybridNextStepRetriever
from archdecision.retrieval.reranker import create_reranker
from archdecision.schemas import (
    EligibilityMode,
    EvaluationLabelRecord,
    InterventionStatus,
    RelationType,
)
from archdecision.storage.analytical import AnalyticalStore
from archdecision.storage.ledger import GovernanceLedger


class ReviewPayload(BaseModel):
    status: InterventionStatus
    reviewer: str = "editorial"
    rejection_reason_code: str = ""
    review_notes: str = ""
    suggested_anchor: str | None = None
    experiment_group: str | None = None


class LabelUpsertPayload(BaseModel):
    label_id: str | None = None
    site_domain: str = "consultoriaseo-piloto.com.br"
    source_url: str
    source_template: str = "editorial_guide"
    section_uid: str
    heading_path: str
    excerpt: str
    target_url: str
    relevance_grade: int = Field(ge=0, le=3)
    expected_relation: RelationType = "explica"
    negative_type: str = ""
    eligibility_mode: EligibilityMode = "seo"
    split: str = "test"
    cluster_id: str = ""
    annotator: str = "editorial_ui"
    notes: str = ""


class ConceptReviewPayload(BaseModel):
    decision: str = Field(pattern="^(accepted|rejected)$")


def create_app(root_dir: str | Path = ".") -> FastAPI:
    root = Path(root_dir).resolve()
    if (root / "ledger.sqlite").exists() or (root / "raw").exists():
        db_path = root / "ledger.sqlite"
        proc_dir = root / "processed"
    else:
        db_path = root / "data" / "ledger.sqlite"
        proc_dir = root / "data" / "processed"
    static_dir = Path(__file__).resolve().parent / "static"

    ledger = GovernanceLedger(db_path)
    store = AnalyticalStore(proc_dir)

    app = FastAPI(
        title="ArchDecision — Motor de Decisões sobre Arquitetura Web",
        version="0.2.0",
        description="Fila revisável de intervenções verificáveis, taxonomia SKOS, mapa da arquitetura, rotulagem pt-BR e governança.",
    )
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/api/summary")
    def get_summary() -> dict[str, Any]:
        snapshots = ledger.list_snapshots()
        gov = ledger.get_governance_summary()
        latest_bench = ledger.get_latest_benchmark()
        return {
            "latest_snapshot": snapshots[0] if snapshots else None,
            "snapshots_count": len(snapshots),
            "governance": gov,
            "latest_benchmark_delta": (
                latest_bench["results"]["delta_vs_screaming_frog"] if latest_bench else None
            ),
        }

    @app.get("/api/interventions")
    def list_interventions(
        status: str = Query("all"),
        intervention_type: str = Query("all"),
        eligibility_mode: str = Query("all"),
        relation_type: str = Query("all"),
        change_scope: str = Query("all"),
        limit: int = Query(200, ge=1, le=500),
    ) -> dict[str, Any]:
        items = ledger.list_interventions(
            status=status,
            intervention_type=intervention_type,
            eligibility_mode=eligibility_mode,
            relation_type=relation_type,
            change_scope=change_scope,
            limit=limit,
        )
        return {"count": len(items), "items": items}

    @app.get("/api/interventions/{intervention_id}")
    def get_intervention(intervention_id: str) -> dict[str, Any]:
        item = ledger.get_intervention(intervention_id)
        if not item:
            raise HTTPException(status_code=404, detail="Intervenção não encontrada.")
        return item

    @app.post("/api/interventions/{intervention_id}/review")
    def review_intervention(intervention_id: str, payload: ReviewPayload) -> dict[str, Any]:
        if payload.status == "rejected" and not payload.rejection_reason_code:
            raise HTTPException(
                status_code=422,
                detail="Informe o motivo estruturado de rejeição para alimentar a governança.",
            )
        updated = ledger.review_intervention(
            intervention_id=intervention_id,
            status=payload.status,
            reviewer=payload.reviewer,
            rejection_reason_code=payload.rejection_reason_code,
            review_notes=payload.review_notes,
            suggested_anchor=payload.suggested_anchor,
            experiment_group=payload.experiment_group,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Intervenção não encontrada.")
        return updated

    @app.get("/api/labels")
    def list_labels(split: str = Query("all"), limit: int = Query(500, ge=1, le=1000)) -> dict[str, Any]:
        items = ledger.list_labels(split=split, limit=limit)
        return {"count": len(items), "items": items}

    @app.post("/api/labels")
    def upsert_label(payload: LabelUpsertPayload) -> dict[str, Any]:
        lid = payload.label_id or (
            "lbl_" + hashlib.sha1(f"{payload.section_uid}|{payload.target_url}|{payload.eligibility_mode}".encode("utf-8")).hexdigest()[:12]
        )
        record = EvaluationLabelRecord(
            label_id=lid,
            site_domain=payload.site_domain,
            source_url=payload.source_url,
            source_template=payload.source_template,
            section_uid=payload.section_uid,
            heading_path=payload.heading_path,
            excerpt=payload.excerpt,
            target_url=payload.target_url,
            relevance_grade=payload.relevance_grade,
            expected_relation=payload.expected_relation,
            negative_type=payload.negative_type,
            eligibility_mode=payload.eligibility_mode,
            split="train" if payload.split == "train" else "test",
            cluster_id=payload.cluster_id,
            annotator=payload.annotator,
            notes=payload.notes,
        )
        ledger.upsert_labels([record])
        return {"saved": True, "label": record.model_dump()}

    @app.get("/api/benchmark")
    def get_benchmark() -> dict[str, Any]:
        latest = ledger.get_latest_benchmark()
        if not latest:
            return {"available": False, "message": "Nenhum benchmark executado ainda."}
        return {"available": True, **latest}

    @app.post("/api/benchmark/run")
    def trigger_benchmark(split: str = Query("test"), mode: EligibilityMode = Query("seo")) -> dict[str, Any]:
        snapshots = ledger.list_snapshots()
        if not snapshots:
            raise HTTPException(status_code=400, detail="Nenhum snapshot ingerido.")
        snap_id = snapshots[0]["snapshot_id"]
        pages = store.load_pages(snap_id)
        sections = store.load_sections(snap_id)
        sf_baseline = store.load_sf_baseline(snap_id)
        emb = create_embedding_provider("tfidf_svd")
        rr = create_reranker("feature_next_step")
        retriever = HybridNextStepRetriever(pages, sections, emb, rr)
        labels = ledger.list_labels(split="all", limit=1000)
        res = run_ablation_benchmark(
            retriever=retriever,
            sections=sections,
            labels=labels,
            sf_baseline=sf_baseline,
            split=split,
            mode=mode,
        )
        run_id = ledger.save_benchmark_run(snap_id, res["labels_evaluated"], res)
        return {"run_id": run_id, "results": res}

    @app.get("/api/three-maps")
    def get_three_maps() -> dict[str, Any]:
        snapshots = ledger.list_snapshots()
        if not snapshots:
            return {"available": False}
        snap_id = snapshots[0]["snapshot_id"]
        p = store.snapshot_dir(snap_id) / "three_maps_audit.json"
        if not p.exists():
            return {"available": False}
        return {"available": True, "snapshot_id": snap_id, **json.loads(p.read_text(encoding="utf-8"))}

    @app.get("/api/experiment-split")
    def get_experiment_split() -> dict[str, Any]:
        snapshots = ledger.list_snapshots()
        if not snapshots:
            return {"available": False}
        snap_id = snapshots[0]["snapshot_id"]
        p = store.snapshot_dir(snap_id) / "experiment_split.json"
        if not p.exists():
            return {"available": False}
        return {"available": True, "snapshot_id": snap_id, **json.loads(p.read_text(encoding="utf-8"))}

    @app.post("/api/export-llm-pack")
    def trigger_llm_pack(status: str = Query("proposed")) -> dict[str, Any]:
        out_path = proc_dir / "llm_packs" / f"antigravity_pack_{status}.jsonl"
        return export_evidence_pack(ledger, out_path, status=status)

    @app.get("/api/architecture-map")
    def get_architecture_map() -> dict[str, Any]:
        snapshots = ledger.list_snapshots()
        if not snapshots:
            return {"available": False}
        snap_id = snapshots[0]["snapshot_id"]
        p = store.snapshot_dir(snap_id) / "artifacts" / "architecture_map.json"
        if not p.exists():
            return {"available": False}
        return {"available": True, **json.loads(p.read_text(encoding="utf-8"))}

    @app.get("/api/taxonomy")
    def get_taxonomy() -> dict[str, Any]:
        return {
            "concepts": ledger.list_taxonomy_concepts(),
            "editorial_assignments": ledger.list_concept_assignments(source="editorial_approved"),
            "model_suggestions": ledger.list_concept_assignments(source="model_suggested"),
            "documents_count": len(ledger.list_documents()),
        }

    @app.post("/api/taxonomy/assignments/{assignment_id}/review")
    def review_taxonomy_assignment(assignment_id: str, payload: ConceptReviewPayload) -> dict[str, Any]:
        updated = ledger.review_concept_assignment(assignment_id, payload.decision)
        if not updated:
            raise HTTPException(status_code=404, detail="Atribuição de conceito não encontrada.")
        return updated

    return app
