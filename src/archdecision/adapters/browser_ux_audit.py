"""Auditoria de Dependência de JavaScript (Render Diff), ARIA/WCAG e Ergonomia (Lei de Fitts).

Projetado para operar por amostragem de template:
- Funciona de forma 100% determinística sobre pares `(raw_html, rendered_html)` vindos de Playwright
  ou de exports duplos do Screaming Frog (Static vs Rendered).
- Opcionalmente executa Playwright (Chromium headless) + coleta bounding boxes de alvos táteis
  e violações ARIA/axe-core, sempre protegido pela guarda anti-SSRF.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from archdecision.domain.security import validate_safe_public_url
from archdecision.ingest.sections import normalize_text


def _extract_surface_stats(html: str) -> dict[str, Any]:
    soup = BeautifulSoup(html or "", "lxml")
    for t in soup.find_all(["script", "style", "noscript"]):
        t.decompose()
    text = normalize_text(soup.get_text(" "))
    words = len(text.split()) if text else 0
    links = {
        str(a.get("href") or "").strip()
        for a in soup.find_all("a", href=True)
        if str(a.get("href") or "").strip() and not str(a.get("href") or "").strip().startswith(("#", "javascript:"))
    }
    headings = [normalize_text(h.get_text(" ")) for h in soup.find_all(["h1", "h2", "h3"])]
    title = normalize_text(soup.title.get_text(" ")) if soup.title else ""
    return {"words": words, "links": links, "headings": headings, "title": title}


def compute_render_diff(url: str, raw_html: str, rendered_html: str) -> dict[str, Any]:
    """Compara HTML inicial (sem JS) vs DOM renderizado para medir dependência de JavaScript."""
    raw = _extract_surface_stats(raw_html)
    ren = _extract_surface_stats(rendered_html)

    raw_words = raw["words"]
    ren_words = ren["words"]
    added_words = max(0, ren_words - raw_words)
    word_js_ratio = round(added_words / max(1, ren_words), 4) if ren_words > 0 else 0.0

    js_only_links = sorted(ren["links"] - raw["links"])
    js_only_headings = [h for h in ren["headings"] if h not in raw["headings"]]

    if (raw_words < 40 and ren_words >= 120) or word_js_ratio >= 0.60 or len(js_only_links) >= 10:
        js_risk = "high"
    elif word_js_ratio >= 0.25 or len(js_only_links) >= 3 or bool(js_only_headings):
        js_risk = "medium"
    else:
        js_risk = "low"

    return {
        "url": url,
        "raw_words": raw_words,
        "rendered_words": ren_words,
        "js_added_words_ratio": word_js_ratio,
        "raw_links_count": len(raw["links"]),
        "rendered_links_count": len(ren["links"]),
        "js_only_links_count": len(js_only_links),
        "js_only_links_sample": js_only_links[:10],
        "js_only_headings": js_only_headings[:10],
        "js_dependency_risk": js_risk,
    }


def evaluate_fitts_and_aria_elements(
    interactive_elements: list[dict[str, Any]],
    axe_violations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Avalia alvos interativos pela Lei de Fitts (CHI '08: >=44px primário, >=24px WCAG 2.5.8) e ARIA."""
    undersized_wcag_24: list[dict[str, Any]] = []
    undersized_fitts_44: list[dict[str, Any]] = []
    keyboard_inaccessible: list[dict[str, Any]] = []

    for el in interactive_elements:
        w = float(el.get("width", 0.0) or 0.0)
        h = float(el.get("height", 0.0) or 0.0)
        tag = str(el.get("tag", "")).lower()
        role = str(el.get("role", "")).lower()
        tabindex = el.get("tabindex")
        label = str(el.get("label", "")).strip()[:50]
        is_primary = bool(el.get("is_primary_cta", False)) or tag == "button" or role == "button"

        if w > 0 and h > 0:
            if w < 24 or h < 24:
                undersized_wcag_24.append({"tag": tag, "label": label, "width": w, "height": h})
            elif is_primary and (w < 44 or h < 44):
                undersized_fitts_44.append({"tag": tag, "label": label, "width": w, "height": h})

        # Elementos clicáveis não nativos (div/span com onclick ou role=button) sem foco por teclado
        if tag in {"div", "span", "li"} and (tabindex is None or int(tabindex) < 0):
            keyboard_inaccessible.append({"tag": tag, "role": role, "label": label})

    return {
        "interactive_checked": len(interactive_elements),
        "undersized_wcag_24px_count": len(undersized_wcag_24),
        "undersized_fitts_44px_count": len(undersized_fitts_44),
        "keyboard_inaccessible_count": len(keyboard_inaccessible),
        "axe_violations_count": len(axe_violations or []),
        "samples": {
            "undersized_wcag_24px": undersized_wcag_24[:10],
            "undersized_fitts_44px": undersized_fitts_44[:10],
            "keyboard_inaccessible": keyboard_inaccessible[:10],
            "axe_violations": (axe_violations or [])[:10],
        },
    }


def sample_url_with_playwright(url: str, timeout_ms: int = 15000) -> dict[str, Any]:
    """Executa amostragem real via Playwright (Chromium headless) com guarda anti-SSRF."""
    validate_safe_public_url(url, resolve_dns=True)
    try:
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "Playwright não está instalado. Instale `playwright` + `playwright install chromium` para auditoria live por template."
        ) from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            resp = page.goto(url, wait_until="networkidle", timeout=timeout_ms)
            raw_html = resp.text() if resp else ""
            rendered_html = page.content()

            interactive = page.evaluate(
                """() => {
                    const els = Array.from(document.querySelectorAll('a[href], button, [role="button"], [onclick]'));
                    return els.slice(0, 150).map(el => {
                        const r = el.getBoundingClientRect();
                        return {
                            tag: el.tagName.toLowerCase(),
                            role: el.getAttribute('role') || '',
                            tabindex: el.getAttribute('tabindex'),
                            label: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 60),
                            width: Math.round(r.width),
                            height: Math.round(r.height),
                            is_primary_cta: el.tagName === 'BUTTON' || (el.className || '').toLowerCase().includes('cta')
                        };
                    });
                }"""
            )
        finally:
            browser.close()

    diff = compute_render_diff(url, raw_html, rendered_html)
    ux = evaluate_fitts_and_aria_elements(interactive)
    return {"render_diff": diff, "ux_ergonomics": ux}


def audit_template_samples_from_dir(raw_dir: str | Path) -> dict[str, Any]:
    """Lê `template_ux_samples.json` (quando presente em `raw_dir`) para integrar ao Mapa da Arquitetura."""
    sample_path = Path(raw_dir) / "template_ux_samples.json"
    if not sample_path.exists():
        return {"available": False, "templates_audited": 0, "samples": []}

    raw_samples = json.loads(sample_path.read_text(encoding="utf-8"))
    results = []
    for entry in raw_samples:
        diff = compute_render_diff(
            url=entry["url"],
            raw_html=entry.get("raw_html", ""),
            rendered_html=entry.get("rendered_html", ""),
        )
        ux = evaluate_fitts_and_aria_elements(
            interactive_elements=entry.get("interactive_elements", []),
            axe_violations=entry.get("axe_violations", []),
        )
        results.append(
            {
                "template": entry.get("template", "generic"),
                "url": entry["url"],
                "render_diff": diff,
                "ux_ergonomics": ux,
            }
        )

    return {
        "available": True,
        "templates_audited": len(results),
        "high_js_dependency_count": sum(1 for r in results if r["render_diff"]["js_dependency_risk"] == "high"),
        "total_fitts_or_wcag_target_issues": sum(
            r["ux_ergonomics"]["undersized_wcag_24px_count"] + r["ux_ergonomics"]["undersized_fitts_44px_count"]
            for r in results
        ),
        "total_axe_violations": sum(r["ux_ergonomics"]["axe_violations_count"] for r in results),
        "samples": results,
    }
