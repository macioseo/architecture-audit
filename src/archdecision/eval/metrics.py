"""Métricas de avaliação offline de recuperação e qualidade editorial (Precision@K, nDCG@K, abstenção).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import math
from typing import Sequence


def precision_at_k(relevances: Sequence[int], k: int = 5, relevant_threshold: int = 2) -> float:
    """Fração dos top-k resultados com grau de relevância editorial >= relevant_threshold."""
    if k <= 0:
        return 0.0
    top = list(relevances[:k])
    if not top:
        return 0.0
    hits = sum(1 for r in top if r >= relevant_threshold)
    return round(hits / len(top), 4)


def dcg_at_k(relevances: Sequence[int], k: int = 10) -> float:
    total = 0.0
    for idx, rel in enumerate(relevances[:k], start=1):
        gain = (2**rel) - 1
        total += gain / math.log2(idx + 1)
    return total


def ndcg_at_k(relevances: Sequence[int], ideal_relevances: Sequence[int], k: int = 10) -> float:
    ideal_sorted = sorted(ideal_relevances, reverse=True)
    idcg = dcg_at_k(ideal_sorted, k=k)
    if idcg <= 0.0:
        return 0.0
    return round(dcg_at_k(relevances, k=k) / idcg, 4)
