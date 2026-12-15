"""Testes da Etapa C (v0.3.0): Web UI v0.2, revisão de taxonomia SKOS e cenário Portal de Vagas.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from archdecision.cli import run_jobs_pilot
from archdecision.storage.ledger import GovernanceLedger
from archdecision.web.api import create_app


def test_jobs_portal_separates_concept_hub_facets_collection_and_journey(tmp_path: Path):
    res = run_jobs_pilot(tmp_path, snapshot_id="jobs_test")
    roles = res["presentation_roles"]

    # Confirma separação GOV.UK dos 4 papéis de apresentação distintos no mesmo site
    assert roles.get("topic_hub", 0) >= 1
    assert roles.get("facet", 0) >= 2
    assert roles.get("editorial_collection", 0) >= 1
    assert roles.get("step_by_step_journey", 0) >= 1

    ledger = GovernanceLedger(tmp_path / "data" / "ledger.sqlite")
    items = ledger.list_interventions(limit=100)

    # Facetas noindex (remoto / sênior) jamais devem ser sugeridas como destino SEO
    for it in items:
        if it["eligibility_mode"] == "seo":
            assert "remoto" not in it["target_url"]
            assert "senior" not in it["target_url"]

    # Deve existir recomendação ligando hub /vagas/seo-tecnico à jornada internacional ou coleção
    targets = {it["target_url"] for it in items}
    assert any("prepare-se-entrevista-internacional" in t or "melhores-empresas-seo" in t for t in targets)

    # Artefato architecture_map.json gerado com Pergunta 1
    arch_map = json.loads(Path(res["audit_artifacts"]["architecture_map_json"]).read_text(encoding="utf-8"))
    assert arch_map["site_domain"] == "vagas-tech-piloto.com.br"
    assert len(arch_map["question_1_strategic_findability"]) >= 3


def test_web_ui_v02_endpoints_scope_filter_and_taxonomy_review(tmp_path: Path):
    run_jobs_pilot(tmp_path, snapshot_id="jobs_ui_test")
    app = create_app(tmp_path)
    client = TestClient(app)

    # HTML contém a nova aba Mapa & Taxonomia SKOS e filtro de escopo
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Mapa &amp; Taxonomia SKOS" in r_home.text
    assert "filterScope" in r_home.text

    # Filtro por change_scope funciona
    r_scope = client.get("/api/interventions?change_scope=pontual")
    assert r_scope.status_code == 200
    assert r_scope.json()["count"] >= 1

    # Revisão de sugestão de conceito SKOS (model_suggested -> editorial_approved)
    r_tax = client.get("/api/taxonomy")
    assert r_tax.status_code == 200
    suggestions = r_tax.json()["model_suggestions"]
    assert len(suggestions) >= 1
    first_asg = suggestions[0]["assignment_id"]

    r_rev = client.post(
        f"/api/taxonomy/assignments/{first_asg}/review",
        json={"decision": "accepted"},
    )
    assert r_rev.status_code == 200
    assert r_rev.json()["status"] == "accepted"
    assert r_rev.json()["source"] == "editorial_approved"
