"""Testes da Etapa F (v0.6.0): Render Diff JS vs HTML, Ergonomia (Lei de Fitts), ARIA e CrUX CWV.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from archdecision.adapters.browser_ux_audit import (
    compute_render_diff,
    evaluate_fitts_and_aria_elements,
    sample_url_with_playwright,
)
from archdecision.adapters.crux_client import classify_cwv_status, fetch_crux_record
from archdecision.cli import run_seed_pilot


def test_render_diff_detects_high_js_dependency_and_js_only_links():
    raw_html = "<html><body><div id='app'>Carregando...</div></body></html>"
    rendered_html = (
        "<html><body><main><h1>Título via JS</h1><p>"
        + ("conteúdo completo renderizado apenas no cliente " * 30)
        + "</p>"
        + "".join(f"<a href='/p/{i}'>Link {i}</a>" for i in range(12))
        + "</main></body></html>"
    )

    diff = compute_render_diff("https://site.com/app", raw_html, rendered_html)
    assert diff["js_dependency_risk"] == "high"
    assert diff["js_only_links_count"] == 12
    assert "Título via JS" in diff["js_only_headings"]
    assert diff["js_added_words_ratio"] > 0.9


def test_fitts_and_aria_audit_flags_undersized_targets_and_keyboard_traps():
    elements = [
        {"tag": "a", "label": "Menu pequeno", "width": 18, "height": 18, "is_primary_cta": False},
        {"tag": "button", "label": "CTA baixo", "width": 120, "height": 34, "is_primary_cta": True},
        {"tag": "div", "role": "button", "label": "Sem tabindex", "width": 120, "height": 44},
        {"tag": "button", "label": "CTA acessível", "width": 140, "height": 48, "is_primary_cta": True},
    ]
    res = evaluate_fitts_and_aria_elements(
        elements,
        axe_violations=[{"id": "color-contrast", "impact": "serious"}],
    )
    assert res["undersized_wcag_24px_count"] == 1
    assert res["undersized_fitts_44px_count"] == 1
    assert res["keyboard_inaccessible_count"] == 1
    assert res["axe_violations_count"] == 1


def test_crux_cwv_classification_and_ssrf_guard():
    good = classify_cwv_status(2100, 150, 0.05)
    assert good["overall_cwv"] == "good"

    needs = classify_cwv_status(3100, 180, 0.08)
    assert needs["overall_cwv"] == "needs_improvement"

    poor = classify_cwv_status(4500, 220, 0.30)
    assert poor["overall_cwv"] == "poor"
    assert poor["lcp_status"] == "poor"
    assert poor["cls_status"] == "poor"

    with pytest.raises(ValueError):
        fetch_crux_record("http://127.0.0.1/admin", api_key="fake-key")
    with pytest.raises(ValueError):
        sample_url_with_playwright("http://169.254.169.254/latest/meta-data/")


def test_pilot_architecture_map_includes_template_ux_and_crux(tmp_path: Path):
    res = run_seed_pilot(tmp_path, snapshot_id="pilot_v6")
    arch_map = json.loads(Path(res["audit_artifacts"]["architecture_map_json"]).read_text(encoding="utf-8"))

    ux = arch_map["template_render_and_ux"]
    assert ux["available"] is True
    assert ux["templates_audited"] == 2
    assert ux["high_js_dependency_count"] == 1
    assert ux["total_fitts_or_wcag_target_issues"] >= 1
    assert ux["total_axe_violations"] >= 1

    crux = arch_map["crux_core_web_vitals"]
    assert crux["available"] is True
    assert crux["urls_with_crux"] == 3
    assert crux["poor_cwv_count"] == 1
    assert crux["needs_improvement_count"] == 1
