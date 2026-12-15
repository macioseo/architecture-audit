"""Teste de governança documental (ISO 9001 Cl. 7.5): garante que
`docs/MANUAL_EXECUCAO_JUNIOR.md` e `docs/MANUAL_EXECUCAO_JUNIOR.html` permaneçam sincronizados.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "docs" / "MANUAL_EXECUCAO_JUNIOR.md"
HTML_PATH = ROOT / "docs" / "MANUAL_EXECUCAO_JUNIOR.html"

REQUIRED_INPUT_FILES = (
    "internal_html.csv",
    "all_inlinks.csv",
    "semantically_similar.csv",
    "gsc_pages.csv",
    "ga4_landing_pages.csv",
    "navigation_transitions.csv",
    "business_metadata.csv",
    "crux_metrics.csv",
    "html_manifest.json",
)


def test_junior_manual_md_and_html_stay_synchronized():
    assert MD_PATH.exists() and HTML_PATH.exists()
    md_text = MD_PATH.read_text(encoding="utf-8")
    html_text = HTML_PATH.read_text(encoding="utf-8")

    # 1. Mesmo código documental e mesma versão do manual
    assert "DOC-ARCH-MAN-001" in md_text
    assert "DOC-ARCH-MAN-001" in html_text

    md_ver = re.search(r"\*\*Versão do Manual\*\*\s*\|\s*`(\d+\.\d+\.\d+)`", md_text)
    html_ver = re.search(r"<th>Versão do Manual</th><td><code>(\d+\.\d+\.\d+)</code>", html_text)
    assert md_ver is not None and html_ver is not None
    assert md_ver.group(1) == html_ver.group(1), (
        f"Versão dessincronizada entre MD ({md_ver.group(1)}) e HTML ({html_ver.group(1)})."
    )

    # 2. Mesma lista de 9 arquivos de entrada da Lista de Checagem Rápida
    for fname in REQUIRED_INPUT_FILES:
        assert fname in md_text, f"{fname} ausente no MANUAL_EXECUCAO_JUNIOR.md"
        assert fname in html_text, f"{fname} ausente no MANUAL_EXECUCAO_JUNIOR.html"

    # 3. Mesmo caminho padrão de alocação de clientes (subpasta Arquitetura)
    assert "Neil Patel\\Clientes" in md_text
    assert "Neil Patel\\Clientes" in html_text
    assert "\\Arquitetura\\" in md_text
    assert "\\Arquitetura\\" in html_text
