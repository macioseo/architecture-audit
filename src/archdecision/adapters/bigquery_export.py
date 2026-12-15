"""Exportador NDJSON pronto para carga no BigQuery (`bq load --source_format=NEWLINE_DELIMITED_JSON`).

Mantém estritamente o grão `(landing_url, período)` nos dados comportamentais e omite PII.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from archdecision.schemas import BehavioralRecord, InterventionRecord, LinkEdgeRecord, PageRecord


def export_bigquery_ndjson(
    output_dir: str | Path,
    snapshot_id: str,
    pages: list[PageRecord],
    edges: list[LinkEdgeRecord],
    behavior: list[BehavioralRecord],
    interventions: list[InterventionRecord],
) -> dict[str, str]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    files: dict[str, str] = {}

    def _write(name: str, records: list[dict]) -> None:
        p = out / f"{name}.ndjson"
        p.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + ("\n" if records else ""),
            encoding="utf-8",
        )
        files[name] = str(p)

    _write(
        "bq_pages",
        [
            {
                "snapshot_id": snapshot_id,
                "document_id": p.document_id,
                "url": p.url,
                "canonical_url": p.canonical_url,
                "http_status": p.http_status,
                "indexable": p.indexable,
                "template": p.template,
                "page_role": p.page_role,
                "presentation_role": p.presentation_role,
                "cluster_id": p.cluster_id,
                "click_depth": p.click_depth,
                "inlinks_count": p.inlinks_count,
                "content_hash": p.content_hash,
                "lead_value_brl": p.lead_value_brl,
                "proof_inventory_count": p.proof_inventory_count,
            }
            for p in pages
        ],
    )
    _write("bq_edges", [e.model_dump() for e in edges])
    _write("bq_behavior_url_period", [b.model_dump() for b in behavior])
    _write(
        "bq_interventions",
        [
            {
                "intervention_id": i.intervention_id,
                "snapshot_id": i.snapshot_id,
                "document_id": i.document_id,
                "site_domain": i.site_domain,
                "analyzed_unit": i.analyzed_unit,
                "proposed_decision": i.proposed_decision,
                "change_scope": i.change_scope,
                "intervention_type": i.intervention_type,
                "eligibility_mode": i.eligibility_mode,
                "source_url": i.source_url,
                "target_url": i.target_url,
                "relation_type": i.relation_type,
                "editorial_quality_score": i.editorial_quality_score,
                "editorial_quality_grade": i.editorial_quality_grade,
                "business_priority_score": i.business_priority_score,
                "business_priority_tier": i.business_priority_tier,
                "status": i.status,
                "model_version": i.model_version,
                "updated_at": i.updated_at,
            }
            for i in interventions
        ],
    )
    return files
