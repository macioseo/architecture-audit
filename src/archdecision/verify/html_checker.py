"""Verificador pós-publicação no HTML renderizado (local snapshot ou URL ao vivo).

Confirma se uma intervenção aprovada realmente existe na página, na seção editorial esperada,
com âncora descritiva compatível e link rastreável (<a href> sem nofollow indevido).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx

from archdecision.domain.security import validate_safe_public_url
from archdecision.ingest.sections import extract_sections_from_html, normalize_text
from archdecision.retrieval.lexical import fold_pt

MAX_LIVE_HTML_BYTES = 5 * 1024 * 1024  # 5 MB ceiling (docs/SECURITY_REVIEW.md)


def _normalize_url(u: str) -> str:
    return (u or "").strip().split("#")[0].rstrip("/").lower()


def verify_intervention_in_html(
    intervention: dict[str, Any],
    html_content: str | None = None,
    html_file_path: str | Path | None = None,
    fetch_live: bool = False,
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """Verifica se o link da intervenção está publicado no HTML da página de origem."""
    source_url = intervention["source_url"]
    expected_target = _normalize_url(intervention["target_url"])
    expected_anchor = fold_pt(intervention.get("suggested_anchor", ""))
    expected_heading = fold_pt(intervention.get("heading_path", ""))
    expected_leaf_heading = expected_heading.split(" > ")[-1].strip() if expected_heading else ""
    expected_section_uid = intervention.get("section_uid", "")

    source_status: int | None = 200
    target_status: int | None = None

    if html_content is None and html_file_path is not None:
        html_content = Path(html_file_path).read_text(encoding="utf-8")
    elif html_content is None and fetch_live:
        validate_safe_public_url(source_url, resolve_dns=True)
        validate_safe_public_url(intervention["target_url"], resolve_dns=True)
        with httpx.Client(follow_redirects=False, timeout=timeout_s) as client:
            resp = client.get(source_url)
            source_status = resp.status_code
            if len(resp.content) > MAX_LIVE_HTML_BYTES:
                raise ValueError(f"Resposta HTML excede o limite de segurança ({MAX_LIVE_HTML_BYTES} bytes).")
            html_content = resp.text if resp.status_code == 200 else ""
            try:
                t_resp = client.head(intervention["target_url"])
                target_status = t_resp.status_code
            except Exception:
                target_status = None

    if not html_content:
        return {
            "source_http_status": source_status,
            "link_found_in_page": False,
            "link_found_in_section": False,
            "anchor_matched": False,
            "found_anchor": "",
            "target_http_status": target_status,
            "passed": False,
            "details": {"error": "HTML da página de origem vazio ou indisponível."},
        }

    _, _, sections, edges = extract_sections_from_html(
        snapshot_id="verify_check", url=source_url, html=html_content
    )

    # 1) Verifica se o link existe em qualquer ponto editorial da página
    editorial_matches = [
        e for e in edges
        if e.dom_zone.lower() == "content" and _normalize_url(urljoin(source_url, e.target_url)) == expected_target
    ]
    link_found_in_page = len(editorial_matches) > 0

    # 2) Verifica se o link existe na seção alvo (por section_uid, heading_path ou heading folha H2/H3)
    link_found_in_section = False
    found_anchor = editorial_matches[0].anchor_text if editorial_matches else ""
    matched_section_uid = ""
    for sec in sections:
        sec_h_folded = fold_pt(sec.heading_path)
        same_sec = (
            (sec.section_uid == expected_section_uid)
            or (expected_heading and expected_heading in sec_h_folded)
            or (expected_leaf_heading and len(expected_leaf_heading) >= 6 and expected_leaf_heading in sec_h_folded)
        )
        if not same_sec:
            continue
        for lnk in sec.existing_links:
            if _normalize_url(lnk.get("target_url", "")) == expected_target:
                link_found_in_section = True
                found_anchor = lnk.get("anchor", "")
                matched_section_uid = sec.section_uid
                break

    # 3) Validação flexível de âncora (exata ou alta sobreposição lexical para permitir ajuste editorial natural)
    found_folded = fold_pt(normalize_text(found_anchor))
    anchor_matched = False
    if found_folded and expected_anchor:
        if expected_anchor in found_folded or found_folded in expected_anchor:
            anchor_matched = True
        else:
            exp_tokens = {t for t in expected_anchor.split() if len(t) >= 3}
            fnd_tokens = {t for t in found_folded.split() if len(t) >= 3}
            if exp_tokens and (len(exp_tokens & fnd_tokens) / len(exp_tokens)) >= 0.5:
                anchor_matched = True
    elif link_found_in_section and found_folded:
        anchor_matched = True

    # 4) Se era correção de link errado, confirma que o link antigo não permanece na mesma seção
    old_target = intervention.get("current_target_url")
    old_link_still_present = False
    if old_target:
        old_norm = _normalize_url(old_target)
        for sec in sections:
            sec_h_folded = fold_pt(sec.heading_path)
            matches_h = (
                (expected_heading and expected_heading in sec_h_folded)
                or (expected_leaf_heading and len(expected_leaf_heading) >= 6 and expected_leaf_heading in sec_h_folded)
            )
            if not matches_h:
                continue
            if any(_normalize_url(lnk.get("target_url", "")) == old_norm for lnk in sec.existing_links):
                old_link_still_present = True

    passed = (
        (source_status == 200 or source_status is None)
        and link_found_in_section
        and anchor_matched
        and not old_link_still_present
        and (target_status is None or target_status == 200)
    )

    return {
        "source_http_status": source_status,
        "link_found_in_page": link_found_in_page,
        "link_found_in_section": link_found_in_section,
        "anchor_matched": anchor_matched,
        "found_anchor": found_anchor,
        "target_http_status": target_status,
        "passed": passed,
        "details": {
            "matched_section_uid": matched_section_uid,
            "old_link_still_present": old_link_still_present,
            "expected_anchor": intervention.get("suggested_anchor", ""),
        },
    }
