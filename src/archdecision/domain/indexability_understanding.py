"""Auditor puro de Indexabilidade (= Entendimento pela Máquina) e URLs de Valor (Money Pages).

Implementa ADR-0005 e a diretriz global `profile/standards/seo-indexability-consensus.md`:
- Avalia se as URLs de valor/dinheiro declaradas para a auditoria recebem peso arquitetural
  igual ou superior à própria Home (distância em cliques + concentração de links internos).
- Sinaliza Money Pages enterradas (click_depth >= 3), sub-linkadas frente a páginas secundárias
  ou com impedimentos técnicos.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

if TYPE_CHECKING:
    from archdecision.schemas import LinkEdgeRecord, PageRecord

EDITORIAL_ZONES = {"content", "main", "article", "editorial"}
SECONDARY_ROLES = {"glossary", "guide", "support"}


def _norm_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}"


def audit_money_pages_priority(
    pages: list[PageRecord],
    edges: list[LinkEdgeRecord],
    money_page_urls: list[str] | None = None,
    home_url: str | None = None,
) -> dict[str, Any]:
    """Audita o peso arquitetural das URLs de valor (Money Pages) em comparação com a Home e páginas secundárias."""
    page_by_norm = {_norm_url(p.url): p for p in pages}

    # Se o usuário não passou lista explícita, inferimos candidatas comerciais como sugestão inicial
    # (mantendo flag explicit_declaration=False para lembrar de declarar na abertura da auditoria).
    explicit_declaration = bool(money_page_urls)
    if money_page_urls:
        target_norms = list(dict.fromkeys(_norm_url(u) for u in money_page_urls if u.strip()))
    else:
        target_norms = [
            _norm_url(p.url)
            for p in pages
            if p.http_status == 200
            and p.indexable
            and p.page_role in {"service", "pricing", "topic_hub"}
        ]

    editorial_in: dict[str, int] = defaultdict(int)
    total_in: dict[str, int] = defaultdict(int)
    for e in edges:
        src_n = _norm_url(e.source_url)
        tgt_n = _norm_url(e.target_url)
        if src_n == tgt_n:
            continue
        total_in[tgt_n] += 1
        if e.dom_zone.lower() in EDITORIAL_ZONES:
            editorial_in[tgt_n] += 1

    # Referência da Home (ou maior concentração de inlinks do site quando a Home não está no recorte)
    home_norm = _norm_url(home_url) if home_url else ""
    if not home_norm:
        home_candidates = [u for u in page_by_norm if urlparse(u).path in {"", "/"}]
        home_norm = home_candidates[0] if home_candidates else ""

    home_total_inlinks = total_in.get(home_norm, 0) if home_norm else max(total_in.values(), default=0)
    home_editorial_inlinks = editorial_in.get(home_norm, 0) if home_norm else max(editorial_in.values(), default=0)

    # Mediana/máximo de inlinks editoriais em páginas secundárias (para detectar inversão de prioridade)
    secondary_editorial_vals = [
        editorial_in.get(_norm_url(p.url), 0)
        for p in pages
        if p.http_status == 200
        and _norm_url(p.url) not in set(target_norms)
        and p.page_role in SECONDARY_ROLES
    ]
    max_secondary_editorial = max(secondary_editorial_vals, default=0)
    avg_secondary_total = (
        round(
            sum(
                total_in.get(_norm_url(p.url), 0)
                for p in pages
                if p.http_status == 200 and _norm_url(p.url) not in set(target_norms)
            )
            / max(1, sum(1 for p in pages if p.http_status == 200 and _norm_url(p.url) not in set(target_norms))),
            2,
        )
    )

    items: list[dict[str, Any]] = []
    for norm_u in target_norms:
        p = page_by_norm.get(norm_u)
        if p is None:
            items.append(
                {
                    "url": norm_u,
                    "found_in_crawl": False,
                    "status": "critical_missing_from_crawl",
                    "issues": ["URL de valor declarada não foi encontrada no crawl atual."],
                }
            )
            continue

        ed_in = editorial_in.get(norm_u, 0)
        tot_in = total_in.get(norm_u, 0)
        ratio_to_home = round(tot_in / max(1, home_total_inlinks), 4) if home_total_inlinks > 0 else 0.0

        issues: list[str] = []
        if p.http_status != 200 or not p.indexable:
            issues.append(f"Impedimento técnico em URL de valor (HTTP {p.http_status}, indexable={p.indexable}).")
        if p.click_depth >= 3:
            issues.append(
                f"URL de valor distante da Home (click_depth={p.click_depth}); aproximar para profundidade 1–2."
            )
        if ed_in == 0:
            issues.append(
                "Zero links internos editoriais apontando para esta URL de valor (depende apenas de menu/footer ou está isolada)."
            )
        elif ed_in < max_secondary_editorial:
            issues.append(
                f"Recebe menos links editoriais ({ed_in}) do que páginas secundárias do site (máx={max_secondary_editorial})."
            )
        if home_total_inlinks > 0 and tot_in < home_total_inlinks:
            issues.append(
                f"Concentração total de links internos ({tot_in}) abaixo da referência da Home/topo ({home_total_inlinks})."
            )

        verdict = "aligned_with_home_or_above" if not issues else (
            "critical_priority_gap" if (p.http_status != 200 or not p.indexable or p.click_depth >= 3 or ed_in == 0)
            else "needs_stronger_internal_authority"
        )

        items.append(
            {
                "url": p.url,
                "document_id": p.document_id,
                "found_in_crawl": True,
                "page_role": p.page_role,
                "click_depth": p.click_depth,
                "editorial_inlinks": ed_in,
                "total_inlinks": tot_in,
                "inlinks_ratio_to_home_benchmark": ratio_to_home,
                "verdict": verdict,
                "issues": issues,
            }
        )

    return {
        "explicit_money_pages_declared": explicit_declaration,
        "money_pages_count": len(items),
        "home_benchmark_url": home_norm or "(topo do grafo)",
        "home_benchmark_total_inlinks": home_total_inlinks,
        "home_benchmark_editorial_inlinks": home_editorial_inlinks,
        "avg_secondary_total_inlinks": avg_secondary_total,
        "critical_gaps_count": sum(1 for i in items if str(i.get("verdict", i.get("status", ""))).startswith("critical")),
        "items": items,
    }
