"""Junção disciplinada de GSC + GA4 estritamente no grão (landing_url, período).

Regra inviolável: nunca atribui consulta agregada do GSC a uma sessão individual do GA4.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd

from archdecision.schemas import BehavioralRecord


def _read_csv_flexible(csv_path: str | Path) -> pd.DataFrame:
    raw_text = Path(csv_path).read_text(encoding="utf-8-sig", errors="replace")
    lines = raw_text.splitlines()
    start_idx = 0
    while start_idx < len(lines) and (not lines[start_idx].strip() or lines[start_idx].lstrip().startswith("#")):
        start_idx += 1
    cleaned = "\n".join(lines[start_idx:])
    if not cleaned.strip():
        return pd.DataFrame()
    return pd.read_csv(io.StringIO(cleaned), sep=None, engine="python").fillna("")


def _pick_val(rec: dict[str, Any], candidates: list[str], default: Any = "") -> Any:
    lower_map = {str(k).strip().lower(): v for k, v in rec.items()}
    for cand in candidates:
        val = lower_map.get(cand.lower())
        if val is not None and str(val).strip() != "":
            return val
    return default


def _parse_num(raw: Any, default: float = 0.0) -> float:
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


def _normalize_url(raw: str, site_domain: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    if val.startswith("/"):
        path = val.split("?")[0].split("#")[0].rstrip("/") or "/"
        return f"https://{site_domain}{path}"
    parsed = urlparse(val)
    if not parsed.netloc:
        return val
    path = (parsed.path or "/").rstrip("/") or "/"
    return f"https://{site_domain}{path}"


def join_gsc_ga4_at_url_period(
    site_domain: str,
    gsc_csv_path: str | Path | None,
    ga4_csv_path: str | Path | None,
    period_start: str,
    period_end: str,
) -> list[BehavioralRecord]:
    gsc_map: dict[str, dict] = {}
    if gsc_csv_path and Path(gsc_csv_path).exists():
        gdf = _read_csv_flexible(gsc_csv_path)
        for rec in gdf.to_dict(orient="records"):
            raw_url = str(_pick_val(rec, ["landing_url", "page", "URL", "Páginas principais", "Página", "Top pages"]))
            url = _normalize_url(raw_url, site_domain)
            if not url:
                continue
            raw_q = str(_pick_val(rec, ["top_queries", "Principais consultas"], ""))
            queries = [q.strip() for q in raw_q.split("|") if q.strip()]
            gsc_map[url] = {
                "gsc_impressions": int(_parse_num(_pick_val(rec, ["impressions", "Impressões"], 0))),
                "gsc_clicks": int(_parse_num(_pick_val(rec, ["clicks", "Cliques"], 0))),
                "gsc_avg_position": _parse_num(_pick_val(rec, ["avg_position", "position", "Posição"], 0.0)),
                "top_queries": queries,
            }

    ga4_map: dict[str, dict] = {}
    if ga4_csv_path and Path(ga4_csv_path).exists():
        adf = _read_csv_flexible(ga4_csv_path)
        for rec in adf.to_dict(orient="records"):
            raw_url = str(
                _pick_val(
                    rec,
                    [
                        "landing_url",
                        "landingPagePlusQueryString",
                        "Página de destino + string de consulta",
                        "Caminho da página e classe da tela",
                        "Page path and screen class",
                    ],
                )
            )
            url = _normalize_url(raw_url, site_domain)
            if not url:
                continue
            ga4_map[url] = {
                "ga4_sessions": int(
                    _parse_num(
                        _pick_val(rec, ["sessions", "Sessões", "Visualizações", "Views", "Usuários ativos"], 0)
                    )
                ),
                "ga4_engaged_sessions": int(
                    _parse_num(_pick_val(rec, ["engaged_sessions", "Sessões engajadas", "Usuários ativos"], 0))
                ),
                "ga4_key_events": int(
                    _parse_num(_pick_val(rec, ["key_events", "Eventos principais", "Eventos-chave"], 0))
                ),
                "internal_link_clicks": int(_parse_num(_pick_val(rec, ["internal_link_clicks"], 0))),
                "bounce_rate": _parse_num(_pick_val(rec, ["bounce_rate", "Taxa de rejeição"], 0.0)),
            }

    all_urls = sorted(set(gsc_map.keys()) | set(ga4_map.keys()))
    records: list[BehavioralRecord] = []
    for url in all_urls:
        g = gsc_map.get(url, {})
        a = ga4_map.get(url, {})
        records.append(
            BehavioralRecord(
                site_domain=site_domain,
                landing_url=url,
                period_start=period_start,
                period_end=period_end,
                grain="landing_url_period",
                gsc_impressions=g.get("gsc_impressions", 0),
                gsc_clicks=g.get("gsc_clicks", 0),
                gsc_avg_position=g.get("gsc_avg_position", 0.0),
                top_queries=g.get("top_queries", []),
                ga4_sessions=a.get("ga4_sessions", 0),
                ga4_engaged_sessions=a.get("ga4_engaged_sessions", 0),
                ga4_key_events=a.get("ga4_key_events", 0),
                internal_link_clicks=a.get("internal_link_clicks", 0),
                bounce_rate=a.get("bounce_rate", 0.0),
            )
        )
    return records
