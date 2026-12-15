"""Motor de Decisões sobre Arquitetura Web — gera intervenções verificáveis nas 4 camadas.

Primeiros 2 casos operacionais do Piloto (Etapa 6):
1. `add_contextual_link`: novos links contextuais orientados ao próximo passo no parágrafo exato.
2. `fix_wrong_target_link`: correção de links editoriais que apontam para destinos quebrados,
   redirecionados, com canonical conflitante ou incompatíveis com a dúvida do trecho.

Regra inviolável: qualidade editorial e prioridade de negócio são calculadas e exibidas separadamente;
um destino comercial valioso NUNCA promove um link editorialmente fraco.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
from urllib.parse import urlparse

from archdecision.retrieval.eligibility import evaluate_eligibility
from archdecision.retrieval.hybrid import CandidateResult, HybridNextStepRetriever
from archdecision.schemas import (
    BehavioralEvidence,
    BehavioralRecord,
    BusinessEditorialEvidence,
    EditorialGrade,
    EligibilityMode,
    InterventionRecord,
    LinkEdgeRecord,
    MeasurementPlan,
    PageRecord,
    PriorityTier,
    RelationType,
    SectionRecord,
    SemanticEvidence,
    StructuralEvidence,
)

EDITORIAL_ZONES = {"content", "main", "article", "editorial"}

RELATION_LABEL_PT: dict[RelationType, str] = {
    "explica": "detalha operacionalmente o passo citado no trecho",
    "compara": "ajuda o leitor a comparar alternativas e critérios de decisão",
    "comprova": "oferece evidência documentada (caso, amostra ou metodologia)",
    "resolve_objecao": "responde diretamente à objeção de preço, escopo ou risco",
    "leva_a_oferta": "conduz um leitor com sinal comercial explícito para a oferta compatível",
    "leva_ao_suporte": "resolve o erro ou procedimento de troubleshooting descrito",
    "nenhum_link": "nenhum link recomendado",
}


def _make_intervention_id(
    intervention_type: str,
    eligibility_mode: str,
    section_uid: str,
    target_url: str,
) -> str:
    raw = f"{intervention_type}|{eligibility_mode}|{section_uid}|{target_url}"
    return "int_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _suggest_anchor(target_page: PageRecord, relation: RelationType) -> str:
    """Gera uma âncora descritiva natural ligada ao conteúdo real do destino (sem keyword stuffing)."""
    base = (target_page.h1 or target_page.title or target_page.url).strip()
    if ":" in base:
        left, right = base.split(":", 1)
        if len(right.strip()) >= 18:
            base = right.strip()
        else:
            base = left.strip()
    words = base.split()
    short = " ".join(words[:7]).rstrip(".,;:")
    if relation == "comprova" and "caso" not in short.lower() and "estudo" not in short.lower():
        return f"estudo de caso sobre {short.lower()}"
    if relation == "explica" and target_page.page_role == "checklist" and "checklist" not in short.lower():
        return f"checklist de {short.lower()}"
    return short[0].lower() + short[1:] if len(short) > 2 else short


def _editorial_grade(score: float) -> EditorialGrade:
    if score >= 0.72:
        return "A"
    if score >= 0.58:
        return "B"
    if score >= 0.48:
        return "C"
    return "REJECT"


def _compute_business_priority(
    editorial_score: float,
    min_editorial_floor: float,
    source_beh: BehavioralRecord | None,
    target_page: PageRecord,
    target_beh: BehavioralRecord | None,
    intervention_type: str,
    is_money_page: bool = False,
) -> tuple[float, PriorityTier]:
    """Calcula prioridade de negócio separada da qualidade editorial (com Hard Gate)."""
    if editorial_score < min_editorial_floor:
        return 0.0, "HOLD"

    clicks = source_beh.gsc_clicks if source_beh else 0
    sessions = source_beh.ga4_sessions if source_beh else 0
    traffic_factor = min(1.0, (clicks + sessions) / 4500.0)
    lead_val_factor = min(1.0, target_page.lead_value_brl / 7500.0)
    conv_factor = min(1.0, (target_beh.ga4_key_events if target_beh else 0) / 60.0)
    fix_urgency = 0.20 if intervention_type == "fix_wrong_target_link" else 0.0
    money_page_boost = 0.18 if is_money_page else 0.0

    prio = min(
        1.0,
        round(
            0.35 * traffic_factor
            + 0.27 * lead_val_factor
            + 0.18 * conv_factor
            + fix_urgency
            + money_page_boost
            + 0.10,
            4,
        ),
    )
    if prio >= 0.65:
        tier: PriorityTier = "P1"
    elif prio >= 0.42:
        tier = "P2"
    else:
        tier = "P3"
    return prio, tier


def _build_measurement_plan(relation: RelationType, intervention_type: str, mode: EligibilityMode) -> MeasurementPlan:
    if intervention_type == "fix_wrong_target_link":
        return MeasurementPlan(
            early_signal="Queda a zero de cliques para destino quebrado/errado e taxa de clique no novo link corrigido.",
            organic_metric="Rastreabilidade limpa (HTTP 200) e impressões/cliques orgânicos na URL de destino final.",
            business_kpi="Avanço para próxima etapa útil (checklist, suporte ou lead qualificado) sem abandono imediato.",
            attribution_note="Verificar no HTML renderizado; tratar antes/depois sem controle adequado como evidência observacional.",
        )
    if relation in {"leva_a_oferta", "resolve_objecao"} or mode == "ux":
        return MeasurementPlan(
            early_signal="CTR interno no parágrafo instrumentado (origem -> destino -> posição no DOM).",
            organic_metric="Sessões orgânicas na página de entrada mantendo engajamento (grão URL + período).",
            business_kpi="Leads qualificados, solicitações de diagnóstico e taxa de conversão assistida no destino.",
            attribution_note="Usar grupos comparáveis sem vazamento de links entre tratamento e controle sempre que houver volume.",
        )
    if relation == "leva_ao_suporte":
        return MeasurementPlan(
            early_signal="Cliques internos no link de troubleshooting e conclusão de leitura no destino.",
            organic_metric="Redução de retorno rápido à SERP e estabilidade orgânica do guia de origem.",
            business_kpi="Redução de tickets repetitivos de suporte e aceleração na ativação/manutenção.",
            attribution_note="Cruzar contagem de tickets no mesmo período da publicação.",
        )
    return MeasurementPlan(
        early_signal="Cliques no novo link contextual e taxa de chegada efetiva ao destino.",
        organic_metric="Desempenho orgânico (cliques e posição média) no par origem/destino no grão URL + período.",
        business_kpi="Progressão na jornada (provas visualizadas, engajamento qualificado e leads atribuídos).",
        attribution_note="Confirmar publicação no HTML renderizado antes de iniciar a janela de medição.",
    )


class DecisionEngine:
    def __init__(
        self,
        snapshot_id: str,
        site_domain: str,
        pages: list[PageRecord],
        sections: list[SectionRecord],
        edges: list[LinkEdgeRecord],
        behavior: list[BehavioralRecord],
        retriever: HybridNextStepRetriever,
        sf_baseline: dict[tuple[str, str], float] | None = None,
        money_page_urls: list[str] | None = None,
        min_editorial_quality: float = 0.48,
        max_per_section: int = 1,
        max_per_page: int = 5,
    ) -> None:
        self.snapshot_id = snapshot_id
        self.site_domain = site_domain
        self.pages = pages
        self.page_by_url = {p.url: p for p in pages}
        self.sections = sections
        self.edges = edges
        self.behavior_by_url = {b.landing_url: b for b in behavior}
        self.retriever = retriever
        self.sf_baseline = sf_baseline or {}
        self.money_pages_set = {u.strip().rstrip("/").lower() for u in (money_page_urls or []) if u.strip()}
        self.min_editorial_quality = min_editorial_quality
        self.max_per_section = max_per_section
        self.max_per_page = max_per_page

        # Índices estruturais rápidos mantendo distinção entre zona editorial e nav/footer
        self.editorial_edges_set: set[tuple[str, str]] = set()
        self.structural_edges_set: set[tuple[str, str]] = set()
        for e in edges:
            if e.dom_zone.lower() in EDITORIAL_ZONES:
                self.editorial_edges_set.add((e.source_url, e.target_url))
            else:
                self.structural_edges_set.add((e.source_url, e.target_url))

    def _eeat_notes(self, target_page: PageRecord, relation: RelationType) -> list[str]:
        notes: list[str] = []
        if target_page.proof_inventory_count == 0:
            notes.append("Sem provas registradas no inventário (casos, amostra, método ou fontes primárias).")
        else:
            notes.append(f"{target_page.proof_inventory_count} item(ns) no inventário de provas verificado.")
        if not target_page.author_name:
            notes.append("Autoria especializada não informada nos metadados do destino.")
        else:
            notes.append(f"Autoria: {target_page.author_name} ({target_page.author_credential or 'sem credencial'}).")
        if relation == "comprova" and target_page.proof_inventory_count < 2:
            notes.append("Lacuna acionável: fortalecer metodologia, amostra e limitações antes de usar como prova principal.")
        return notes

    def _build_intervention(
        self,
        intervention_type: str,
        mode: EligibilityMode,
        source_page: PageRecord,
        section: SectionRecord,
        cand: CandidateResult,
        current_target_url: str | None = None,
        current_link_issue: str = "",
    ) -> InterventionRecord:
        target_page = self.page_by_url[cand.target_url]
        src_beh = self.behavior_by_url.get(source_page.url)
        tgt_beh = self.behavior_by_url.get(target_page.url)

        editorial_score = cand.final_score
        editorial_grade = _editorial_grade(editorial_score)
        is_money_target = target_page.url.strip().rstrip("/").lower() in self.money_pages_set
        prio_score, prio_tier = _compute_business_priority(
            editorial_score=editorial_score,
            min_editorial_floor=self.min_editorial_quality,
            source_beh=src_beh,
            target_page=target_page,
            target_beh=tgt_beh,
            intervention_type=intervention_type,
            is_money_page=is_money_target,
        )

        edge_editorial = (source_page.url, target_page.url) in self.editorial_edges_set
        edge_nav = (source_page.url, target_page.url) in self.structural_edges_set

        icr = 0.0
        if src_beh and src_beh.ga4_sessions > 0:
            icr = round(src_beh.internal_link_clicks / src_beh.ga4_sessions, 4)

        if intervention_type == "fix_wrong_target_link":
            diag_bucket = "wrong_target"
        elif not edge_editorial:
            diag_bucket = "no_path_yet"
        elif icr < 0.04:
            diag_bucket = "path_unclicked"
        else:
            diag_bucket = "clicked_low_progress"

        anchor = _suggest_anchor(target_page, cand.relation_type)
        rel_desc = RELATION_LABEL_PT[cand.relation_type]
        if intervention_type == "fix_wrong_target_link":
            rationale = (
                f"Neste parágrafo ({section.heading_path}), o link atual para '{current_target_url}' apresenta problema "
                f"({current_link_issue}). Substitua pelo link para '{target_page.url}' porque o destino {rel_desc}."
            )
        else:
            path_msg = (
                "hoje existe apenas em menu/footer, sem contexto editorial"
                if edge_nav
                else "hoje esse caminho editorial não existe"
            )
            rationale = (
                f"Neste parágrafo ({section.heading_path}), adicione um link contextual para '{target_page.url}' "
                f"porque ele {rel_desc}; {path_msg}."
            )

        period_label = f"{src_beh.period_start} a {src_beh.period_end}" if src_beh else "sem dados comportamentais"
        model_version = f"emb:{self.retriever.embedding_provider.model_id}|rr:{self.retriever.reranker.model_id}"

        # 7 campos canônicos da Decisão de Arquitetura Padronizada (ADR-0004)
        page_region = f"{section.dom_zone} > {section.heading_path}"
        if intervention_type == "fix_wrong_target_link":
            observed_problem = (
                f"O trecho em '{section.heading_path}' aponta para '{current_target_url}' ({current_link_issue})."
            )
            proposed_decision = "interligar"
            discarded_alternative = (
                "Apenas adicionar um segundo link mantendo o destino problemático atual — descartado porque preserva "
                "ruído de rastreamento/navegação e divide o clique do leitor."
            )
        else:
            observed_problem = (
                f"O trecho em '{section.heading_path}' levanta uma necessidade respondida por '{target_page.url}', "
                + (
                    "mas o caminho só aparece em menu/footer sem contexto editorial."
                    if edge_nav
                    else "mas não existe link contextual conectando a origem a esse próximo passo."
                )
            )
            proposed_decision = "interligar"
            if cand.relation_type in {"explica", "compara", "comprova", "leva_ao_suporte"}:
                discarded_alternative = (
                    "Apontar diretamente para página comercial/orçamento ou manter sem link — descartado porque "
                    "o trecho pede aprofundamento/prova/suporte antes de oferta comercial."
                )
            else:
                discarded_alternative = (
                    "Inserir apenas banner genérico no rodapé — descartado porque o sinal comercial já aparece no "
                    "parágrafo e um link contextual preserva a continuidade de leitura."
                )

        return InterventionRecord(
            intervention_id=_make_intervention_id(intervention_type, mode, section.section_uid, target_page.url),
            snapshot_id=self.snapshot_id,
            site_domain=self.site_domain,
            document_id=source_page.document_id,
            intervention_type=intervention_type,  # type: ignore[arg-type]
            eligibility_mode=mode,
            analyzed_unit="passage",
            observed_problem=observed_problem,
            proposed_decision=proposed_decision,
            discarded_alternative=discarded_alternative,
            page_region=page_region,
            change_scope="pontual",
            source_url=source_page.url,
            source_template=source_page.template,
            source_role=source_page.page_role,
            section_uid=section.section_uid,
            heading_path=section.heading_path,
            excerpt=section.text_content,
            current_target_url=current_target_url,
            target_url=target_page.url,
            target_role=target_page.page_role,
            relation_type=cand.relation_type,
            suggested_anchor=anchor,
            rationale=rationale,
            contraindications=cand.contraindications,
            semantic_evidence=SemanticEvidence(
                lexical_bm25_score=cand.lexical_score,
                dense_cosine_score=cand.dense_score,
                hybrid_rrf_score=cand.hybrid_rrf_score,
                reranker_score=cand.reranker_score,
                baseline_sf_similarity=self.sf_baseline.get((source_page.url, target_page.url)),
                matched_terms=cand.matched_terms,
                implicit_question=section.implicit_question,
                relation_type=cand.relation_type,
                relation_confidence=cand.relation_confidence,
            ),
            structural_evidence=StructuralEvidence(
                edge_exists_in_editorial=edge_editorial,
                edge_exists_in_nav_or_footer=edge_nav,
                source_click_depth=source_page.click_depth,
                target_click_depth=target_page.click_depth,
                target_inlinks_count=target_page.inlinks_count,
                target_http_status=target_page.http_status,
                target_canonical_ok=cand.eligibility.canonical_ok,
                target_indexable=target_page.indexable,
                current_link_issue=current_link_issue,
            ),
            behavioral_evidence=BehavioralEvidence(
                grain="landing_url_period",
                period_label=period_label,
                source_gsc_clicks=src_beh.gsc_clicks if src_beh else 0,
                source_ga4_sessions=src_beh.ga4_sessions if src_beh else 0,
                source_internal_click_rate=icr,
                target_ga4_key_events=tgt_beh.ga4_key_events if tgt_beh else 0,
                diagnosis_bucket=diag_bucket,
            ),
            business_editorial=BusinessEditorialEvidence(
                offer_name=target_page.offer_name,
                segment=target_page.segment,
                estimated_lead_value_brl=target_page.lead_value_brl,
                target_proof_count=target_page.proof_inventory_count,
                target_author=target_page.author_name,
                effort="baixo",
                risk="baixo" if intervention_type == "add_contextual_link" else "medio",
                owner="SEO + Editorial",
                eeat_notes=self._eeat_notes(target_page, cand.relation_type),
            ),
            editorial_quality_score=editorial_score,
            editorial_quality_grade=editorial_grade,
            business_priority_score=prio_score,
            business_priority_tier=prio_tier,
            measurement_plan=_build_measurement_plan(cand.relation_type, intervention_type, mode),
            model_version=model_version,
        )

    def generate_queue(self, modes: tuple[EligibilityMode, ...] = ("seo", "ux")) -> list[InterventionRecord]:
        """Gera a fila revisável priorizada para os 2 casos do piloto (novos links + correções de destino errado)."""
        interventions: list[InterventionRecord] = []
        seen_ids: set[str] = set()

        for mode in modes:
            per_page_count: dict[str, int] = {}

            for section in self.sections:
                source_page = self.page_by_url.get(section.url)
                if not source_page or source_page.http_status != 200:
                    continue
                # No modo UX, gera recomendações extras apenas onde UX destrava caminhos (ex.: formulário noindex em página comercial)
                if mode == "ux" and source_page.page_role not in {"service", "pricing"}:
                    continue

                candidates = self.retriever.retrieve_for_section(
                    section=section,
                    mode=mode,
                    strategy="hybrid_rerank_rules",
                    top_k_candidates=12,
                    top_n_return=5,
                )
                valid_cands = [
                    c for c in candidates if not c.abstain_recommended and c.final_score >= self.min_editorial_quality
                ]
                if not valid_cands:
                    continue

                # Caso 2: Detecta links editoriais já presentes nesta seção que apontam para destino errado
                broken_or_wrong_fixed = False
                for ex_link in section.existing_links:
                    cur_tgt = ex_link.get("target_url", "")
                    cur_page = self.page_by_url.get(cur_tgt)
                    issue_reason = ""
                    if cur_page is None:
                        continue
                    cur_elig = evaluate_eligibility(source_page, cur_page, mode=mode)
                    if not cur_elig.eligible:
                        issue_reason = "; ".join(cur_elig.hard_blocks)
                    elif cur_page.page_role == "conversion_form" and valid_cands[0].relation_type == "leva_ao_suporte":
                        issue_reason = (
                            "Link aponta para formulário comercial em um trecho de troubleshooting técnico."
                        )

                    if issue_reason:
                        best_replacement = next(
                            (c for c in valid_cands if c.target_url != cur_tgt),
                            None,
                        )
                        if best_replacement:
                            rec = self._build_intervention(
                                intervention_type="fix_wrong_target_link",
                                mode=mode,
                                source_page=source_page,
                                section=section,
                                cand=best_replacement,
                                current_target_url=cur_tgt,
                                current_link_issue=issue_reason,
                            )
                            if rec.intervention_id not in seen_ids:
                                seen_ids.add(rec.intervention_id)
                                interventions.append(rec)
                                per_page_count[source_page.url] = per_page_count.get(source_page.url, 0) + 1
                                broken_or_wrong_fixed = True

                if broken_or_wrong_fixed:
                    continue

                # Caso 1: Novos links contextuais em seções sem esse caminho editorial
                added_for_sec = 0
                for cand in valid_cands:
                    if added_for_sec >= self.max_per_section:
                        break
                    if per_page_count.get(source_page.url, 0) >= self.max_per_page:
                        break
                    if (source_page.url, cand.target_url) in self.editorial_edges_set:
                        continue
                    # No modo UX, só adiciona se for destino exclusivo de UX (evita duplicar o que já existe em SEO)
                    target_page = self.page_by_url[cand.target_url]
                    if mode == "ux" and target_page.indexable:
                        continue

                    rec = self._build_intervention(
                        intervention_type="add_contextual_link",
                        mode=mode,
                        source_page=source_page,
                        section=section,
                        cand=cand,
                    )
                    if rec.intervention_id not in seen_ids:
                        seen_ids.add(rec.intervention_id)
                        interventions.append(rec)
                        per_page_count[source_page.url] = per_page_count.get(source_page.url, 0) + 1
                        added_for_sec += 1

        # Detecção de padrão recorrente por template: quando >= 3 URLs distintas do mesmo template
        # apresentam o mesmo tipo de intervenção + relação, marca escopo 'template' (ADR-0004).
        pattern_urls: dict[tuple[str, str, str], set[str]] = {}
        for rec in interventions:
            pkey = (rec.source_template, rec.intervention_type, rec.relation_type)
            pattern_urls.setdefault(pkey, set()).add(rec.source_url)
        for rec in interventions:
            pkey = (rec.source_template, rec.intervention_type, rec.relation_type)
            if len(pattern_urls[pkey]) >= 3:
                rec.change_scope = "template"

        # Ordena por prioridade comercial (respeitando hard gate) e qualidade editorial
        tier_order = {"P1": 1, "P2": 2, "P3": 3, "HOLD": 4}
        interventions.sort(
            key=lambda x: (tier_order[x.business_priority_tier], -x.editorial_quality_score)
        )
        return interventions

    def audit_three_maps(self) -> dict[str, object]:
        """Audita os 3 mapas antes de escolher hubs/clusters: publicado × conectado × demandado."""
        clusters: dict[str, dict[str, object]] = {}
        for p in self.pages:
            if p.http_status != 200:
                continue
            cid = p.cluster_id
            entry = clusters.setdefault(
                cid,
                {
                    "cluster_id": cid,
                    "published_urls": [],
                    "hub_candidates": [],
                    "total_gsc_clicks": 0,
                    "total_ga4_key_events": 0,
                    "editorial_internal_edges": 0,
                    "disagreements": [],
                },
            )
            entry["published_urls"].append({"url": p.url, "role": p.page_role, "inlinks": p.inlinks_count, "indexable": p.indexable})
            beh = self.behavior_by_url.get(p.url)
            if beh:
                entry["total_gsc_clicks"] += beh.gsc_clicks
                entry["total_ga4_key_events"] += beh.ga4_key_events

        for e in self.edges:
            if e.dom_zone.lower() not in EDITORIAL_ZONES:
                continue
            src_p = self.page_by_url.get(e.source_url)
            tgt_p = self.page_by_url.get(e.target_url)
            if src_p and tgt_p and src_p.cluster_id == tgt_p.cluster_id and src_p.cluster_id in clusters:
                clusters[src_p.cluster_id]["editorial_internal_edges"] += 1

        # Detecta desacordos concretos entre os 3 mapas
        for cid, info in clusters.items():
            urls = info["published_urls"]
            roles = {u["role"] for u in urls}
            if len(urls) >= 3 and info["editorial_internal_edges"] == 0:
                info["disagreements"].append(
                    "Cobertura publicada sem conectividade editorial interna no cluster (apenas menu/footer)."
                )
            if "guide" in roles and "case_study" in roles and info["editorial_internal_edges"] < 2:
                info["disagreements"].append(
                    "Cluster possui guia e estudo de caso, mas faltam pontes editoriais ligando afirmações às provas."
                )
            if info["total_gsc_clicks"] > 1000 and "service" not in roles and "pricing" not in roles and cid != "cluster_conversao":
                info["disagreements"].append(
                    "Alta demanda orgânica sem página de oferta ou resolução de objeção conectada ao cluster."
                )

        # Detecta pares com alta sobreposição vetorial (marcados apenas para investigação — nunca 301 automático)
        sim_mat = self.retriever.page_similarity_matrix()
        overlap_investigations = []
        n = len(self.pages)
        for i in range(n):
            for j in range(i + 1, n):
                p1, p2 = self.pages[i], self.pages[j]
                if p1.http_status != 200 or p2.http_status != 200:
                    continue
                sim = float(sim_mat[i, j])
                if sim >= 0.78:
                    same_role = p1.page_role == p2.page_role
                    canonical_conflict = (
                        urlparse(p1.canonical_url).path != urlparse(p1.url).path
                        or urlparse(p2.canonical_url).path != urlparse(p2.url).path
                    )
                    if canonical_conflict:
                        suggested_action = "revisar_consolidacao_ou_canonical"
                    elif same_role:
                        suggested_action = "investigar_diferenciacao_ou_consolidacao"
                    else:
                        suggested_action = "manter_e_interligar_intencoes_distintas"
                    overlap_investigations.append(
                        {
                            "url_a": p1.url,
                            "role_a": p1.page_role,
                            "url_b": p2.url,
                            "role_b": p2.page_role,
                            "page_cosine": round(sim, 4),
                            "suggested_review": suggested_action,
                            "note": "Similaridade alta é evidência para investigação, não receita automática de 301.",
                        }
                    )

        return {
            "clusters": list(clusters.values()),
            "overlap_investigations": overlap_investigations,
        }
