"""Ponte de evidências estruturadas para execução assistida por Gemini no Antigravity.

Regra: a LLM recebe apenas as evidências coletadas pelo motor (sem inventar métricas ou motivos)
e devolve explicações editoriais, âncoras naturais ou lacunas de prova E-E-A-T validáveis.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from archdecision.storage.ledger import GovernanceLedger


def export_evidence_pack(
    ledger: GovernanceLedger,
    output_path: str | Path,
    status: str = "proposed",
    limit: int = 50,
) -> dict[str, Any]:
    """Exporta lote JSONL pronto para revisão/enriquecimento assistido por Gemini no Antigravity."""
    items = ledger.list_interventions(status=status, limit=limit)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    for item in items:
        pack_record = {
            "intervention_id": item["intervention_id"],
            "task": "refine_anchor_rationale_and_eeat_gap",
            "instructions": (
                "Com base ESTRITAMENTE nas evidências abaixo, refine suggested_anchor (natural, sem keyword stuffing), "
                "escreva rationale em 1 frase explicando qual próxima dúvida do leitor o destino resolve e liste eventuais "
                "lacunas concretas de prova (E-E-A-T). Não invente métricas nem altere scores."
            ),
            "source_url": item["source_url"],
            "heading_path": item["heading_path"],
            "excerpt": item["excerpt"],
            "current_target_url": item["current_target_url"],
            "target_url": item["target_url"],
            "target_role": item["target_role"],
            "relation_type": item["relation_type"],
            "collected_evidence": {
                "semantic": item["semantic_evidence"],
                "structural": item["structural_evidence"],
                "behavioral": item["behavioral_evidence"],
                "business_editorial": item["business_editorial"],
                "contraindications": item["contraindications"],
            },
            "expected_output_schema": {
                "intervention_id": item["intervention_id"],
                "suggested_anchor": "string",
                "rationale": "string",
                "eeat_gap_note": "string",
            },
        }
        lines.append(json.dumps(pack_record, ensure_ascii=False))

    out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return {"exported_count": len(lines), "output_path": str(out)}


def import_llm_annotations(
    ledger: GovernanceLedger,
    input_path: str | Path,
    actor: str = "gemini_antigravity",
) -> dict[str, Any]:
    """Importa anotações JSONL produzidas no Antigravity preservando o histórico do Ledger."""
    inp = Path(input_path)
    if not inp.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {inp}")

    updated = 0
    skipped = 0
    for line in inp.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        iid = str(rec.get("intervention_id", "")).strip()
        current = ledger.get_intervention(iid)
        if not current:
            skipped += 1
            continue

        new_anchor = str(rec.get("suggested_anchor") or current["suggested_anchor"]).strip()
        gap_note = str(rec.get("eeat_gap_note") or "").strip()
        extra_note = f"[Gemini/Antigravity] {gap_note}" if gap_note else current["review_notes"]
        ledger.review_intervention(
            intervention_id=iid,
            status=current["status"],
            reviewer=actor,
            rejection_reason_code=current["rejection_reason_code"],
            review_notes=extra_note,
            suggested_anchor=new_anchor,
        )
        updated += 1

    return {"updated_count": updated, "skipped_count": skipped}
