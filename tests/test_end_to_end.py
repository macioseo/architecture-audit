"""Suíte de testes ponta a ponta do ArchDecision.

Valida as 4 camadas, regras SEO vs UX, ablação vs Screaming Frog, verificador HTML,
guardião de experimento, ponte Antigravity e API FastAPI.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from archdecision.cli import run_seed_pilot
from archdecision.decisions.antigravity_bridge import export_evidence_pack, import_llm_annotations
from archdecision.ingest.sections import extract_sections_from_html
from archdecision.retrieval.eligibility import evaluate_eligibility
from archdecision.schemas import PageRecord
from archdecision.storage.analytical import AnalyticalStore
from archdecision.storage.ledger import GovernanceLedger
from archdecision.verify.experiment_guard import audit_experiment_split
from archdecision.verify.html_checker import verify_intervention_in_html
from archdecision.web.api import create_app


def test_section_extraction_separates_boilerplate_from_editorial_but_keeps_graph():
    html = """
    <html><head><title>Guia Teste</title></head>
    <body>
      <header><nav><a href="https://site.com/nav-link">Menu</a></nav></header>
      <main><article>
        <h1>Título Principal</h1>
        <h2>Seção de Redirects</h2>
        <p>Este parágrafo editorial explica em detalhes como validar redirecionamentos 301 antes da troca de domínio sem perder tráfego.</p>
      </article></main>
      <footer><a href="https://site.com/footer-link">Rodapé</a></footer>
    </body></html>
    """
    title, h1, sections, edges = extract_sections_from_html("snap1", "https://site.com/guia", html)
    assert title == "Guia Teste"
    assert h1 == "Título Principal"
    assert len(sections) == 1
    assert "redirecionamentos 301" in sections[0].text_content
    assert "Menu" not in sections[0].text_content
    assert "Rodapé" not in sections[0].text_content
    zones = {e.dom_zone for e in edges}
    assert "Navigation" in zones
    assert "Footer" in zones


def test_eligibility_rules_separate_seo_from_ux():
    src = PageRecord(snapshot_id="s1", url="https://site.com/servico-seo", page_role="service")
    noindex_form = PageRecord(
        snapshot_id="s1",
        url="https://site.com/orcamento",
        http_status=200,
        indexable=False,
        meta_robots="noindex,nofollow",
        page_role="conversion_form",
    )
    redirect_301 = PageRecord(
        snapshot_id="s1",
        url="https://site.com/antigo",
        http_status=301,
        indexable=False,
        page_role="checklist",
    )
    canonical_conflict = PageRecord(
        snapshot_id="s1",
        url="https://site.com/dup",
        canonical_url="https://site.com/servico-seo",
        http_status=200,
        indexable=False,
        page_role="service",
    )

    # Modo SEO bloqueia noindex, 301 e canonical conflitante
    assert not evaluate_eligibility(src, noindex_form, mode="seo").eligible
    assert not evaluate_eligibility(src, redirect_301, mode="seo").eligible
    assert not evaluate_eligibility(src, canonical_conflict, mode="seo").eligible

    # Modo UX permite formulário noindex útil, mas ainda bloqueia 301
    ux_form_res = evaluate_eligibility(src, noindex_form, mode="ux")
    assert ux_form_res.eligible
    assert len(ux_form_res.warnings) >= 1
    assert not evaluate_eligibility(src, redirect_301, mode="ux").eligible


def test_pilot_end_to_end_benchmark_verification_bridge_and_api(tmp_path: Path):
    summary = run_seed_pilot(tmp_path, snapshot_id="pilot_test")
    assert summary["pages"] >= 20
    assert summary["labels_saved"] >= 160
    assert summary["interventions_generated"] >= 10

    # 1. Valida ganho comprovado sobre o baseline Screaming Frog na ablação offline
    delta = summary["benchmark_delta_vs_screaming_frog"]
    assert delta["precision_at_1_gain"] > 0.5
    assert delta["ndcg_at_10_gain"] > 0.3
    assert delta["ineligible_leak_reduction"] > 0.2

    ledger = GovernanceLedger(tmp_path / "data" / "ledger.sqlite")
    store = AnalyticalStore(tmp_path / "data" / "processed")

    # 2. Confirma que ambos os casos do piloto foram gerados (novo link + correção de link errado)
    all_items = ledger.list_interventions(limit=200)
    types_found = {i["intervention_type"] for i in all_items}
    modes_found = {i["eligibility_mode"] for i in all_items}
    assert "add_contextual_link" in types_found
    assert "fix_wrong_target_link" in types_found
    assert "seo" in modes_found
    assert "ux" in modes_found

    # 3. Verificador pós-publicação no HTML: falha antes da edição e passa depois
    fix_item = next(i for i in all_items if i["intervention_type"] == "fix_wrong_target_link")
    before_html = (
        f"<html><body><main><article><h1>Guia</h1><h2>{fix_item['heading_path'].split(' > ')[-1]}</h2>"
        f"<p>Trecho com link antigo <a href=\"{fix_item['current_target_url']}\">antigo</a> ainda presente.</p>"
        f"</article></main></body></html>"
    )
    res_before = verify_intervention_in_html(fix_item, html_content=before_html)
    assert not res_before["passed"]

    after_html = (
        f"<html><body><main><article><h1>Guia</h1><h2>{fix_item['heading_path'].split(' > ')[-1]}</h2>"
        f"<p>Trecho corrigido apontando para <a href=\"{fix_item['target_url']}\">{fix_item['suggested_anchor']}</a> com evidência.</p>"
        f"</article></main></body></html>"
    )
    res_after = verify_intervention_in_html(fix_item, html_content=after_html)
    assert res_after["passed"]
    assert res_after["link_found_in_section"]
    assert res_after["anchor_matched"]

    vid = ledger.record_verification(
        intervention_id=fix_item["intervention_id"],
        source_http_status=200,
        link_found_in_page=res_after["link_found_in_page"],
        link_found_in_section=res_after["link_found_in_section"],
        anchor_matched=res_after["anchor_matched"],
        found_anchor=res_after["found_anchor"],
        target_http_status=200,
        passed=True,
        details=res_after["details"],
    )
    assert vid.startswith("ver_")
    verified_item = ledger.get_intervention(fix_item["intervention_id"])
    assert verified_item is not None and verified_item["status"] == "verified"

    # 4. Guardião de experimento detecta vazamento explícito tratamento -> controle
    add_item = next(i for i in all_items if i["intervention_type"] == "add_contextual_link")
    leak_audit = audit_experiment_split(
        treatment_urls={add_item["source_url"]},
        control_urls={add_item["target_url"]},
        existing_edges=store.load_edges("pilot_test"),
        planned_interventions=[add_item],
    )
    assert not leak_audit["is_clean_for_launch"]
    assert leak_audit["planned_leak_count"] == 1

    # 5. Ponte Antigravity/Gemini exporta e reimporta preservando governança
    pack_path = tmp_path / "data" / "processed" / "pack.jsonl"
    exp_info = export_evidence_pack(ledger, pack_path, status="proposed", limit=5)
    assert exp_info["exported_count"] > 0

    first_pack_rec = json.loads(pack_path.read_text(encoding="utf-8").splitlines()[0])
    annotated_path = tmp_path / "data" / "processed" / "annotated.jsonl"
    annotated_path.write_text(
        json.dumps(
            {
                "intervention_id": first_pack_rec["intervention_id"],
                "suggested_anchor": "âncora refinada pelo Gemini no Antigravity",
                "eeat_gap_note": "Adicionar amostra e janela de medição na seção de resultados.",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    imp_info = import_llm_annotations(ledger, annotated_path)
    assert imp_info["updated_count"] == 1
    updated = ledger.get_intervention(first_pack_rec["intervention_id"])
    assert updated is not None
    assert updated["suggested_anchor"] == "âncora refinada pelo Gemini no Antigravity"

    # 6. Valida API FastAPI completa (incluindo rejeição com motivo obrigatório e criação de rótulo)
    app = create_app(tmp_path)
    client = TestClient(app)

    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "ArchDecision" in r_home.text

    r_sum = client.get("/api/summary")
    assert r_sum.status_code == 200
    assert r_sum.json()["governance"]["evaluation_labels_count"] >= 160

    r_list = client.get("/api/interventions?status=proposed")
    assert r_list.status_code == 200
    target_iid = r_list.json()["items"][0]["intervention_id"]

    # Rejeição sem motivo deve falhar com 422
    r_bad_rej = client.post(
        f"/api/interventions/{target_iid}/review",
        json={"status": "rejected", "reviewer": "jose"},
    )
    assert r_bad_rej.status_code == 422

    # Rejeição com motivo estruturado funciona e aparece no resumo de governança
    r_good_rej = client.post(
        f"/api/interventions/{target_iid}/review",
        json={
            "status": "rejected",
            "reviewer": "jose",
            "rejection_reason_code": "thematic_neighbor_not_useful",
            "review_notes": "Vizinho parecido mas não ajuda o leitor agora.",
        },
    )
    assert r_good_rej.status_code == 200
    assert r_good_rej.json()["status"] == "rejected"

    r_bench = client.get("/api/benchmark")
    assert r_bench.status_code == 200
    assert r_bench.json()["available"] is True

    r_maps = client.get("/api/three-maps")
    assert r_maps.status_code == 200
    assert r_maps.json()["available"] is True

    r_exp = client.get("/api/experiment-split")
    assert r_exp.status_code == 200
    assert r_exp.json()["available"] is True
