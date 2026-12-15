"""Testes de isolamento de auditoria por pasta de cliente e ano-mês:
`E:\\Clientes\\Neil Patel\\Clientes\\<nome de cliente>\\<ano-mes>`.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from archdecision.cli import main as cli_main
from archdecision.cli import resolve_audit_workspace
from archdecision.ingest.pilot_generator import generate_pilot_dataset
from archdecision.web.api import create_app


def test_resolve_audit_workspace_uses_client_and_period_structure(tmp_path: Path):
    ws, raw, proc, db = resolve_audit_workspace(
        root=tmp_path,
        client="Fashion Bubbles",
        period="2026-12",
        clients_base=str(tmp_path / "Neil Patel" / "Clientes"),
    )
    expected = (tmp_path / "Neil Patel" / "Clientes" / "Fashion Bubbles" / "2026-12" / "Arquitetura").resolve()
    assert ws == expected
    assert raw == expected / "raw"
    assert proc == expected / "processed"
    assert db == expected / "ledger.sqlite"


def test_init_audit_ingest_sf_deliverables_and_web_ui_in_client_folder(tmp_path: Path):
    clients_base = tmp_path / "Neil Patel" / "Clientes"
    client_name = "Acme Corp"
    period = "2026-12"

    # 1. Inicializa pasta do cliente/mês via CLI
    cli_main(
        [
            "--clients-base",
            str(clients_base),
            "--client",
            client_name,
            "--period",
            period,
            "init-audit",
            "--domain",
            "acme.com.br",
        ]
    )
    ws_dir = clients_base / client_name / period / "Arquitetura"
    assert (ws_dir / "raw" / "html_snapshots").is_dir()
    assert (ws_dir / "raw" / "business_metadata_template.csv").exists()

    # 2. Popula a pasta raw do cliente com dados de crawl realistas
    generate_pilot_dataset(ws_dir / "raw")

    # 3. Roda ingest-sf direto na pasta do cliente (gera mapa + fila + pacote de 5 entregáveis)
    cli_main(
        [
            "--clients-base",
            str(clients_base),
            "--client",
            client_name,
            "--period",
            period,
            "ingest-sf",
            "--domain",
            "consultoriaseo-piloto.com.br",
            "--money-pages",
            "https://consultoriaseo-piloto.com.br/servicos/auditoria-seo-tecnica",
        ]
    )

    assert (ws_dir / "ledger.sqlite").exists()
    deliv_dir = ws_dir / "processed" / period / "deliverables"
    assert (deliv_dir / "executive_presentation.pptx").exists()
    assert (deliv_dir / "executive_report.docx").exists()
    assert (deliv_dir / "google_docs_report.md").exists()
    assert (deliv_dir / "implementation_guide.md").exists()
    assert (deliv_dir / "jira_tickets.csv").exists()

    # 4. Web UI lê diretamente da pasta isolada do cliente/mês
    app = create_app(ws_dir)
    client = TestClient(app)
    r_sum = client.get("/api/summary")
    assert r_sum.status_code == 200
    assert r_sum.json()["latest_snapshot"]["snapshot_id"] == period
    assert r_sum.json()["governance"]["total_interventions"] >= 10
