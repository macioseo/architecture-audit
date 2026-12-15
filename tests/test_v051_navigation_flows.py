"""Testes de ingestão multi-fonte de fluxo de navegação (GA4 padrão sem BigQuery + BigQuery).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from archdecision.cli import run_seed_pilot
from archdecision.ingest.navigation_flows import (
    cross_check_offered_vs_observed_paths,
    ingest_navigation_transitions,
)
from archdecision.schemas import LinkEdgeRecord, PageRecord


def test_ingest_ga4_referrer_report_without_bigquery_filters_external_and_normalizes(tmp_path: Path):
    csv_file = tmp_path / "ga4_free_form.csv"
    csv_file.write_text(
        "Page referrer,Page path and screen class,Views,Key events,Bounce rate\n"
        "https://www.meusite.com.br/guia-a?utm_source=teste,/servico-b?ref=1,120,12,0.22\n"
        "https://google.com/,/guia-a,500,5,0.40\n"
        "https://meusite.com.br/guia-a,/guia-a,15,0,0.50\n",
        encoding="utf-8",
    )

    records = ingest_navigation_transitions(csv_file, site_domain="meusite.com.br")
    # Deve ignorar google.com (externo) e self-loop (/guia-a -> /guia-a)
    assert len(records) == 1
    rec = records[0]
    assert rec.source_type == "ga4_referrer_report"
    assert rec.source_url == "https://meusite.com.br/guia-a"
    assert rec.target_url == "https://meusite.com.br/servico-b"
    assert rec.transitions_count == 120
    assert rec.downstream_key_events == 12


def test_cross_check_distinguishes_dead_end_nav_only_and_healthy(tmp_path: Path):
    pages = [
        PageRecord(snapshot_id="s1", url="https://meusite.com.br/guia"),
        PageRecord(snapshot_id="s1", url="https://meusite.com.br/destino-ruim"),
        PageRecord(snapshot_id="s1", url="https://meusite.com.br/servico-menu"),
    ]
    edges = [
        LinkEdgeRecord(
            snapshot_id="s1",
            source_url="https://meusite.com.br/guia",
            target_url="https://meusite.com.br/destino-ruim",
            dom_zone="Content",
        ),
        LinkEdgeRecord(
            snapshot_id="s1",
            source_url="https://meusite.com.br/guia",
            target_url="https://meusite.com.br/servico-menu",
            dom_zone="Navigation",
        ),
    ]
    csv_file = tmp_path / "transitions.csv"
    csv_file.write_text(
        "source_url,target_url,source_type,transitions_count,transition_rate,downstream_key_events,target_bounce_rate\n"
        "https://meusite.com.br/guia,https://meusite.com.br/destino-ruim,bigquery_events,45,0.12,0,0.78\n"
        "https://meusite.com.br/guia,https://meusite.com.br/servico-menu,bigquery_events,80,0.20,10,0.18\n",
        encoding="utf-8",
    )
    transitions = ingest_navigation_transitions(csv_file, "meusite.com.br")
    report = cross_check_offered_vs_observed_paths(pages, edges, transitions, "meusite.com.br")

    assert report["available"] is True
    assert report["evidence_source"] == "bigquery_events"
    diags = {f["diagnosis"] for f in report["findings"]}
    assert "clicked_but_dead_end" in diags
    assert "nav_only_high_demand" in diags


def test_pilot_embeds_ga4_referrer_flow_without_bigquery(tmp_path: Path):
    res = run_seed_pilot(tmp_path, snapshot_id="pilot_nav")
    arch_map = json.loads(Path(res["audit_artifacts"]["architecture_map_json"]).read_text(encoding="utf-8"))
    nav = arch_map["navigation_flow_vs_graph"]
    assert nav["available"] is True
    assert nav["evidence_source"] == "ga4_referrer_report"
    assert nav["transitions_count"] >= 3


def test_ingest_ga4_ptbr_ui_export_with_preamble_and_percent(tmp_path: Path):
    csv_file = tmp_path / "ga4_ptbr.csv"
    csv_file.write_text(
        "# ----------------------------------------\n"
        "# Master Certificações\n"
        "# ----------------------------------------\n"
        "Referenciador da página,Caminho da página e classe da tela,Visualizações,Taxa de rejeição,Eventos principais\n"
        ",Total,661,\"26,17%\",2\n"
        "https://master.org.br/produtos/,/,4,0%,2\n"
        "http://master.org.br/,/consultas-publicas/,1,100%,0\n"
        "http://master.org.br/,/en/anatel-act/,2,\"50,5%\",0\n",
        encoding="utf-8",
    )

    records = ingest_navigation_transitions(csv_file, site_domain="master.org.br")
    assert len(records) == 3
    by_target = {r.target_url: r for r in records}
    assert by_target["https://master.org.br/"].downstream_key_events == 2
    assert by_target["https://master.org.br/consultas-publicas"].target_bounce_rate == 1.0
    assert by_target["https://master.org.br/en/anatel-act"].target_bounce_rate == 0.505
