"""Motor de recuperação híbrida (Lexical BM25+ + Dense Embeddings + RRF + Reranker + Regras).

Mantém cada componente isolável para ablação empírica (lexical vs dense vs hybrid vs hybrid+rerank+rules).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from archdecision.retrieval.eligibility import EligibilityResult, evaluate_eligibility
from archdecision.retrieval.embeddings import EmbeddingProvider
from archdecision.retrieval.lexical import PortugueseBM25Index
from archdecision.retrieval.reranker import NextStepReranker, classify_next_step_relation
from archdecision.schemas import EligibilityMode, PageRecord, RelationType, SectionRecord


@dataclass
class CandidateResult:
    target_url: str
    target_role: str
    lexical_score: float
    dense_score: float
    hybrid_rrf_score: float
    reranker_score: float
    final_score: float
    matched_terms: list[str]
    relation_type: RelationType
    relation_confidence: float
    eligibility: EligibilityResult
    contraindications: list[str] = field(default_factory=list)
    abstain_recommended: bool = False


class HybridNextStepRetriever:
    def __init__(
        self,
        pages: list[PageRecord],
        sections: list[SectionRecord],
        embedding_provider: EmbeddingProvider,
        reranker: NextStepReranker,
        rrf_k: int = 30,
        abstention_floor: float = 0.42,
    ) -> None:
        self.pages = pages
        self.page_by_url = {p.url: p for p in pages}
        self.sections = sections
        self.embedding_provider = embedding_provider
        self.reranker = reranker
        self.rrf_k = rrf_k
        self.abstention_floor = abstention_floor

        # Indexa apenas texto editorial limpo das páginas (nunca menu/footer)
        self.target_urls = [p.url for p in pages]
        self.target_docs = [
            f"{p.title}. {p.h1}. {p.editorial_text}" for p in pages
        ]
        self.section_texts = [
            f"{s.heading_path}. {s.implicit_question}. {s.text_content}" for s in sections
        ]

        # Ajusta backend estatístico (no-op em SentenceTransformers) sobre o corpus editorial
        self.embedding_provider.fit(self.target_docs + self.section_texts)
        self.page_vectors = self.embedding_provider.encode(self.target_docs)
        self.section_vectors = self.embedding_provider.encode(self.section_texts) if sections else np.zeros((0, 1))
        self.section_vec_by_uid = {
            s.section_uid: self.section_vectors[i] for i, s in enumerate(sections)
        }
        self.page_idx_by_url = {u: i for i, u in enumerate(self.target_urls)}

        self.bm25 = PortugueseBM25Index(self.target_urls, self.target_docs)

    def page_similarity_matrix(self) -> np.ndarray:
        return np.clip(self.page_vectors @ self.page_vectors.T, -1.0, 1.0)

    def retrieve_for_section(
        self,
        section: SectionRecord,
        mode: EligibilityMode = "seo",
        strategy: str = "hybrid_rerank_rules",
        top_k_candidates: int = 12,
        top_n_return: int = 5,
    ) -> list[CandidateResult]:
        """Recupera e ranqueia destinos candidatos segundo a estratégia selecionada.

        Estratégias suportadas para ablação:
        - `lexical_bm25`
        - `dense_only`
        - `hybrid_rrf`
        - `hybrid_rerank_rules` (padrão de produção)
        """
        source_page = self.page_by_url[section.url]
        query_text = f"{section.heading_path} {section.implicit_question} {section.text_content}"
        lex_scores = self.bm25.score_query(query_text)

        sec_vec = self.section_vec_by_uid.get(section.section_uid)
        if sec_vec is None:
            sec_vec = self.embedding_provider.encode([query_text])[0]

        dense_sims = np.clip(self.page_vectors @ sec_vec, -1.0, 1.0)
        dense_map = {url: float(dense_sims[i]) for i, url in enumerate(self.target_urls)}

        # Ranking por canal (excluindo self-link)
        other_urls = [u for u in self.target_urls if u != section.url]
        lex_ranked = sorted(other_urls, key=lambda u: lex_scores[u][0], reverse=True)
        dense_ranked = sorted(other_urls, key=lambda u: dense_map[u], reverse=True)

        lex_rank_pos = {u: i + 1 for i, u in enumerate(lex_ranked)}
        dense_rank_pos = {u: i + 1 for i, u in enumerate(dense_ranked)}

        rrf_scores: dict[str, float] = {}
        max_rrf = 2.0 / (self.rrf_k + 1)
        for u in other_urls:
            rrf = (1.0 / (self.rrf_k + lex_rank_pos[u])) + (1.0 / (self.rrf_k + dense_rank_pos[u]))
            rrf_scores[u] = round(rrf / max_rrf, 4)

        if strategy == "lexical_bm25":
            pool = lex_ranked[:top_n_return]
        elif strategy == "dense_only":
            pool = dense_ranked[:top_n_return]
        elif strategy == "hybrid_rrf":
            pool = sorted(other_urls, key=lambda u: rrf_scores[u], reverse=True)[:top_n_return]
        else:
            # Híbrido + Reranker + Regras: reordena os top-K candidatos recuperados por lexical + dense
            union_pool = list(dict.fromkeys(lex_ranked[:top_k_candidates] + dense_ranked[:top_k_candidates]))
            pool = sorted(union_pool, key=lambda u: rrf_scores[u], reverse=True)[:top_k_candidates]

        results: list[CandidateResult] = []
        for target_url in pool:
            target_page = self.page_by_url[target_url]
            lex_val, matched_terms = lex_scores[target_url]
            dense_val = round(dense_map[target_url], 4)
            rrf_val = rrf_scores[target_url]
            elig = evaluate_eligibility(source_page, target_page, mode=mode)

            if strategy in {"lexical_bm25", "dense_only", "hybrid_rrf"}:
                rel_type, rel_conf, _ = classify_next_step_relation(section, target_page)
                if strategy == "lexical_bm25":
                    f_score = lex_val
                elif strategy == "dense_only":
                    f_score = max(0.0, dense_val)
                else:
                    f_score = rrf_val
                results.append(
                    CandidateResult(
                        target_url=target_url,
                        target_role=target_page.page_role,
                        lexical_score=lex_val,
                        dense_score=dense_val,
                        hybrid_rrf_score=rrf_val,
                        reranker_score=f_score,
                        final_score=round(f_score, 4),
                        matched_terms=matched_terms,
                        relation_type=rel_type,
                        relation_confidence=rel_conf,
                        eligibility=elig,
                        contraindications=list(elig.hard_blocks + elig.warnings),
                        abstain_recommended=False,
                    )
                )
            else:
                if not elig.eligible:
                    continue
                rr_score, rel_type, rel_conf, rr_contras = self.reranker.score_pair(
                    source_page=source_page,
                    section=section,
                    target_page=target_page,
                    lexical_score=lex_val,
                    dense_score=dense_val,
                )
                combined = round(0.70 * rr_score + 0.30 * rrf_val, 4)
                abstain = combined < self.abstention_floor
                final_rel: RelationType = "nenhum_link" if abstain else rel_type
                results.append(
                    CandidateResult(
                        target_url=target_url,
                        target_role=target_page.page_role,
                        lexical_score=lex_val,
                        dense_score=dense_val,
                        hybrid_rrf_score=rrf_val,
                        reranker_score=rr_score,
                        final_score=combined,
                        matched_terms=matched_terms,
                        relation_type=final_rel,
                        relation_confidence=rel_conf,
                        eligibility=elig,
                        contraindications=list(elig.warnings + rr_contras),
                        abstain_recommended=abstain,
                    )
                )

        results.sort(key=lambda r: r.final_score, reverse=True)
        return results[:top_n_return]
