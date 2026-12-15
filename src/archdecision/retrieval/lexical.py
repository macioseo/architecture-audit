"""Índice lexical BM25+ com tokenização voltada a português (preserva SKUs, códigos e termos exatos).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

PT_STOPWORDS = {
    "a", "ao", "aos", "as", "com", "como", "da", "das", "de", "do", "dos", "e",
    "em", "entre", "essa", "esse", "esta", "este", "foi", "ha", "isso", "mais",
    "mas", "na", "nas", "no", "nos", "o", "os", "ou", "para", "pela", "pelo",
    "por", "que", "se", "sem", "ser", "seu", "sua", "sao", "tambem", "tem",
    "um", "uma", "umas", "uns", "voce", "quando", "onde", "qual", "quais",
}

TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9\-_]{1,}")


def fold_pt(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def tokenize_pt(text: str, drop_stopwords: bool = True) -> list[str]:
    folded = fold_pt(text)
    raw_tokens = TOKEN_PATTERN.findall(folded)
    tokens: list[str] = []
    for tok in raw_tokens:
        if drop_stopwords and tok in PT_STOPWORDS:
            continue
        tokens.append(tok)
        # Mantém tanto o código/termo composto (ex: "301", "ga4", "cwv-lcp") quanto subtokens
        if "-" in tok or "_" in tok:
            for part in re.split(r"[-_]+", tok):
                if len(part) >= 2 and (not drop_stopwords or part not in PT_STOPWORDS):
                    tokens.append(part)
    return tokens


class PortugueseBM25Index:
    """BM25+ determinístico e rápido para recuperação lexical em pt-BR."""

    def __init__(self, doc_ids: list[str], documents: list[str], k1: float = 1.5, b: float = 0.75, delta: float = 0.5) -> None:
        self.doc_ids = doc_ids
        self.k1 = k1
        self.b = b
        self.delta = delta
        self.tokenized = [tokenize_pt(doc) for doc in documents]
        self.doc_freqs: list[Counter[str]] = [Counter(toks) for toks in self.tokenized]
        self.doc_lens = [len(toks) for toks in self.tokenized]
        self.n_docs = len(doc_ids)
        self.avg_len = (sum(self.doc_lens) / self.n_docs) if self.n_docs > 0 else 1.0

        df_counts: Counter[str] = Counter()
        for freq in self.doc_freqs:
            for term in freq:
                df_counts[term] += 1

        self.idf: dict[str, float] = {
            term: math.log(1.0 + (self.n_docs - df + 0.5) / (df + 0.5))
            for term, df in df_counts.items()
        }

    def score_query(self, query_text: str) -> dict[str, tuple[float, list[str]]]:
        q_tokens = tokenize_pt(query_text)
        if not q_tokens or self.n_docs == 0:
            return {doc_id: (0.0, []) for doc_id in self.doc_ids}

        unique_q = list(dict.fromkeys(q_tokens))
        scores: dict[str, tuple[float, list[str]]] = {}
        max_raw = 0.0
        raw_results: list[tuple[str, float, list[str]]] = []

        for idx, doc_id in enumerate(self.doc_ids):
            freq = self.doc_freqs[idx]
            dl = self.doc_lens[idx] or 1
            s = 0.0
            matched: list[str] = []
            for term in unique_q:
                tf = freq.get(term, 0)
                if tf == 0:
                    continue
                matched.append(term)
                idf = self.idf.get(term, 0.0)
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / self.avg_len))
                s += idf * (((tf * (self.k1 + 1.0)) / denom) + self.delta)
            if s > max_raw:
                max_raw = s
            raw_results.append((doc_id, s, matched))

        norm = max_raw if max_raw > 0 else 1.0
        for doc_id, s, matched in raw_results:
            scores[doc_id] = (round(s / norm, 4), matched[:8])
        return scores
