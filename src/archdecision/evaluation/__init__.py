"""Camada de avaliação offline, verificação pós-publicação e guardião de experimentos (ARCHITECTURE.md: evaluation)."""

from archdecision.eval.ablation import run_ablation_benchmark
from archdecision.eval.metrics import ndcg_at_k, precision_at_k
from archdecision.eval.model_benchmark import compare_embedding_models
from archdecision.verify.experiment_guard import audit_experiment_split, propose_non_leaking_split
from archdecision.verify.html_checker import verify_intervention_in_html

__all__ = [
    "audit_experiment_split",
    "compare_embedding_models",
    "ndcg_at_k",
    "precision_at_k",
    "propose_non_leaking_split",
    "run_ablation_benchmark",
    "verify_intervention_in_html",
]
