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

from archdecision.schemas import (
    EvaluationLabelRecord,
    InterventionRecord,
    InterventionStatus,
    utc_now_iso,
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
                        intervention_id, snapshot_id, site_domain, intervention_type, eligibility_mode,
                        source_url, source_template, source_role, section_uid, heading_path, excerpt,
                        current_target_url, target_url, target_role, relation_type, suggested_anchor,
                        rationale, contraindications_json, semantic_evidence_json, structural_evidence_json,
                        behavioral_evidence_json, business_editorial_json, editorial_quality_score,
                        editorial_quality_grade, business_priority_score, business_priority_tier,
                        measurement_plan_json, experiment_group, status, reviewer,
                        rejection_reason_code, review_notes, model_version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(intervention_id) DO UPDATE SET
                        snapshot_id=excluded.snapshot_id,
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
                        item.intervention_type,
                        item.eligibility_mode,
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
                "editorial_acceptance_rate": acceptance_rate,
                "rejection_reasons": [dict(r) for r in rejection_rows],
                "by_template": [dict(r) for r in template_rows],
                "evaluation_labels_count": label_count,
            }
