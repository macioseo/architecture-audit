"""Benchmark comparativo de modelos de embedding e reranking na amostra rotulada pt-BR.

Regra (Etapa 4): só promover modelo mais pesado quando o ganho em Precision@5 / nDCG@10
sobre o baseline mais simples justificar custo, latência e complexidade operacional.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import time
from typing import Any

from archdecision.eval.ablation import run_ablation_benchmark
from archdecision.retrieval.embeddings import create_embedding_provider
from archdecision.retrieval.hybrid import HybridNextStepRetriever
from archdecision.retrieval.reranker import create_reranker
from archdecision.schemas import EligibilityMode, PageRecord, SectionRecord


def compare_embedding_models(
    pages: list[PageRecord],
    sections: list[SectionRecord],
    labels: list[dict[str, Any]],
    sf_baseline: dict[tuple[str, str], float],
    backends: list[str],
    reranker_backend: str = "feature_next_step",
    split: str = "test",
    mode: EligibilityMode = "seo",
) -> dict[str, Any]:
    """Executa a mesma ablação em múltiplos backends de embedding e compara ganho vs latência."""
    results: list[dict[str, Any]] = []
    for backend in backends:
        t_init = time.perf_counter()
        emb = create_embedding_provider(backend)
        rr = create_reranker(reranker_backend)
        retriever = HybridNextStepRetriever(pages, sections, emb, rr)
        init_ms = round((time.perf_counter() - t_init) * 1000.0, 2)

        bench = run_ablation_benchmark(
            retriever=retriever,
            sections=sections,
            labels=labels,
            sf_baseline=sf_baseline,
            split=split,
            mode=mode,
        )
        full_row = next(s for s in bench["strategies"] if s["strategy"] == "hybrid_rerank_rules")
        dense_row = next(s for s in bench["strategies"] if s["strategy"] == "dense_only")
        results.append(
            {
                "backend": backend,
                "model_id": emb.model_id,
                "init_and_encode_ms": init_ms,
                "dense_only_ndcg10": dense_row["ndcg_at_10"],
                "full_pipeline_precision1": full_row["precision_at_1"],
                "full_pipeline_precision5": full_row["precision_at_5"],
                "full_pipeline_ndcg10": full_row["ndcg_at_10"],
                "abstention_accuracy": full_row["abstention_accuracy"],
                "ineligible_leak_rate": full_row["ineligible_leak_rate"],
                "query_latency_ms_per_section": full_row["latency_ms_per_section"],
            }
        )

    best = max(results, key=lambda r: (r["full_pipeline_ndcg10"], r["full_pipeline_precision5"], -r["init_and_encode_ms"]))
    baseline = results[0]
    ndcg_gain = round(best["full_pipeline_ndcg10"] - baseline["full_pipeline_ndcg10"], 4)
    promote = best["backend"] != baseline["backend"] and ndcg_gain >= 0.02

    return {
        "split": split,
        "mode": mode,
        "reranker_backend": reranker_backend,
        "models_compared": results,
        "winner_backend": best["backend"],
        "ndcg10_gain_over_first": ndcg_gain,
        "recommendation": (
            f"Promover '{best['backend']}' (+{ndcg_gain:.4f} nDCG@10 sobre '{baseline['backend']}')."
            if promote
            else f"Manter '{baseline['backend']}' no piloto (ganho de alternativa insuficiente para justificar custo/latência)."
        ),
    }
