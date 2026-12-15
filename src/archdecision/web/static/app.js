/* ArchDecision — Lógica client-side da Web UI (fila, rotulagem pt-BR, ablação, governança)
 * Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
 */

const state = {
  interventions: [],
  selectedIndex: 0,
  activeTabId: "tab-queue",
};

const RELATION_LABELS = {
  explica: "Explica",
  compara: "Compara",
  comprova: "Comprova",
  resolve_objecao: "Resolve objeção",
  leva_a_oferta: "Leva à oferta",
  leva_ao_suporte: "Leva ao suporte",
  nenhum_link: "Nenhum link",
};

const STATUS_META = {
  proposed: { label: "Proposto", cls: "status-neutral" },
  approved: { label: "Aprovado", cls: "status-ok" },
  rejected: { label: "Rejeitado", cls: "status-danger" },
  inconclusive: { label: "Inconclusivo", cls: "status-warn" },
  published: { label: "Publicado", cls: "status-warn" },
  verified: { label: "Verificado no HTML", cls: "status-ok" },
  verification_failed: { label: "Falhou na verificação", cls: "status-danger" },
};

function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function showToast(msg) {
  const el = document.getElementById("toastBanner");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => { el.hidden = true; }, 3500);
}

async function apiJson(url, options = {}) {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.detail || "Falha na requisição.");
  }
  return data;
}

/* ---------------- Tabs acessíveis (modern-web-guidance/tabs) ---------------- */
function initTabs() {
  const tabs = Array.from(document.querySelectorAll('.tablist [role="tab"]'));
  const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

  function selectTab(targetTab, focusTab = false) {
    state.activeTabId = targetTab.id;
    for (const tab of tabs) {
      const active = tab === targetTab;
      tab.setAttribute("aria-selected", String(active));
      tab.toggleAttribute("focusgroupstart", active);
    }
    for (const panel of panels) {
      const active = panel.getAttribute("aria-labelledby") === targetTab.id;
      if (active) {
        panel.hidden = false;
        panel.setAttribute("tabindex", "0");
      } else {
        panel.hidden = "until-found";
        panel.removeAttribute("tabindex");
      }
    }
    targetTab.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (focusTab) targetTab.focus();
  }

  for (const tab of tabs) {
    tab.addEventListener("click", () => selectTab(tab));
    // Fallback de setas direcionais para navegadores sem focusgroup nativo
    tab.addEventListener("keydown", (ev) => {
      const idx = tabs.indexOf(tab);
      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        selectTab(tabs[(idx + 1) % tabs.length], true);
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        selectTab(tabs[(idx - 1 + tabs.length) % tabs.length], true);
      } else if (ev.key === "Home") {
        ev.preventDefault();
        selectTab(tabs[0], true);
      } else if (ev.key === "End") {
        ev.preventDefault();
        selectTab(tabs[tabs.length - 1], true);
      }
    });
  }

  // Sincroniza aba quando find-in-page abre painel com hidden="until-found"
  for (const panel of panels) {
    panel.addEventListener("beforematch", () => {
      const owner = document.getElementById(panel.getAttribute("aria-labelledby"));
      if (owner) selectTab(owner);
    });
  }
}

/* ---------------- Light-dismiss fallback para Safari (modern-web-guidance) ---------------- */
function enableLightDismissFallback(dialog) {
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    dialog.addEventListener("click", (event) => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      const inside =
        rect.top <= event.clientY &&
        event.clientY <= rect.top + rect.height &&
        rect.left <= event.clientX &&
        event.clientX <= rect.left + rect.width;
      if (!inside) dialog.close();
    });
  }
}

/* ---------------- Summary & Fila ---------------- */
async function loadSummary() {
  const data = await apiJson("/api/summary");
  const snap = data.latest_snapshot;
  document.getElementById("snapshotBadge").textContent = snap
    ? `Snapshot ${snap.snapshot_id} · ${snap.site_domain}`
    : "Sem snapshot";

  const gov = data.governance;
  document.getElementById("kpiTotal").textContent = String(gov.total_interventions);
  const st = gov.by_status || {};
  document.getElementById("kpiBreakdown").textContent =
    `${st.proposed || 0} propostos · ${st.approved || 0} aprovados · ${st.rejected || 0} rejeitados`;

  document.getElementById("kpiAccept").textContent =
    gov.editorial_acceptance_rate !== null
      ? `${(gov.editorial_acceptance_rate * 100).toFixed(1)}%`
      : "Sem revisões";

  const delta = data.latest_benchmark_delta;
  if (delta) {
    const sign = delta.ndcg_at_10_gain >= 0 ? "+" : "";
    document.getElementById("kpiDeltaNdcg").textContent = `${sign}${delta.ndcg_at_10_gain.toFixed(3)}`;
    document.getElementById("kpiDeltaLeak").textContent =
      `Redução de destinos inelegíveis: ${(delta.ineligible_leak_reduction * 100).toFixed(1)} pp`;
  }
  document.getElementById("kpiLabels").textContent = String(gov.evaluation_labels_count);
}

async function loadQueue() {
  const params = new URLSearchParams({
    status: document.getElementById("filterStatus").value,
    change_scope: document.getElementById("filterScope").value,
    intervention_type: document.getElementById("filterType").value,
    eligibility_mode: document.getElementById("filterMode").value,
    relation_type: document.getElementById("filterRelation").value,
  });
  const data = await apiJson(`/api/interventions?${params.toString()}`);
  state.interventions = data.items;
  state.selectedIndex = Math.min(state.selectedIndex, Math.max(0, state.interventions.length - 1));
  renderQueue();
}

function renderQueue() {
  const container = document.getElementById("queueList");
  if (!state.interventions.length) {
    container.innerHTML = `<p class="helper-text">Nenhuma intervenção encontrada para os filtros atuais.</p>`;
    return;
  }

  container.innerHTML = state.interventions.map((item, idx) => {
    const st = STATUS_META[item.status] || { label: item.status, cls: "status-neutral" };
    const typeLabel = item.intervention_type === "fix_wrong_target_link"
      ? "Corrigir destino errado"
      : "Novo link contextual";
    const typeCls = item.intervention_type === "fix_wrong_target_link" ? "status-warn" : "status-neutral";
    const modeLabel = item.eligibility_mode === "ux" ? "Modo UX" : "Modo SEO";
    const relLabel = RELATION_LABELS[item.relation_type] || item.relation_type;
    const scopeLabel = item.change_scope || "pontual";
    const scopeCls = scopeLabel === "estrutural" ? "status-danger" : (scopeLabel === "template" ? "status-warn" : "status-neutral");

    const contrasHtml = (item.contraindications || []).length
      ? `<div class="alert-box alert-warn"><strong>Atenção editorial:</strong> ${item.contraindications.map(esc).join(" · ")}</div>`
      : "";

    const wrongTargetHtml = item.current_target_url
      ? `<div class="alert-box alert-danger"><strong>Link atual com problema:</strong> <code>${esc(item.current_target_url)}</code> — ${esc(item.structural_evidence.current_link_issue)}</div>`
      : "";

    const sem = item.semantic_evidence;
    const str = item.structural_evidence;
    const beh = item.behavioral_evidence;
    const biz = item.business_editorial;
    const meas = item.measurement_plan;

    return `
      <article class="intervention-card ${idx === state.selectedIndex ? "is-selected" : ""}" data-index="${idx}" data-id="${esc(item.intervention_id)}">
        <div class="card-top">
          <div class="badge-row">
            <span class="status-pill ${st.cls}">${esc(st.label)}</span>
            <span class="status-pill ${typeCls}">${typeLabel}</span>
            <span class="status-pill ${scopeCls}">Escopo: ${esc(scopeLabel)}</span>
            <span class="status-pill status-neutral">${modeLabel}</span>
            <span class="status-pill status-neutral">Relação: ${esc(relLabel)}</span>
          </div>
          <div class="score-pair">
            <span class="status-pill ${item.editorial_quality_grade === "A" ? "status-ok" : "status-neutral"}">
              Qualidade editorial: ${esc(item.editorial_quality_grade)} (${item.editorial_quality_score.toFixed(2)})
            </span>
            <span class="status-pill ${item.business_priority_tier === "P1" ? "status-warn" : "status-neutral"}">
              Prioridade negócio: ${esc(item.business_priority_tier)} (${item.business_priority_score.toFixed(2)})
            </span>
          </div>
        </div>

        <p class="url-line"><strong>Origem (${esc(item.document_id || "sem doc_id")}):</strong> ${esc(item.source_url)} · <span>${esc(item.heading_path)}</span></p>
        <p class="url-line"><strong>Destino proposto:</strong> ${esc(item.target_url)} (${esc(item.target_role)})</p>
        ${wrongTargetHtml}
        <blockquote class="excerpt-box">${esc(item.excerpt)}</blockquote>
        <p class="rationale-text">${esc(item.rationale)}</p>
        <p class="helper-text"><strong>Alternativa descartada:</strong> ${esc(item.discarded_alternative || "—")}</p>
        ${contrasHtml}

        <div class="anchor-editor">
          <label for="anchor-${esc(item.intervention_id)}"><strong>Âncora sugerida:</strong></label>
          <input id="anchor-${esc(item.intervention_id)}" type="text" value="${esc(item.suggested_anchor)}">
        </div>

        <div class="card-actions">
          <button type="button" class="btn btn-ok" data-action="approve" data-id="${esc(item.intervention_id)}">Aprovar intervenção</button>
          <button type="button" class="btn btn-danger" data-action="reject" data-id="${esc(item.intervention_id)}">Rejeitar com motivo</button>
          <button type="button" class="btn btn-secondary" data-action="inconclusive" data-id="${esc(item.intervention_id)}">Marcar inconclusivo</button>
          <button type="button" class="btn btn-secondary" data-action="publish" data-id="${esc(item.intervention_id)}">Marcar como publicado</button>
          ${item.status !== "proposed" ? `<button type="button" class="btn btn-secondary" data-action="reopen" data-id="${esc(item.intervention_id)}">Reabrir proposta</button>` : ""}
        </div>

        <details class="evidence-drawer">
          <summary>Ver evidências separadas nas 4 camadas e plano de medição</summary>
          <div class="layers-grid">
            <div class="layer-box">
              <h4>1. Camada Semântica</h4>
              <dl>
                <dt>BM25 lexical:</dt><dd>${sem.lexical_bm25_score.toFixed(3)}</dd>
                <dt>Cosseno denso:</dt><dd>${sem.dense_cosine_score.toFixed(3)}</dd>
                <dt>RRF híbrido:</dt><dd>${sem.hybrid_rrf_score.toFixed(3)}</dd>
                <dt>Reranker:</dt><dd>${sem.reranker_score.toFixed(3)}</dd>
                <dt>Baseline SF:</dt><dd>${sem.baseline_sf_similarity !== null ? sem.baseline_sf_similarity.toFixed(2) : "—"}</dd>
                <dt>Termos:</dt><dd>${esc((sem.matched_terms || []).join(", ") || "—")}</dd>
              </dl>
            </div>
            <div class="layer-box">
              <h4>2. Camada Estrutural</h4>
              <dl>
                <dt>Link editorial existe:</dt><dd>${str.edge_exists_in_editorial ? "Sim" : "Não"}</dd>
                <dt>Existe em menu/footer:</dt><dd>${str.edge_exists_in_nav_or_footer ? "Sim" : "Não"}</dd>
                <dt>Status destino:</dt><dd>HTTP ${str.target_http_status}</dd>
                <dt>Canonical OK:</dt><dd>${str.target_canonical_ok ? "Sim" : "Conflito"}</dd>
                <dt>Indexável:</dt><dd>${str.target_indexable ? "Sim" : "Noindex"}</dd>
                <dt>Profundidade:</dt><dd>${str.source_click_depth} → ${str.target_click_depth}</dd>
              </dl>
            </div>
            <div class="layer-box">
              <h4>3. Camada Comportamental</h4>
              <dl>
                <dt>Grão:</dt><dd>${esc(beh.grain)} (${esc(beh.period_label)})</dd>
                <dt>Cliques GSC origem:</dt><dd>${beh.source_gsc_clicks}</dd>
                <dt>Sessões GA4 origem:</dt><dd>${beh.source_ga4_sessions}</dd>
                <dt>Taxa clique interno:</dt><dd>${(beh.source_internal_click_rate * 100).toFixed(1)}%</dd>
                <dt>Eventos-chave destino:</dt><dd>${beh.target_ga4_key_events}</dd>
                <dt>Diagnóstico:</dt><dd>${esc(beh.diagnosis_bucket)}</dd>
              </dl>
            </div>
            <div class="layer-box">
              <h4>4. Comercial, E-E-A-T e Medição</h4>
              <dl>
                <dt>Oferta:</dt><dd>${esc(biz.offer_name || "—")}</dd>
                <dt>Valor estimado lead:</dt><dd>R$ ${Number(biz.estimated_lead_value_brl || 0).toFixed(0)}</dd>
                <dt>Provas no destino:</dt><dd>${biz.target_proof_count}</dd>
                <dt>Sinal inicial:</dt><dd>${esc(meas.early_signal)}</dd>
                <dt>KPI negócio:</dt><dd>${esc(meas.business_kpi)}</dd>
              </dl>
            </div>
          </div>
        </details>
      </article>
    `;
  }).join("");
}

async function handleCardAction(action, interventionId) {
  const anchorInput = document.getElementById(`anchor-${interventionId}`);
  const anchorVal = anchorInput ? anchorInput.value.trim() : undefined;

  if (action === "reject") {
    document.getElementById("rejectInterventionId").value = interventionId;
    document.getElementById("rejectNotes").value = "";
    document.getElementById("rejectDialog").showModal();
    return;
  }

  const statusMap = { approve: "approved", publish: "published", inconclusive: "inconclusive", reopen: "proposed" };
  const targetStatus = statusMap[action];
  if (!targetStatus) return;

  await apiJson(`/api/interventions/${interventionId}/review`, {
    method: "POST",
    body: JSON.stringify({
      status: targetStatus,
      reviewer: "editorial_ui",
      suggested_anchor: anchorVal,
    }),
  });
  showToast(`Intervenção atualizada para: ${STATUS_META[targetStatus].label}.`);
  await Promise.all([loadSummary(), loadQueue(), loadGovernance()]);
}

/* ---------------- Mapa da Arquitetura & Taxonomia SKOS ---------------- */
async function loadArchitectureAndTaxonomy() {
  const [arch, tax] = await Promise.all([
    apiJson("/api/architecture-map"),
    apiJson("/api/taxonomy"),
  ]);

  const summaryBox = document.getElementById("archSummaryBox");
  const tbody = document.getElementById("findabilityTableBody");
  if (!arch.available) {
    summaryBox.textContent = "Mapa da arquitetura ainda não gerado para este snapshot.";
    tbody.innerHTML = "";
  } else {
    const s = arch.summary;
    summaryBox.textContent =
      `URLs HTTP 200: ${s.total_urls_200} · Páginas estratégicas sem link editorial: ${s.strategic_pages_without_editorial_links} · Papéis GOV.UK: ${JSON.stringify(s.presentation_roles)}`;

    tbody.innerHTML = (arch.question_1_strategic_findability || []).map((r) => {
      const cls = r.finding === "encontravel_em_contexto_editorial" ? "status-ok" : "status-warn";
      return `
        <tr>
          <th>
            <div class="url-line">${esc(r.url)}</div>
            <div class="helper-text">${esc(r.document_id)}</div>
          </th>
          <td>${esc(r.presentation_role)}</td>
          <td>${r.editorial_inlinks}</td>
          <td>${r.global_nav_inlinks}</td>
          <td>${(r.global_nav_dependency_ratio * 100).toFixed(0)}%</td>
          <td><span class="status-pill ${cls}">${esc(r.finding)}</span></td>
        </tr>
      `;
    }).join("");
  }

  const taxContainer = document.getElementById("taxonomyPanels");
  const conceptsHtml = (tax.concepts || []).map((c) => `
    <li style="margin-block-end:0.45rem;">
      <strong>${esc(c.pref_label)}</strong> (<code>${esc(c.concept_id)}</code> · dono: ${esc(c.editorial_owner)})
      <div class="helper-text">Sinônimos: ${esc((c.alt_labels || []).join(", ") || "—")}</div>
    </li>
  `).join("");

  const suggestionsHtml = (tax.model_suggestions || []).map((a) => `
    <div style="margin-block-end:0.75rem; padding-block-end:0.65rem; border-block-end:1px solid var(--border);">
      <div class="url-line">${esc(a.url)}</div>
      <div class="helper-text">Sugestão: <strong>${esc(a.concept_id)}</strong> (${(a.confidence * 100).toFixed(0)}%) · Status: ${esc(a.status)}</div>
      <div style="display:flex; gap:0.5rem; margin-block-start:0.4rem;">
        <button type="button" class="btn btn-ok btn-compact" data-tax-action="accepted" data-asg="${esc(a.assignment_id)}">Aprovar conceito</button>
        <button type="button" class="btn btn-danger btn-compact" data-tax-action="rejected" data-asg="${esc(a.assignment_id)}">Rejeitar</button>
      </div>
    </div>
  `).join("") || "<p class='helper-text'>Nenhuma sugestão pendente.</p>";

  const disagreements = (arch.available && arch.taxonomy_vs_classification_vs_clusters?.disagreements) || [];
  const disHtml = disagreements.length
    ? `<ul>${disagreements.map((d) => `<li><strong>${esc(d.type)}</strong> em <code>${esc(d.url)}</code>: editorial=${esc(d.editorial_concepts.join(", ") || "vazio")} vs sugerido=${esc(d.suggested_concepts.join(", "))}</li>`).join("")}</ul>`
    : "<p class='helper-text'>Sem desacordos registrados entre taxonomia editorial e modelo.</p>";

  taxContainer.innerHTML = `
    <div class="info-panel">
      <h3>Vocabulário Controlado SKOS (${(tax.concepts || []).length})</h3>
      <ul>${conceptsHtml}</ul>
    </div>
    <div class="info-panel">
      <h3>Sugestões Automáticas (Annif-style)</h3>
      ${suggestionsHtml}
    </div>
    <div class="info-panel">
      <h3>Desacordos: Editorial × Modelo × Clusters</h3>
      ${disHtml}
    </div>
  `;
}

/* ---------------- Rotulagem pt-BR ---------------- */
async function loadLabels() {
  const split = document.getElementById("labelSplitFilter").value;
  const data = await apiJson(`/api/labels?split=${encodeURIComponent(split)}&limit=300`);
  const tbody = document.getElementById("labelsTableBody");
  tbody.innerHTML = data.items.map((row) => `
    <tr>
      <th>
        <div>${esc(row.heading_path)}</div>
        <div class="url-line">${esc(row.source_url)}</div>
      </th>
      <td class="url-line">${esc(row.target_url)}</td>
      <td><span class="status-pill ${row.relevance_grade >= 2 ? "status-ok" : "status-neutral"}">${row.relevance_grade}</span></td>
      <td>${esc(RELATION_LABELS[row.expected_relation] || row.expected_relation)}</td>
      <td>${esc(row.negative_type || "—")}</td>
      <td>${esc(row.eligibility_mode)} / ${esc(row.split)}</td>
    </tr>
  `).join("");
}

/* ---------------- Benchmark & Ablação ---------------- */
async function loadBenchmark() {
  const data = await apiJson("/api/benchmark");
  if (!data.available) return;
  const res = data.results;
  document.getElementById("benchMeta").textContent =
    `Run ${data.run_id} · ${res.sections_evaluated} seções / ${res.labels_evaluated} pares (${res.split}) · Modelo: ${res.embedding_model_id}`;

  const tbody = document.getElementById("benchTableBody");
  tbody.innerHTML = res.strategies.map((s) => `
    <tr>
      <th>${esc(s.strategy)}</th>
      <td>${s.precision_at_1.toFixed(3)}</td>
      <td>${s.precision_at_5.toFixed(3)}</td>
      <td><strong>${s.ndcg_at_10.toFixed(3)}</strong></td>
      <td>${s.abstention_accuracy !== null ? `${(s.abstention_accuracy * 100).toFixed(0)}%` : "—"}</td>
      <td><span class="status-pill ${s.ineligible_leak_rate === 0 ? "status-ok" : "status-danger"}">${(s.ineligible_leak_rate * 100).toFixed(1)}%</span></td>
      <td>${s.latency_ms_per_section.toFixed(2)} ms</td>
    </tr>
  `).join("");

  const best = res.strategies[res.strategies.length - 1];
  const fpBox = document.getElementById("fpTemplateBox");
  const fpEntries = Object.entries(best.false_positives_by_template || {});
  fpBox.innerHTML = `
    <div class="info-panel">
      <h3>Falsos positivos por template (${esc(best.strategy)})</h3>
      ${fpEntries.map(([tpl, v]) => `
        <p class="helper-text"><strong>${esc(tpl)}:</strong> ${v.false_positives} falsos positivos em ${v.recommended} recomendações (${(v.fp_rate * 100).toFixed(1)}%)</p>
      `).join("")}
    </div>
    <div class="info-panel">
      <h3>Ganho líquido sobre o baseline Screaming Frog</h3>
      <p class="helper-text">Precision@1: <strong>+${res.delta_vs_screaming_frog.precision_at_1_gain.toFixed(3)}</strong></p>
      <p class="helper-text">nDCG@10: <strong>+${res.delta_vs_screaming_frog.ndcg_at_10_gain.toFixed(3)}</strong></p>
      <p class="helper-text">Redução de vazamento de destinos inelegíveis: <strong>${(res.delta_vs_screaming_frog.ineligible_leak_reduction * 100).toFixed(1)} pp</strong></p>
    </div>
  `;
}

/* ---------------- Governança, 3 Mapas e Experimento ---------------- */
async function loadGovernance() {
  const [summary, maps, exp] = await Promise.all([
    apiJson("/api/summary"),
    apiJson("/api/three-maps"),
    apiJson("/api/experiment-split"),
  ]);

  const container = document.getElementById("governancePanels");
  const rejList = (summary.governance.rejection_reasons || []).length
    ? summary.governance.rejection_reasons.map((r) => `<li><strong>${esc(r.rejection_reason_code)}:</strong> ${r.cnt}</li>`).join("")
    : "<li>Nenhuma rejeição registrada ainda — revise a fila para alimentar o histórico.</li>";

  const mapsHtml = maps.available
    ? (maps.clusters || []).map((c) => `
        <div style="margin-block-end:0.75rem;">
          <strong>${esc(c.cluster_id)}</strong> (${c.published_urls.length} URLs · ${c.editorial_internal_edges} links editoriais internos · ${c.total_gsc_clicks} cliques GSC)
          ${(c.disagreements || []).length ? `<ul>${c.disagreements.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>` : "<p class='helper-text'>Sem desacordos críticos.</p>"}
        </div>
      `).join("")
    : "<p class='helper-text'>Auditoria dos 3 mapas ainda não gerada.</p>";

  const expHtml = exp.available
    ? `
        <p><span class="status-pill ${exp.audit.is_clean_for_launch ? "status-ok" : "status-warn"}">${esc(exp.audit.verdict)}</span></p>
        <p class="helper-text">Tratamento: ${exp.audit.treatment_count} URLs (${exp.proposal.treatment_gsc_clicks} cliques GSC) · Controle: ${exp.audit.control_count} URLs (${exp.proposal.control_gsc_clicks} cliques GSC)</p>
        ${(exp.audit.planned_leaks || []).length
          ? `<div class="alert-box alert-warn"><strong>Vazamentos detectados (${exp.audit.planned_leak_count}):</strong><ul>${exp.audit.planned_leaks.map((l) => `<li>${esc(l.source_url)} → ${esc(l.target_url)} (${esc(l.direction)})</li>`).join("")}</ul></div>`
          : "<p class='helper-text'>Zero intervenções cruzando fronteira entre tratamento e controle.</p>"}
      `
    : "<p class='helper-text'>Plano experimental indisponível.</p>";

  container.innerHTML = `
    <div class="info-panel">
      <h3>Histórico de rejeições editoriais</h3>
      <ul>${rejList}</ul>
    </div>
    <div class="info-panel">
      <h3>Guardião do experimento (Tratamento vs Controle)</h3>
      ${expHtml}
    </div>
    <div class="info-panel">
      <h3>Auditoria dos 3 mapas (publicado × conectado × demandado)</h3>
      ${mapsHtml}
    </div>
  `;
}

/* ---------------- Eventos e Atalhos de Teclado ---------------- */
function bindEvents() {
  for (const id of ["filterStatus", "filterScope", "filterType", "filterMode", "filterRelation"]) {
    document.getElementById(id).addEventListener("change", loadQueue);
  }
  document.getElementById("labelSplitFilter").addEventListener("change", loadLabels);

  document.getElementById("taxonomyPanels").addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-tax-action]");
    if (!btn) return;
    await apiJson(`/api/taxonomy/assignments/${btn.dataset.asg}/review`, {
      method: "POST",
      body: JSON.stringify({ decision: btn.dataset.taxAction }),
    });
    showToast("Classificação SKOS atualizada.");
    await loadArchitectureAndTaxonomy();
  });

  document.getElementById("queueList").addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-action]");
    if (btn) {
      handleCardAction(btn.dataset.action, btn.dataset.id).catch((e) => showToast(e.message));
      return;
    }
    const card = ev.target.closest(".intervention-card");
    if (card) {
      state.selectedIndex = Number(card.dataset.index);
      renderQueue();
    }
  });

  const rejectDialog = document.getElementById("rejectDialog");
  enableLightDismissFallback(rejectDialog);
  document.getElementById("btnCloseReject").addEventListener("click", () => rejectDialog.close());
  document.getElementById("btnCancelReject").addEventListener("click", () => rejectDialog.close());
  document.getElementById("rejectForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const id = document.getElementById("rejectInterventionId").value;
    const reason = document.getElementById("rejectReasonSelect").value;
    const notes = document.getElementById("rejectNotes").value.trim();
    await apiJson(`/api/interventions/${id}/review`, {
      method: "POST",
      body: JSON.stringify({
        status: "rejected",
        reviewer: "editorial_ui",
        rejection_reason_code: reason,
        review_notes: notes,
      }),
    });
    rejectDialog.close();
    showToast("Rejeição registrada no Ledger de governança.");
    await Promise.all([loadSummary(), loadQueue(), loadGovernance()]);
  });

  const newLabelDialog = document.getElementById("newLabelDialog");
  enableLightDismissFallback(newLabelDialog);
  document.getElementById("btnOpenNewLabel").addEventListener("click", () => newLabelDialog.showModal());
  document.getElementById("btnCloseNewLabel").addEventListener("click", () => newLabelDialog.close());
  document.getElementById("btnCancelNewLabel").addEventListener("click", () => newLabelDialog.close());
  document.getElementById("newLabelForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    await apiJson("/api/labels", {
      method: "POST",
      body: JSON.stringify({
        source_url: document.getElementById("lblSourceUrl").value.trim(),
        section_uid: document.getElementById("lblSectionUid").value.trim(),
        heading_path: document.getElementById("lblHeadingPath").value.trim(),
        excerpt: document.getElementById("lblExcerpt").value.trim(),
        target_url: document.getElementById("lblTargetUrl").value.trim(),
        relevance_grade: Number(document.getElementById("lblGrade").value),
        expected_relation: document.getElementById("lblRelation").value,
      }),
    });
    newLabelDialog.close();
    showToast("Novo rótulo pt-BR salvo.");
    await Promise.all([loadSummary(), loadLabels()]);
  });

  document.getElementById("btnRunBenchmark").addEventListener("click", async () => {
    showToast("Executando ablação offline...");
    await apiJson("/api/benchmark/run?split=test&mode=seo", { method: "POST" });
    await Promise.all([loadSummary(), loadBenchmark()]);
    showToast("Benchmark atualizado.");
  });

  document.getElementById("btnExportLlm").addEventListener("click", async () => {
    const res = await apiJson("/api/export-llm-pack?status=proposed", { method: "POST" });
    showToast(`Lote JSONL exportado (${res.exported_count} itens) para Gemini no Antigravity.`);
  });

  // Navegação por teclado na fila (sem exigir acordes complexos)
  document.addEventListener("keydown", (ev) => {
    if (state.activeTabId !== "tab-queue") return;
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
    if (rejectDialog.open || newLabelDialog.open) return;
    if (!state.interventions.length) return;

    if (ev.key.toLowerCase() === "j") {
      state.selectedIndex = Math.min(state.interventions.length - 1, state.selectedIndex + 1);
      renderQueue();
    } else if (ev.key.toLowerCase() === "k") {
      state.selectedIndex = Math.max(0, state.selectedIndex - 1);
      renderQueue();
    } else if (ev.key.toLowerCase() === "a") {
      const cur = state.interventions[state.selectedIndex];
      if (cur) handleCardAction("approve", cur.intervention_id).catch((e) => showToast(e.message));
    } else if (ev.key.toLowerCase() === "r") {
      const cur = state.interventions[state.selectedIndex];
      if (cur) handleCardAction("reject", cur.intervention_id).catch((e) => showToast(e.message));
    }
  });
}

async function bootstrap() {
  initTabs();
  bindEvents();
  await Promise.all([loadSummary(), loadQueue(), loadArchitectureAndTaxonomy(), loadLabels(), loadBenchmark(), loadGovernance()]);
}

bootstrap().catch((err) => showToast(err.message));
