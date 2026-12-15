"""Ingestor multi-fonte de fluxo de navegação (com ou sem BigQuery) e cruzamento Grafo x Fluxo.

Suporta 3 fontes no mesmo contrato (`NavigationTransitionRecord`):
1. `ga4_referrer_report`: Export padrão do GA4 (Page referrer -> Page path), SEM precisar de BigQuery.
2. `bigquery_events`: Export SQL de `events_*` (sessão + LEAD(page_location)).
3. `gtm_internal_clicks`: Eventos de clique interno via GTM (`source_url`, `target_url`).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from collections import defaultdict
import io
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import pandas as pd
from pydantic import BaseModel

from archdecision.schemas import LinkEdgeRecord, PageRecord

TransitionSource = Literal["ga4_referrer_report", "bigquery_events", "gtm_internal_clicks"]
EDITORIAL_ZONES = {"content", "main", "article", "editorial"}


class NavigationTransitionRecord(BaseModel):
    source_url: str
    target_url: str
    source_type: TransitionSource = "ga4_referrer_report"
    transitions_count: int = 0
    transition_rate: float = 0.0
    downstream_key_events: int = 0
    target_bounce_rate: float = 0.0


def _normalize_internal_url(raw: str, site_domain: str) -> str | None:
    val = (raw or "").strip()
    if not val:
        return None
    if val.startswith("/"):
        path = val.split("?")[0].split("#")[0].rstrip("/") or "/"
        return f"https://{site_domain}{path}"
    parsed = urlparse(val)
    host = (parsed.netloc or "").lower()
    if not host:
        return None
    # Aceita apenas transições internas do mesmo domínio (com ou sem www.)
    clean_host = host.removeprefix("www.")
    clean_domain = site_domain.lower().removeprefix("www.")
    if clean_host != clean_domain:
        return None
    path = (parsed.path or "/").rstrip("/") or "/"
    return f"https://{site_domain}{path}"


def _pick_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    lower_map = {c.strip().lower(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


def _strip_ga4_preamble(path: Path) -> str:
    """Remove linhas de metadados iniciadas por `#` que o GA4 UI insere no topo do CSV."""
    raw_text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = raw_text.splitlines()
    start_idx = 0
    while start_idx < len(lines) and (not lines[start_idx].strip() or lines[start_idx].lstrip().startswith("#")):
        start_idx += 1
    return "\n".join(lines[start_idx:])


def _parse_float(raw: Any, default: float = 0.0) -> float:
    text = str(raw or "").strip()
    if not text:
        return default
    is_pct = text.endswith("%")
    if is_pct:
        text = text[:-1].strip()
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    elif "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        val = float(text)
    except ValueError:
        return default
    return val / 100.0 if is_pct else val


def ingest_navigation_transitions(
    csv_path: str | Path,
    site_domain: str,
    source_type: TransitionSource | None = None,
) -> list[NavigationTransitionRecord]:
    """Lê CSV de fluxo de navegação (GA4 Referrer padrão, BigQuery ou GTM) normalizando URLs."""
    path = Path(csv_path)
    if not path.exists():
        return []

    cleaned_csv = _strip_ga4_preamble(path)
    if not cleaned_csv.strip():
        return []
    df = pd.read_csv(io.StringIO(cleaned_csv), sep=None, engine="python").fillna("")
    c_src = _pick_col(df, ["source_url", "from_url", "pageReferrer", "Page referrer", "Referenciador da página", "Origem da página"])
    c_tgt = _pick_col(df, ["target_url", "to_url", "pagePath", "Page path", "Page path and screen class", "Caminho da página e classe da tela", "Caminho da página"])
    c_cnt = _pick_col(df, ["transitions_count", "transitions", "screenPageViews", "Views", "Visualizações", "event_count", "sessions"])
    c_rate = _pick_col(df, ["transition_rate"])
    c_ke = _pick_col(df, ["downstream_key_events", "key_events", "Key events", "Eventos principais", "Eventos-chave", "conversions"])
    c_br = _pick_col(df, ["target_bounce_rate", "bounce_rate", "Bounce rate", "Taxa de rejeição"])
    c_stype = _pick_col(df, ["source_type"])

    if not c_src or not c_tgt:
        raise ValueError(
            "CSV de transições precisa conter colunas de origem (`pageReferrer` / `source_url`) e destino (`pagePath` / `target_url`)."
        )

    # Soma visualizações por origem para estimar transition_rate quando não vier pré-calculada
    totals_by_src: dict[str, int] = defaultdict(int)
    aggregated: dict[tuple[str, str], dict[str, Any]] = {}

    for rec in df.to_dict(orient="records"):
        src = _normalize_internal_url(str(rec[c_src]), site_domain)
        tgt = _normalize_internal_url(str(rec[c_tgt]), site_domain)
        if not src or not tgt or src == tgt:
            continue
        cnt = int(_parse_float(rec[c_cnt])) if c_cnt else 0
        ke = int(_parse_float(rec[c_ke])) if c_ke else 0
        br = _parse_float(rec[c_br]) if c_br else 0.0
        rate = _parse_float(rec[c_rate], default=-1.0) if c_rate and str(rec[c_rate]).strip() != "" else -1.0
        detected_type = str(rec[c_stype]).strip() if c_stype and str(rec[c_stype]).strip() else (source_type or "ga4_referrer_report")

        totals_by_src[src] += cnt
        key = (src, tgt)
        if key not in aggregated:
            aggregated[key] = {
                "source_type": detected_type,
                "transitions_count": cnt,
                "transition_rate": rate,
                "downstream_key_events": ke,
                "target_bounce_rate": br,
            }
        else:
            aggregated[key]["transitions_count"] += cnt
            aggregated[key]["downstream_key_events"] += ke

    records: list[NavigationTransitionRecord] = []
    for (src, tgt), vals in aggregated.items():
        tot = totals_by_src[src] or 1
        rate = vals["transition_rate"] if vals["transition_rate"] >= 0.0 else round(vals["transitions_count"] / tot, 4)
        stype: TransitionSource = (
            vals["source_type"]
            if vals["source_type"] in {"ga4_referrer_report", "bigquery_events", "gtm_internal_clicks"}
            else "ga4_referrer_report"
        )
        records.append(
            NavigationTransitionRecord(
                source_url=src,
                target_url=tgt,
                source_type=stype,
                transitions_count=vals["transitions_count"],
                transition_rate=rate,
                downstream_key_events=vals["downstream_key_events"],
                target_bounce_rate=round(vals["target_bounce_rate"], 4),
            )
        )
    records.sort(key=lambda r: r.transitions_count, reverse=True)
    return records


def cross_check_offered_vs_observed_paths(
    pages: list[PageRecord],
    edges: list[LinkEdgeRecord],
    transitions: list[NavigationTransitionRecord],
    site_domain: str,
) -> dict[str, Any]:
    """Cruza o grafo oferecido (Screaming Frog) x fluxo observado (GA4/BigQuery)."""
    if not transitions:
        return {
            "available": False,
            "evidence_source": "none",
            "transitions_count": 0,
            "findings": [],
        }

    editorial_edges: set[tuple[str, str]] = set()
    global_edges: set[tuple[str, str]] = set()
    for e in edges:
        src = _normalize_internal_url(e.source_url, site_domain)
        tgt = _normalize_internal_url(e.target_url, site_domain)
        if not src or not tgt or src == tgt:
            continue
        if e.dom_zone.lower() in EDITORIAL_ZONES:
            editorial_edges.add((src, tgt))
        else:
            global_edges.add((src, tgt))

    trans_map = {(t.source_url, t.target_url): t for t in transitions}
    findings: list[dict[str, Any]] = []

    # 1) Links editoriais oferecidos no HTML que quase ninguém clica (offered_but_unclicked)
    for src, tgt in sorted(editorial_edges):
        tr = trans_map.get((src, tgt))
        if tr is None or (tr.transitions_count <= 2 or tr.transition_rate < 0.015):
            findings.append(
                {
                    "source_url": src,
                    "target_url": tgt,
                    "diagnosis": "offered_but_unclicked",
                    "transitions_count": tr.transitions_count if tr else 0,
                    "transition_rate": tr.transition_rate if tr else 0.0,
                    "action": "Link editorial existe no HTML, mas tem baixíssima adesão; revisar posição, contexto ou âncora.",
                }
            )
        elif tr.target_bounce_rate >= 0.65 and tr.downstream_key_events == 0:
            findings.append(
                {
                    "source_url": src,
                    "target_url": tgt,
                    "diagnosis": "clicked_but_dead_end",
                    "transitions_count": tr.transitions_count,
                    "transition_rate": tr.transition_rate,
                    "action": "Usuários clicam na transição, mas abandonam no destino sem avançar; fortalecer provas/CTA no destino.",
                }
            )
        else:
            findings.append(
                {
                    "source_url": src,
                    "target_url": tgt,
                    "diagnosis": "healthy_transition",
                    "transitions_count": tr.transitions_count,
                    "transition_rate": tr.transition_rate,
                    "action": "Caminho editorial ativo e com bom engajamento.",
                }
            )

    # 2) Transições fortes observadas no GA4 que só existem no menu/footer (sem link contextual editorial)
    for (src, tgt), tr in trans_map.items():
        if (src, tgt) not in editorial_edges and (src, tgt) in global_edges and tr.transitions_count >= 15:
            findings.append(
                {
                    "source_url": src,
                    "target_url": tgt,
                    "diagnosis": "nav_only_high_demand",
                    "transitions_count": tr.transitions_count,
                    "transition_rate": tr.transition_rate,
                    "action": "Usuários buscam esse próximo passo pelo menu/footer; criar link contextual no corpo do texto.",
                }
            )

    counts = defaultdict(int)
    for f in findings:
        counts[f["diagnosis"]] += 1

    return {
        "available": True,
        "evidence_source": transitions[0].source_type,
        "transitions_count": len(transitions),
        "summary_counts": dict(counts),
        "findings": findings[:50],
        "limitation_note": (
            "Dados oriundos de GA4 padrão (pageReferrer -> pagePath) representam transições entre URLs, "
            "não cliques por bloco DOM; usar GTM ou BigQuery quando precisar distinguir cliques no parágrafo vs menu."
            if transitions[0].source_type == "ga4_referrer_report"
            else "Transições reconstruídas em nível de sessão/clique."
        ),
    }
