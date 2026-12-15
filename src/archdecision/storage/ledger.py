"""Ledger operacional em SQLite para governança editorial, rotulagem e auditoria.

Mantém histórico imutável de eventos (aprovações, rejeições, motivos, publicações e verificações).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from archdecision.domain.models import ConceptAssignment, DocumentRecord, TaxonomyConcept
from archdecision.schemas import (
    EvaluationLabelRecord,
    InterventionRecord,
    InterventionStatus,
    utc_now_iso,
)

V02_INTERVENTION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("document_id", "TEXT NOT NULL DEFAULT ''"),
    ("analyzed_unit", "TEXT NOT NULL DEFAULT 'passage'"),
    ("observed_problem", "TEXT NOT NULL DEFAULT ''"),
    ("proposed_decision", "TEXT NOT NULL DEFAULT 'interligar'"),
    ("discarded_alternative", "TEXT NOT NULL DEFAULT ''"),
    ("page_region", "TEXT NOT NULL DEFAULT ''"),
    ("change_scope", "TEXT NOT NULL DEFAULT 'pontual'"),
)


class GovernanceLedger:
    def __init__(self, db_path: str | Path, schema_sql_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if schema_sql_path is None:
            schema_sql_path = Path(__file__).resolve().parents[3] / "sql" / "pilot_sqlite.sql"
        self.schema_sql_path = Path(schema_sql_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        schema_sql = self.schema_sql_path.read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.executescript(schema_sql)
            # Migração idempotente para bancos v0.1.0 já existentes
            existing_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(interventions)").fetchall()
            }
            for col_name, col_def in V02_INTERVENTION_COLUMNS:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE interventions ADD COLUMN {col_name} {col_def}")

    def register_snapshot(
        self,
        snapshot_id: str,
        site_domain: str,
        source_system: str,
        extraction_version: str,
        embedding_model_id: str,
        reranker_model_id: str,
        notes: str = "",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO snapshots (
                    snapshot_id, site_domain, source_system, extraction_version,
                    embedding_model_id, reranker_model_id, created_at, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(snapshot_id) DO UPDATE SET
                    embedding_model_id=excluded.embedding_model_id,
                    reranker_model_id=excluded.reranker_model_id,
                    notes=excluded.notes
                """,
                (
                    snapshot_id,
                    site_domain,
                    source_system,
                    extraction_version,
                    embedding_model_id,
                    reranker_model_id,
                    utc_now_iso(),
                    notes,
                ),
            )

    def list_snapshots(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM snapshots ORDER BY created_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_interventions(self, items: list[InterventionRecord], actor: str = "engine") -> int:
        now = utc_now_iso()
        count = 0
        with self._connect() as conn:
            for item in items:
                existing = conn.execute(
                    "SELECT status, reviewer, rejection_reason_code, review_notes FROM interventions WHERE intervention_id = ?",
                    (item.intervention_id,),
                ).fetchone()

                # Preserva decisão humana se já revisada (anti-tirania da adaptação)
                status = existing["status"] if existing and existing["status"] != "proposed" else item.status
                reviewer = existing["reviewer"] if existing and existing["reviewer"] else item.reviewer
                rejection_code = (
                    existing["rejection_reason_code"]
                    if existing and existing["rejection_reason_code"]
                    else item.rejection_reason_code
                )
                review_notes = (
                    existing["review_notes"] if existing and existing["review_notes"] else item.review_notes
                )

                conn.execute(
                    """
                    INSERT INTO interventions (
                        intervention_id, snapshot_id, site_domain, document_id, intervention_type, eligibility_mode,
                        analyzed_unit, observed_problem, proposed_decision, discarded_alternative,
                        page_region, change_scope,
                        source_url, source_template, source_role, section_uid, heading_path, excerpt,
                        current_target_url, target_url, target_role, relation_type, suggested_anchor,
                        rationale, contraindications_json, semantic_evidence_json, structural_evidence_json,
                        behavioral_evidence_json, business_editorial_json, editorial_quality_score,
                        editorial_quality_grade, business_priority_score, business_priority_tier,
                        measurement_plan_json, experiment_group, status, reviewer,
                        rejection_reason_code, review_notes, model_version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(intervention_id) DO UPDATE SET
                        snapshot_id=excluded.snapshot_id,
                        document_id=excluded.document_id,
                        analyzed_unit=excluded.analyzed_unit,
                        observed_problem=excluded.observed_problem,
                        proposed_decision=excluded.proposed_decision,
                        discarded_alternative=excluded.discarded_alternative,
                        page_region=excluded.page_region,
                        change_scope=excluded.change_scope,
                        suggested_anchor=excluded.suggested_anchor,
                        rationale=excluded.rationale,
                        contraindications_json=excluded.contraindications_json,
                        semantic_evidence_json=excluded.semantic_evidence_json,
                        structural_evidence_json=excluded.structural_evidence_json,
                        behavioral_evidence_json=excluded.behavioral_evidence_json,
                        business_editorial_json=excluded.business_editorial_json,
                        editorial_quality_score=excluded.editorial_quality_score,
                        editorial_quality_grade=excluded.editorial_quality_grade,
                        business_priority_score=excluded.business_priority_score,
                        business_priority_tier=excluded.business_priority_tier,
                        measurement_plan_json=excluded.measurement_plan_json,
                        model_version=excluded.model_version,
                        updated_at=excluded.updated_at
                    """,
                    (
                        item.intervention_id,
                        item.snapshot_id,
                        item.site_domain,
                        item.document_id,
                        item.intervention_type,
                        item.eligibility_mode,
                        item.analyzed_unit,
                        item.observed_problem,
                        item.proposed_decision,
                        item.discarded_alternative,
                        item.page_region,
                        item.change_scope,
                        item.source_url,
                        item.source_template,
                        item.source_role,
                        item.section_uid,
                        item.heading_path,
                        item.excerpt,
                        item.current_target_url,
                        item.target_url,
                        item.target_role,
                        item.relation_type,
                        item.suggested_anchor,
                        item.rationale,
                        json.dumps(item.contraindications, ensure_ascii=False),
                        item.semantic_evidence.model_dump_json(),
                        item.structural_evidence.model_dump_json(),
                        item.behavioral_evidence.model_dump_json(),
                        item.business_editorial.model_dump_json(),
                        item.editorial_quality_score,
                        item.editorial_quality_grade,
                        item.business_priority_score,
                        item.business_priority_tier,
                        item.measurement_plan.model_dump_json(),
                        item.experiment_group,
                        status,
                        reviewer,
                        rejection_code,
                        review_notes,
                        item.model_version,
                        item.created_at,
                        now,
                    ),
                )
                if not existing:
                    self._record_event(
                        conn,
                        item.intervention_id,
                        "created",
                        actor,
                        {"model_version": item.model_version, "snapshot_id": item.snapshot_id},
                    )
                count += 1
        return count

    def _record_event(
        self,
        conn: sqlite3.Connection,
        intervention_id: str,
        event_type: str,
        actor: str,
        payload: dict[str, Any],
    ) -> None:
        conn.execute(
            """
            INSERT INTO intervention_events (event_id, intervention_id, event_type, actor, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                f"evt_{uuid.uuid4().hex[:12]}",
                intervention_id,
                event_type,
                actor,
                json.dumps(payload, ensure_ascii=False),
                utc_now_iso(),
            ),
        )

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["contraindications"] = json.loads(d.pop("contraindications_json"))
        d["semantic_evidence"] = json.loads(d.pop("semantic_evidence_json"))
        d["structural_evidence"] = json.loads(d.pop("structural_evidence_json"))
        d["behavioral_evidence"] = json.loads(d.pop("behavioral_evidence_json"))
        d["business_editorial"] = json.loads(d.pop("business_editorial_json"))
        d["measurement_plan"] = json.loads(d.pop("measurement_plan_json"))
        return d

    def list_interventions(
        self,
        status: str | None = None,
        intervention_type: str | None = None,
        eligibility_mode: str | None = None,
        relation_type: str | None = None,
        change_scope: str | None = None,
        snapshot_id: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status and status != "all":
            clauses.append("status = ?")
            params.append(status)
        if intervention_type and intervention_type != "all":
            clauses.append("intervention_type = ?")
            params.append(intervention_type)
        if eligibility_mode and eligibility_mode != "all":
            clauses.append("eligibility_mode = ?")
            params.append(eligibility_mode)
        if relation_type and relation_type != "all":
            clauses.append("relation_type = ?")
            params.append(relation_type)
        if change_scope and change_scope != "all":
            clauses.append("change_scope = ?")
            params.append(change_scope)
        if snapshot_id:
            clauses.append("snapshot_id = ?")
            params.append(snapshot_id)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"""
            SELECT * FROM interventions
            {where_sql}
            ORDER BY
                CASE business_priority_tier WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 4 END,
                editorial_quality_score DESC
            LIMIT ?
        """
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def get_intervention(self, intervention_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM interventions WHERE intervention_id = ?", (intervention_id,)
            ).fetchone()
            if not row:
                return None
            item = self._row_to_dict(row)
            events = conn.execute(
                "SELECT * FROM intervention_events WHERE intervention_id = ? ORDER BY created_at DESC",
                (intervention_id,),
            ).fetchall()
            item["events"] = [
                {**dict(e), "payload": json.loads(e["payload_json"])} for e in events
            ]
            verifications = conn.execute(
                "SELECT * FROM verification_runs WHERE intervention_id = ? ORDER BY checked_at DESC",
                (intervention_id,),
            ).fetchall()
            item["verifications"] = [
                {**dict(v), "details": json.loads(v["details_json"])} for v in verifications
            ]
            return item

    def review_intervention(
        self,
        intervention_id: str,
        status: InterventionStatus,
        reviewer: str = "editorial",
        rejection_reason_code: str = "",
        review_notes: str = "",
        suggested_anchor: str | None = None,
        experiment_group: str | None = None,
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._connect() as conn:
            current = conn.execute(
                "SELECT * FROM interventions WHERE intervention_id = ?", (intervention_id,)
            ).fetchone()
            if not current:
                return None

            new_anchor = suggested_anchor if suggested_anchor is not None else current["suggested_anchor"]
            new_group = experiment_group if experiment_group is not None else current["experiment_group"]
            conn.execute(
                """
                UPDATE interventions
                SET status = ?, reviewer = ?, rejection_reason_code = ?, review_notes = ?,
                    suggested_anchor = ?, experiment_group = ?, updated_at = ?
                WHERE intervention_id = ?
                """,
                (
                    status,
                    reviewer,
                    rejection_reason_code,
                    review_notes,
                    new_anchor,
                    new_group,
                    now,
                    intervention_id,
                ),
            )
            self._record_event(
                conn,
                intervention_id,
                status,
                reviewer,
                {
                    "previous_status": current["status"],
                    "rejection_reason_code": rejection_reason_code,
                    "review_notes": review_notes,
                    "suggested_anchor": new_anchor,
                    "experiment_group": new_group,
                },
            )
        return self.get_intervention(intervention_id)

    def record_verification(
        self,
        intervention_id: str,
        source_http_status: int | None,
        link_found_in_page: bool,
        link_found_in_section: bool,
        anchor_matched: bool,
        found_anchor: str,
        target_http_status: int | None,
        passed: bool,
        details: dict[str, Any],
        actor: str = "verifier",
    ) -> str:
        verification_id = f"ver_{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        new_status: InterventionStatus = "verified" if passed else "verification_failed"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO verification_runs (
                    verification_id, intervention_id, checked_at, source_http_status,
                    link_found_in_page, link_found_in_section, anchor_matched,
                    found_anchor, target_http_status, passed, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    verification_id,
                    intervention_id,
                    now,
                    source_http_status,
                    int(link_found_in_page),
                    int(link_found_in_section),
                    int(anchor_matched),
                    found_anchor,
                    target_http_status,
                    int(passed),
                    json.dumps(details, ensure_ascii=False),
                ),
            )
            conn.execute(
                "UPDATE interventions SET status = ?, updated_at = ? WHERE intervention_id = ?",
                (new_status, now, intervention_id),
            )
            self._record_event(
                conn,
                intervention_id,
                new_status,
                actor,
                {"verification_id": verification_id, "passed": passed, **details},
            )
        return verification_id

    def upsert_labels(self, labels: list[EvaluationLabelRecord]) -> int:
        now = utc_now_iso()
        with self._connect() as conn:
            for lbl in labels:
                conn.execute(
                    """
                    INSERT INTO evaluation_labels (
                        label_id, site_domain, source_url, source_template, section_uid,
                        heading_path, excerpt, target_url, relevance_grade, expected_relation,
                        negative_type, eligibility_mode, split, cluster_id, annotator,
                        notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(label_id) DO UPDATE SET
                        relevance_grade=excluded.relevance_grade,
                        expected_relation=excluded.expected_relation,
                        negative_type=excluded.negative_type,
                        annotator=excluded.annotator,
                        notes=excluded.notes,
                        updated_at=excluded.updated_at
                    """,
                    (
                        lbl.label_id,
                        lbl.site_domain,
                        lbl.source_url,
                        lbl.source_template,
                        lbl.section_uid,
                        lbl.heading_path,
                        lbl.excerpt,
                        lbl.target_url,
                        lbl.relevance_grade,
                        lbl.expected_relation,
                        lbl.negative_type,
                        lbl.eligibility_mode,
                        lbl.split,
                        lbl.cluster_id,
                        lbl.annotator,
                        lbl.notes,
                        lbl.created_at,
                        now,
                    ),
                )
        return len(labels)

    def list_labels(self, split: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
        where_sql = "WHERE split = ?" if split and split != "all" else ""
        params: list[Any] = [split] if split and split != "all" else []
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM evaluation_labels {where_sql} ORDER BY updated_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def save_benchmark_run(self, snapshot_id: str, dataset_size: int, results: dict[str, Any]) -> str:
        run_id = f"bench_{uuid.uuid4().hex[:10]}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO benchmark_runs (run_id, snapshot_id, executed_at, dataset_size, results_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (run_id, snapshot_id, utc_now_iso(), dataset_size, json.dumps(results, ensure_ascii=False)),
            )
        return run_id

    def get_latest_benchmark(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM benchmark_runs ORDER BY executed_at DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            out = dict(row)
            out["results"] = json.loads(out.pop("results_json"))
            return out

    def get_governance_summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            status_rows = conn.execute(
                "SELECT status, COUNT(*) as cnt FROM interventions GROUP BY status"
            ).fetchall()
            rejection_rows = conn.execute(
                """
                SELECT rejection_reason_code, COUNT(*) as cnt
                FROM interventions
                WHERE status = 'rejected' AND rejection_reason_code != ''
                GROUP BY rejection_reason_code
                ORDER BY cnt DESC
                """
            ).fetchall()
            template_rows = conn.execute(
                """
                SELECT source_template,
                       COUNT(*) as total,
                       SUM(CASE WHEN status IN ('approved','published','verified') THEN 1 ELSE 0 END) as accepted,
                       SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected
                FROM interventions
                GROUP BY source_template
                """
            ).fetchall()
            label_count = conn.execute("SELECT COUNT(*) FROM evaluation_labels").fetchone()[0]

            by_status = {r["status"]: r["cnt"] for r in status_rows}
            reviewed = (
                by_status.get("approved", 0)
                + by_status.get("published", 0)
                + by_status.get("verified", 0)
                + by_status.get("rejected", 0)
            )
            accepted = (
                by_status.get("approved", 0)
                + by_status.get("published", 0)
                + by_status.get("verified", 0)
            )
            acceptance_rate = round(accepted / reviewed, 4) if reviewed > 0 else None

            return {
                "total_interventions": sum(by_status.values()),
                "by_status": by_status,
                "inconclusive_count": by_status.get("inconclusive", 0),
                "editorial_acceptance_rate": acceptance_rate,
                "rejection_reasons": [dict(r) for r in rejection_rows],
                "by_template": [dict(r) for r in template_rows],
                "evaluation_labels_count": label_count,
            }

    # --- Identidade Editorial (GOV.UK — ADR-0002) & Taxonomia SKOS (ADR-0003) ---

    def upsert_documents(self, docs: list[DocumentRecord]) -> int:
        with self._connect() as conn:
            for doc in docs:
                existing = conn.execute(
                    "SELECT first_seen_snapshot, known_urls_json FROM documents WHERE document_id = ?",
                    (doc.document_id,),
                ).fetchone()
                first_snap = existing["first_seen_snapshot"] if existing else doc.first_seen_snapshot
                prev_urls = json.loads(existing["known_urls_json"]) if existing else []
                merged_urls = list(dict.fromkeys([*prev_urls, *doc.known_urls, doc.current_url]))
                conn.execute(
                    """
                    INSERT INTO documents (
                        document_id, site_domain, canonical_url, current_url, presentation_role,
                        first_seen_snapshot, latest_snapshot, latest_content_hash, known_urls_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(document_id) DO UPDATE SET
                        canonical_url=excluded.canonical_url,
                        current_url=excluded.current_url,
                        presentation_role=excluded.presentation_role,
                        latest_snapshot=excluded.latest_snapshot,
                        latest_content_hash=excluded.latest_content_hash,
                        known_urls_json=excluded.known_urls_json
                    """,
                    (
                        doc.document_id,
                        doc.site_domain,
                        doc.canonical_url,
                        doc.current_url,
                        doc.presentation_role,
                        first_snap,
                        doc.latest_snapshot,
                        doc.latest_content_hash,
                        json.dumps(merged_urls, ensure_ascii=False),
                    ),
                )
        return len(docs)

    def list_documents(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY current_url").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["known_urls"] = json.loads(d.pop("known_urls_json"))
                out.append(d)
            return out

    def upsert_taxonomy_concepts(self, concepts: list[TaxonomyConcept]) -> int:
        with self._connect() as conn:
            for c in concepts:
                conn.execute(
                    """
                    INSERT INTO taxonomy_concepts (
                        concept_id, pref_label, alt_labels_json, broader_ids_json,
                        related_ids_json, editorial_owner, status, hub_url
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(concept_id) DO UPDATE SET
                        pref_label=excluded.pref_label,
                        alt_labels_json=excluded.alt_labels_json,
                        broader_ids_json=excluded.broader_ids_json,
                        related_ids_json=excluded.related_ids_json,
                        editorial_owner=excluded.editorial_owner,
                        status=excluded.status,
                        hub_url=excluded.hub_url
                    """,
                    (
                        c.concept_id,
                        c.pref_label,
                        json.dumps(c.alt_labels, ensure_ascii=False),
                        json.dumps(c.broader_ids, ensure_ascii=False),
                        json.dumps(c.related_ids, ensure_ascii=False),
                        c.editorial_owner,
                        c.status,
                        c.hub_url,
                    ),
                )
        return len(concepts)

    def list_taxonomy_concepts(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM taxonomy_concepts ORDER BY pref_label").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["alt_labels"] = json.loads(d.pop("alt_labels_json"))
                d["broader_ids"] = json.loads(d.pop("broader_ids_json"))
                d["related_ids"] = json.loads(d.pop("related_ids_json"))
                out.append(d)
            return out

    def upsert_concept_assignments(self, assignments: list[ConceptAssignment]) -> int:
        with self._connect() as conn:
            for a in assignments:
                # Nunca sobrescreve uma atribuição editorial aprovada com sugestão de modelo
                existing = conn.execute(
                    "SELECT source, status FROM concept_assignments WHERE assignment_id = ?",
                    (a.assignment_id,),
                ).fetchone()
                if existing and existing["source"] == "editorial_approved" and a.source == "model_suggested":
                    continue
                conn.execute(
                    """
                    INSERT INTO concept_assignments (
                        assignment_id, document_id, url, concept_id, source,
                        confidence, evidence_terms_json, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(assignment_id) DO UPDATE SET
                        confidence=excluded.confidence,
                        evidence_terms_json=excluded.evidence_terms_json,
                        status=CASE WHEN concept_assignments.source='editorial_approved'
                                    THEN concept_assignments.status ELSE excluded.status END
                    """,
                    (
                        a.assignment_id,
                        a.document_id,
                        a.url,
                        a.concept_id,
                        a.source,
                        a.confidence,
                        json.dumps(a.evidence_terms, ensure_ascii=False),
                        a.status,
                    ),
                )
        return len(assignments)

    def list_concept_assignments(self, source: str | None = None) -> list[dict[str, Any]]:
        where_sql = "WHERE source = ?" if source else ""
        params = [source] if source else []
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM concept_assignments {where_sql} ORDER BY url, confidence DESC",
                params,
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["evidence_terms"] = json.loads(d.pop("evidence_terms_json"))
                out.append(d)
            return out

    def review_concept_assignment(
        self,
        assignment_id: str,
        decision: str,  # "accepted" | "rejected"
    ) -> dict[str, Any] | None:
        if decision not in {"accepted", "rejected"}:
            raise ValueError("Decisão de atribuição deve ser 'accepted' ou 'rejected'.")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM concept_assignments WHERE assignment_id = ?",
                (assignment_id,),
            ).fetchone()
            if not row:
                return None
            new_source = "editorial_approved" if decision == "accepted" else row["source"]
            conn.execute(
                "UPDATE concept_assignments SET status = ?, source = ? WHERE assignment_id = ?",
                (decision, new_source, assignment_id),
            )
            updated = conn.execute(
                "SELECT * FROM concept_assignments WHERE assignment_id = ?",
                (assignment_id,),
            ).fetchone()
            d = dict(updated)
            d["evidence_terms"] = json.loads(d.pop("evidence_terms_json"))
            return d
