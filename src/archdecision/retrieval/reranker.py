"""Rerankers para avaliar se o destino responde de fato à próxima dúvida do trecho.

Suporta:
- `feature_next_step`: transparente, instantâneo em CPU, combina pergunta implícita, papel origem->destino,
  aderência lexical+semântica e penalização explícita de vizinhos temáticos rasos (glossários) ou pitch precoce.
- `cross_encoder`: wrapper para Qwen3-Reranker-0.6B ou BGE-Reranker-v2-m3 via sentence-transformers.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from archdecision.retrieval.lexical import fold_pt, tokenize_pt
from archdecision.schemas import PageRecord, RelationType, SectionRecord

# Pistas linguísticas em pt-BR da necessidade imediata do trecho
RELATION_CUES: dict[RelationType, tuple[str, ...]] = {
    "comprova": (
        "risco comercial", "comprovar", "prova", "evidencia", "resultado", "resultados",
        "caso real", "case", "metodologia", "amostra", "reducao de tempo", "recuperacao",
        "roi", "impacto", "benchmark", "antes e depois",
    ),
    "resolve_objecao": (
        "quanto custa", "preco", "custo", "investimento", "prazo", "orcamento",
        "escopo", "vale a pena", "objecao", "garantia", "governanca", "risco",
    ),
    "compara": (
        "comparar", "diferenca", "versus", " vs ", "alternativa", "qual escolher",
        "subpasta", "dominio", "rigido", "hubs", "trade-off", "criterios",
    ),
    "leva_ao_suporte": (
        "erro", "404", "500", "5xx", "falha", "bug", "compatibilidade", "servidor",
        "rastreamento", "troubleshooting", "manutencao", "corrigir", "diagnostico tecnico",
    ),
    "leva_a_oferta": (
        "contratar", "especialista", "consultoria", "equipe dedicada", "implementar com apoio",
        "solicitar diagnostico", "agendar", "servico", "projeto de migracao", "auditoria profissional",
    ),
    "explica": (
        "validar", "checklist", "passo a passo", "como medir", "como configurar",
        "redirect", "301", "core web vitals", "lcp", "inp", "bigquery", "gsc", "ga4",
        "implementacao", "mapeamento",
    ),
}

# Compatibilidade entre relação inferida no trecho e papel da página de destino
RELATION_TO_TARGET_ROLES: dict[RelationType, set[str]] = {
    "explica": {"checklist", "guide"},
    "compara": {"comparison"},
    "comprova": {"case_study"},
    "resolve_objecao": {"pricing", "case_study", "comparison"},
    "leva_a_oferta": {"service", "pricing", "conversion_form"},
    "leva_ao_suporte": {"support", "checklist"},
    "nenhum_link": set(),
}

# Sinais de trecho autossuficiente (introdução genérica, definição fechada, conclusão)
SELF_CONTAINED_CUES = (
    "neste guia voce vai aprender",
    "em resumo",
    "por definicao",
    "em conclusao",
    "antes de comecar vale alinhar",
    "este artigo foi estruturado para",
    "conceito basico",
)


def classify_next_step_relation(
    section: SectionRecord,
    target_page: PageRecord,
) -> tuple[RelationType, float, bool]:
    """Classifica o papel relacional entre o trecho de origem e a página de destino.

    Retorna `(relation_type, confidence, is_self_contained_section)`.
    """
    folded_sec = fold_pt(f"{section.heading_path} {section.text_content}")
    is_self_contained = any(cue in folded_sec for cue in SELF_CONTAINED_CUES)

    cue_hits: dict[RelationType, int] = {}
    for rel, cues in RELATION_CUES.items():
        hits = sum(1 for c in cues if c in folded_sec)
        if hits > 0:
            cue_hits[rel] = hits

    # Determina relação compatível com o papel real do destino (evita prometer "comprova" apontando para serviço sem prova)
    role_to_default_rel: dict[str, RelationType] = {
        "case_study": "comprova",
        "comparison": "compara",
        "pricing": "resolve_objecao",
        "support": "leva_ao_suporte",
        "service": "leva_a_oferta",
        "conversion_form": "leva_a_oferta",
        "checklist": "explica",
        "guide": "explica",
        "glossary": "explica",
    }

    target_rel = role_to_default_rel.get(target_page.page_role, "explica")
    best_section_rel = max(cue_hits.items(), key=lambda kv: kv[1])[0] if cue_hits else "explica"

    if target_page.page_role in RELATION_TO_TARGET_ROLES.get(best_section_rel, set()):
        conf = min(0.95, 0.62 + 0.12 * cue_hits.get(best_section_rel, 1))
        return best_section_rel, round(conf, 4), is_self_contained

    # Quando o destino tem papel diferente da pista principal do trecho, confiança cai
    overlap_hits = cue_hits.get(target_rel, 0)
    if overlap_hits > 0:
        conf = min(0.82, 0.50 + 0.10 * overlap_hits)
        return target_rel, round(conf, 4), is_self_contained

    return target_rel, 0.28, is_self_contained


class NextStepReranker(ABC):
    model_id: str

    @abstractmethod
    def score_pair(
        self,
        source_page: PageRecord,
        section: SectionRecord,
        target_page: PageRecord,
        lexical_score: float,
        dense_score: float,
    ) -> tuple[float, RelationType, float, list[str]]:
        """Retorna (reranker_score_0_1, relation_type, relation_confidence, extra_contraindications)."""


class FeatureNextStepReranker(NextStepReranker):
    """Reranker auditável orientado ao próximo passo editorial (zero caixa-preta)."""

    def __init__(self, model_id: str = "archdecision-next-step-reranker-v1") -> None:
        self.model_id = model_id

    def score_pair(
        self,
        source_page: PageRecord,
        section: SectionRecord,
        target_page: PageRecord,
        lexical_score: float,
        dense_score: float,
    ) -> tuple[float, RelationType, float, list[str]]:
        contraindications: list[str] = []
        rel_type, rel_conf, is_self_contained = classify_next_step_relation(section, target_page)

        # Sobreposição de entidades/termos entre pergunta implícita + seção e title/h1 do destino
        q_tokens = set(tokenize_pt(f"{section.implicit_question} {section.heading_path} {section.text_content}"))
        t_head_tokens = set(tokenize_pt(f"{target_page.title} {target_page.h1}"))
        head_overlap = (len(q_tokens & t_head_tokens) / max(1, len(t_head_tokens))) if t_head_tokens else 0.0

        # Mesmo cluster ganha bônus moderado; ponte entre clusters só se houver evidência lexical forte
        same_cluster = source_page.cluster_id == target_page.cluster_id and source_page.cluster_id != "unclustered"
        cluster_bonus = 0.14 if same_cluster else (0.04 if lexical_score >= 0.45 and head_overlap >= 0.25 else -0.10)

        # Penalização explícita de vizinhos temáticos rasos (ex.: glossário básico a partir de guia técnico avançado)
        shallow_penalty = 0.0
        if target_page.page_role == "glossary" and source_page.page_role in {"guide", "checklist", "case_study", "service"}:
            shallow_penalty = -0.34
            contraindications.append(
                "Destino é glossário introdutório: vizinho temático raso que raramente representa próximo passo útil."
            )

        # Penalização de pitch comercial precoce: empurrar serviço/formulário sem sinal comercial no trecho
        pitch_penalty = 0.0
        if target_page.page_role in {"service", "conversion_form"} and rel_conf < 0.55:
            pitch_penalty = -0.26
            contraindications.append(
                "Trecho não demonstra prontidão comercial; sugerir oferta direta tende a ser pitch precoce."
            )

        # Penalização de trecho autossuficiente (força abstenção / 'nenhum_link')
        self_contained_penalty = -0.36 if is_self_contained else 0.0
        if is_self_contained:
            contraindications.append("Trecho aparenta ser introdução/definição autossuficiente (avaliar nenhum link).")

        # Evidência de prova quando a relação é 'comprova'
        proof_bonus = 0.08 if (rel_type == "comprova" and target_page.proof_inventory_count > 0) else 0.0
        if rel_type == "comprova" and target_page.proof_inventory_count == 0:
            contraindications.append("Destino sugerido como prova, mas sem itens registrados no inventário de provas (E-E-A-T).")

        # Bônus quando o papel do destino responde exatamente à pista do trecho
        role_alignment = 0.28 * rel_conf

        raw_score = (
            0.28 * lexical_score
            + 0.22 * max(0.0, dense_score)
            + 0.22 * min(1.0, head_overlap * 1.6)
            + role_alignment
            + cluster_bonus
            + proof_bonus
            + shallow_penalty
            + pitch_penalty
            + self_contained_penalty
        )
        final_score = max(0.0, min(1.0, round(raw_score, 4)))
        return final_score, rel_type, rel_conf, contraindications


class CrossEncoderNextStepReranker(NextStepReranker):
    """Reranker neural via sentence-transformers CrossEncoder (ex.: Qwen3-Reranker / BGE-Reranker).

    Segurança (docs/SECURITY_REVIEW.md): trust_remote_code=False e use_safetensors=True.
    """

    def __init__(self, model_id: str = "BAAI/bge-reranker-v2-m3", revision: str | None = None) -> None:
        self.model_id = model_id
        self.revision = revision
        self._ce = None
        self._feature_guard = FeatureNextStepReranker()

    def _ensure_loaded(self) -> None:
        if self._ce is None:
            from sentence_transformers import CrossEncoder

            self._ce = CrossEncoder(
                self.model_id,
                revision=self.revision,
                trust_remote_code=False,
                automodel_args={"use_safetensors": True},
            )

    def score_pair(
        self,
        source_page: PageRecord,
        section: SectionRecord,
        target_page: PageRecord,
        lexical_score: float,
        dense_score: float,
    ) -> tuple[float, RelationType, float, list[str]]:
        self._ensure_loaded()
        assert self._ce is not None
        query = f"Pergunta do trecho: {section.implicit_question} | Contexto: {section.heading_path} | Trecho: {section.text_content[:400]}"
        doc = f"Papel: {target_page.page_role} | Título: {target_page.title} | Resumo: {target_page.editorial_text[:500]}"
        ce_raw = float(self._ce.predict([(query, doc)])[0])
        # Normaliza logit para [0, 1] via sigmoide se necessário
        import math

        ce_prob = 1.0 / (1.0 + math.exp(-ce_raw)) if (ce_raw < 0.0 or ce_raw > 1.0) else ce_raw
        feat_score, rel_type, rel_conf, contras = self._feature_guard.score_pair(
            source_page, section, target_page, lexical_score, dense_score
        )
        blended = max(0.0, min(1.0, round(0.65 * ce_prob + 0.35 * feat_score, 4)))
        return blended, rel_type, rel_conf, contras


def create_reranker(backend: str = "feature_next_step", model_id: str | None = None) -> NextStepReranker:
    b = backend.lower().strip()
    if b == "feature_next_step":
        return FeatureNextStepReranker(model_id=model_id or "archdecision-next-step-reranker-v1")
    if b == "cross_encoder":
        return CrossEncoderNextStepReranker(model_id=model_id or "BAAI/bge-reranker-v2-m3")
    raise ValueError(f"Backend de reranker desconhecido: {backend}")
