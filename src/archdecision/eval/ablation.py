"""Harness de ablação offline: compara Screaming Frog baseline vs Lexical vs Dense vs Hybrid vs Hybrid+Rerank+Rules.

Avalia exclusivamente na amostra rotulada (split='test' por padrão) sem vazamento entre clusters.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

from archdecision.eval.metrics import ndcg_at_k, precision_at_k
from archdecision.retrieval.hybrid import HybridNextStepRetriever
from archdecision.schemas import EligibilityMode, SectionRecord


def run_ablation_benchmark(
    retriever: HybridNextStepRetriever,
    sections: list[SectionRecord],
    labels: list[dict[str, Any]],
    sf_baseline: dict[tuple[str, str], float],
    split: str = "test",
    mode: EligibilityMode = "seo",
    min_editorial_quality: float = 0.48,
) -> dict[str, Any]:
    """Executa comparação controlada entre baseline Screaming Frog e cada etapa do pipeline."""
    filtered = [
        lbl for lbl in labels
        if (split == "all" or lbl.get("split") == split)
        and lbl.get("eligibility_mode", "seo") == mode
    ]
    sec_by_uid = {s.section_uid: s for s in sections}

    # Agrupa rótulos por seção
    by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for lbl in filtered:
        if lbl["section_uid"] in sec_by_uid:
            by_section[lbl["section_uid"]].append(lbl)

    strategies = [
        "baseline_screaming_frog",
        "lexical_bm25",
        "dense_only",
        "hybrid_rrf",
        "hybrid_rerank_rules",
    ]

    summary_rows: list[dict[str, Any]] = []
    for strat in strategies:
        p1_list: list[float] = []
        p5_list: list[float] = []
        ndcg10_list: list[float] = []
        abstention_cases = 0
        abstention_correct = 0
        total_recommended = 0
        ineligible_recommended = 0
        fp_by_template: dict[str, dict[str, int]] = defaultdict(lambda: {"recommended": 0, "false_positives": 0})

        t0 = time.perf_counter()
        for sec_uid, sec_labels in by_section.items():
            sec = sec_by_uid[sec_uid]
            tpl = sec_labels[0].get("source_template", "generic")
            grade_map = {l["target_url"]: int(l["relevance_grade"]) for l in sec_labels}
            neg_map = {l["target_url"]: str(l.get("negative_type", "")) for l in sec_labels}
            is_no_link_section = "__NONE__" in grade_map and grade_map["__NONE__"] >= 2

            if strat == "baseline_screaming_frog":
                # Baseline Screaming Frog: similaridade em nível de página sem nível de seção nem regras
                scored = [
                    (tgt, sf_baseline.get((sec.url, tgt), 0.0))
                    for tgt in retriever.target_urls
                    if tgt != sec.url and sf_baseline.get((sec.url, tgt), 0.0) > 0.0
                ]
                scored.sort(key=lambda x: x[1], reverse=True)
                ranked_targets = [u for u, _ in scored[:10]]
                emitted_targets = [u for u, s in scored[:3] if s >= 0.70]
            else:
                cands = retriever.retrieve_for_section(
                    section=sec,
                    mode=mode,
                    strategy=strat,
                    top_k_candidates=12,
                    top_n_return=10,
                )
                ranked_targets = [c.target_url for c in cands]
                if strat == "hybrid_rerank_rules":
                    emitted_targets = [
                        c.target_url
                        for c in cands
                        if not c.abstain_recommended and c.final_score >= min_editorial_quality
                    ][:3]
                else:
                    emitted_targets = ranked_targets[:3]

            if is_no_link_section:
                abstention_cases += 1
                if len(emitted_targets) == 0:
                    abstention_correct += 1
                for u in emitted_targets:
                    fp_by_template[tpl]["recommended"] += 1
                    fp_by_template[tpl]["false_positives"] += 1
                    total_recommended += 1
                    if neg_map.get(u) == "target_ineligible":
                        ineligible_recommended += 1
                continue

            # Avalia apenas seções que de fato têm destino relevante esperado
            eval_grades_ranked = [grade_map.get(u, 0) for u in ranked_targets]
            ideal_grades = [g for u, g in grade_map.items() if u != "__NONE__"]
            p1_list.append(precision_at_k(eval_grades_ranked, k=1, relevant_threshold=2))
            p5_list.append(precision_at_k(eval_grades_ranked, k=5, relevant_threshold=2))
            ndcg10_list.append(ndcg_at_k(eval_grades_ranked, ideal_grades, k=10))

            for u in emitted_targets:
                total_recommended += 1
                fp_by_template[tpl]["recommended"] += 1
                if grade_map.get(u, 0) < 2:
                    fp_by_template[tpl]["false_positives"] += 1
                if neg_map.get(u) == "target_ineligible":
                    ineligible_recommended += 1

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        n_eval = max(1, len(p1_list))
        avg_p1 = round(sum(p1_list) / n_eval, 4)
        avg_p5 = round(sum(p5_list) / n_eval, 4)
        avg_ndcg10 = round(sum(ndcg10_list) / n_eval, 4)
        abst_rate = round(abstention_correct / abstention_cases, 4) if abstention_cases > 0 else None
        inelig_rate = round(ineligible_recommended / total_recommended, 4) if total_recommended > 0 else 0.0
        editorial_accept_proxy = (
            round(1.0 - (sum(v["false_positives"] for v in fp_by_template.values()) / total_recommended), 4)
            if total_recommended > 0
            else 0.0
        )

        fp_rates = {
            tpl: {
                **counts,
                "fp_rate": round(counts["false_positives"] / counts["recommended"], 4)
                if counts["recommended"] > 0
                else 0.0,
            }
            for tpl, counts in fp_by_template.items()
        }

        summary_rows.append(
            {
                "strategy": strat,
                "precision_at_1": avg_p1,
                "precision_at_5": avg_p5,
                "ndcg_at_10": avg_ndcg10,
                "abstention_accuracy": abst_rate,
                "ineligible_leak_rate": inelig_rate,
                "editorial_acceptance_proxy": editorial_accept_proxy,
                "latency_ms_total": elapsed_ms,
                "latency_ms_per_section": round(elapsed_ms / max(1, len(by_section)), 2),
                "false_positives_by_template": fp_rates,
            }
        )

    baseline_row = summary_rows[0]
    best_row = summary_rows[-1]
    return {
        "split": split,
        "eligibility_mode": mode,
        "sections_evaluated": len(by_section),
        "labels_evaluated": len(filtered),
        "embedding_model_id": retriever.embedding_provider.model_id,
        "reranker_model_id": retriever.reranker.model_id,
        "strategies": summary_rows,
        "delta_vs_screaming_frog": {
            "precision_at_1_gain": round(best_row["precision_at_1"] - baseline_row["precision_at_1"], 4),
            "precision_at_5_gain": round(best_row["precision_at_5"] - baseline_row["precision_at_5"], 4),
            "ndcg_at_10_gain": round(best_row["ndcg_at_10"] - baseline_row["ndcg_at_10"], 4),
            "ineligible_leak_reduction": round(
                baseline_row["ineligible_leak_rate"] - best_row["ineligible_leak_rate"], 4
            ),
        },
    }
