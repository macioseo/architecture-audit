"""Camada plugável de embeddings com versionamento e cache por content_hash.

Suporta:
- `tfidf_svd`: baseline denso determinístico local em CPU (zero downloads).
- `sentence_transformers`: interface unificada para BGE-M3 (denso), Qwen3-Embedding-0.6B ou MiniLM multilíngue.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Sequence

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from archdecision.retrieval.lexical import fold_pt


def slugify_model_id(model_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", model_id).strip("_").lower()


class EmbeddingProvider(ABC):
    model_id: str

    @property
    def model_slug(self) -> str:
        return slugify_model_id(self.model_id)

    @abstractmethod
    def fit(self, corpus: Sequence[str]) -> None:
        """Permite ajuste de projeção em backends estatísticos (no-op em transformers)."""

    @abstractmethod
    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """Retorna matriz L2-normalizada shape (N, D) em float32."""


class TfidfSvdEmbeddingProvider(EmbeddingProvider):
    """Projeção densa semântica local (LSA/TF-IDF+SVD) para piloto instantâneo em CPU."""

    def __init__(self, n_components: int = 96, model_id: str = "local-tfidf-svd-96-ptbr-v1") -> None:
        self.model_id = model_id
        self.n_components = n_components
        self._vectorizer = TfidfVectorizer(
            preprocessor=fold_pt,
            ngram_range=(1, 2),
            min_df=1,
            max_features=8000,
            sublinear_tf=True,
        )
        self._svd: TruncatedSVD | None = None
        self._fitted = False

    def fit(self, corpus: Sequence[str]) -> None:
        docs = [c if c.strip() else "vazio" for c in corpus]
        X = self._vectorizer.fit_transform(docs)
        max_dim = max(2, min(self.n_components, X.shape[0] - 1, X.shape[1] - 1))
        self._svd = TruncatedSVD(n_components=max_dim, random_state=42)
        self._svd.fit(X)
        self._fitted = True

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        docs = [t if t.strip() else "vazio" for t in texts]
        if not self._fitted:
            self.fit(docs)
        X = self._vectorizer.transform(docs)
        assert self._svd is not None
        dense = self._svd.transform(X).astype(np.float32)
        norms = np.linalg.norm(dense, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return dense / norms


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    """Wrapper sobre huggingface/sentence-transformers para BGE-M3, Qwen3-Embedding-0.6B etc.

    Segurança (docs/SECURITY_REVIEW.md): força trust_remote_code=False e exige safetensors
    para evitar desserialização pickle (.bin) de origem não verificada.
    """

    def __init__(
        self,
        model_id: str = "BAAI/bge-m3",
        device: str | None = None,
        revision: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.device = device
        self.revision = revision
        self._model = None

    def _ensure_loaded(self) -> None:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(
                self.model_id,
                device=self.device,
                revision=self.revision,
                trust_remote_code=False,
                model_kwargs={"use_safetensors": True},
            )

    def fit(self, corpus: Sequence[str]) -> None:
        return None

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        self._ensure_loaded()
        assert self._model is not None
        vecs = self._model.encode(
            list(texts),
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return np.asarray(vecs, dtype=np.float32)


def create_embedding_provider(backend: str = "tfidf_svd", model_id: str | None = None) -> EmbeddingProvider:
    b = backend.lower().strip()
    if b == "tfidf_svd":
        return TfidfSvdEmbeddingProvider(model_id=model_id or "local-tfidf-svd-96-ptbr-v1")
    if b in {"bge_m3", "bge_m3_dense"}:
        return SentenceTransformerEmbeddingProvider(model_id=model_id or "BAAI/bge-m3")
    if b in {"qwen3", "qwen3_06b"}:
        return SentenceTransformerEmbeddingProvider(model_id=model_id or "Qwen/Qwen3-Embedding-0.6B")
    if b in {"minilm", "minilm_multilingual"}:
        return SentenceTransformerEmbeddingProvider(
            model_id=model_id or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        )
    if b == "sentence_transformers":
        if not model_id:
            raise ValueError("Informe model_id ao usar backend='sentence_transformers'.")
        return SentenceTransformerEmbeddingProvider(model_id=model_id)
    raise ValueError(f"Backend de embedding desconhecido: {backend}")
