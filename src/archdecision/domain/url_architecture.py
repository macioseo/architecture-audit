"""Auditor puro de Arquitetura de URLs, Faceted Navigation e Cadeias de Redirecionamento.

Não depende de I/O nem bibliotecas externas (camada `domain/`).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlparse

if TYPE_CHECKING:
    from archdecision.schemas import BehavioralRecord, LinkEdgeRecord, PageRecord

TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid", "msclkid"}


def _norm_path(url: str) -> str:
    return (urlparse(url).path or "/").rstrip("/") or "/"


def audit_url_architecture_and_facets(
    pages: list[PageRecord],
    edges: list[LinkEdgeRecord],
    behavior: list[BehavioralRecord] | None = None,
) -> dict[str, Any]:
    """Audita higiene de URLs, explosão de facetas, crawl waste e cadeias/links para 3xx/4xx."""
    beh_by_url = {b.landing_url: b for b in (behavior or [])}
    page_by_url = {p.url: p for p in pages}

    trailing_slash_variants: dict[str, set[str]] = defaultdict(set)
    uppercase_urls: list[str] = []
    tracking_param_urls: list[str] = []
    parameterized_urls: list[dict[str, Any]] = []
    facet_indexable_waste: list[dict[str, Any]] = []
    deep_path_urls: list[dict[str, Any]] = []
    param_counts: Counter[str] = Counter()

    for p in pages:
        parsed = urlparse(p.url)
        path = parsed.path or "/"
        trailing_slash_variants[_norm_path(p.url)].add(path)

        if any(ch.isupper() for ch in path):
            uppercase_urls.append(p.url)

        segments = [seg for seg in path.split("/") if seg]
        if len(segments) >= 4:
            deep_path_urls.append({"url": p.url, "path_depth": len(segments)})

        qs = parse_qs(parsed.query, keep_blank_values=True)
        if qs:
            keys = sorted(qs.keys())
            for k in keys:
                param_counts[k] += 1
            if any(k.lower() in TRACKING_PARAMS for k in keys):
                tracking_param_urls.append(p.url)
            parameterized_urls.append(
                {
                    "url": p.url,
                    "params": keys,
                    "indexable": p.indexable,
                    "http_status": p.http_status,
                }
            )

        # Risco de Faceted Navigation: faceta indexável (ou parametrizada indexável) sem demanda no GSC
        is_facet_like = p.presentation_role == "facet" or p.page_role == "facet" or bool(qs)
        if is_facet_like and p.indexable and p.http_status == 200:
            beh = beh_by_url.get(p.url)
            clicks = beh.gsc_clicks if beh else 0
            impr = beh.gsc_impressions if beh else 0
            if impr < 10 and clicks == 0:
                facet_indexable_waste.append(
                    {
                        "url": p.url,
                        "params": sorted(qs.keys()),
                        "gsc_impressions": impr,
                        "recommendation": "Avaliar noindex/canonical para o hub pai; faceta indexável sem demanda gera crawl waste.",
                    }
                )

    slash_inconsistencies = [
        {"normalized_path": k, "variants": sorted(v)}
        for k, v in trailing_slash_variants.items()
        if len(v) > 1
    ]

    # Detecta links internos apontando para destinos 3xx ou 4xx/5xx (sinal de cadeia/desperdício)
    redirect_or_broken_inlinks: list[dict[str, Any]] = []
    for e in edges:
        tgt = page_by_url.get(e.target_url)
        if tgt and tgt.http_status != 200:
            redirect_or_broken_inlinks.append(
                {
                    "source_url": e.source_url,
                    "target_url": e.target_url,
                    "dom_zone": e.dom_zone,
                    "target_http_status": tgt.http_status,
                    "anchor": e.anchor_text,
                }
            )

    # Detecta cadeias/loops de redirecionamento quando páginas 3xx apontam via canonical/redirect para outra 3xx
    redirect_chains: list[dict[str, Any]] = []
    for p in pages:
        if 300 <= p.http_status < 400 and p.canonical_url and p.canonical_url != p.url:
            hop = page_by_url.get(p.canonical_url)
            if hop and 300 <= hop.http_status < 400:
                redirect_chains.append(
                    {
                        "start_url": p.url,
                        "hop_url": hop.url,
                        "hop_status": hop.http_status,
                        "issue": "Cadeia de redirecionamento (>= 2 saltos).",
                    }
                )

    return {
        "total_urls_audited": len(pages),
        "uppercase_urls_count": len(uppercase_urls),
        "uppercase_urls": uppercase_urls[:20],
        "trailing_slash_inconsistencies": slash_inconsistencies[:20],
        "tracking_param_urls": tracking_param_urls[:20],
        "parameterized_urls_count": len(parameterized_urls),
        "top_query_parameters": dict(param_counts.most_common(10)),
        "facet_indexable_waste_count": len(facet_indexable_waste),
        "facet_indexable_waste": facet_indexable_waste[:20],
        "deep_path_urls_count": len(deep_path_urls),
        "redirect_or_broken_inlinks_count": len(redirect_or_broken_inlinks),
        "redirect_or_broken_inlinks": redirect_or_broken_inlinks[:30],
        "redirect_chains_count": len(redirect_chains),
        "redirect_chains": redirect_chains[:20],
    }
