"""Junção disciplinada de GSC + GA4 estritamente no grão (landing_url, período).

Regra inviolável: nunca atribui consulta agregada do GSC a uma sessão individual do GA4.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from archdecision.schemas import BehavioralRecord


def join_gsc_ga4_at_url_period(
    site_domain: str,
    gsc_csv_path: str | Path | None,
    ga4_csv_path: str | Path | None,
    period_start: str,
    period_end: str,
) -> list[BehavioralRecord]:
    gsc_map: dict[str, dict] = {}
    if gsc_csv_path and Path(gsc_csv_path).exists():
        gdf = pd.read_csv(gsc_csv_path, encoding="utf-8-sig")
        for rec in gdf.fillna("").to_dict(orient="records"):
            url = str(rec.get("landing_url") or rec.get("page") or rec.get("URL") or "").strip()
            if not url:
                continue
            raw_q = str(rec.get("top_queries", ""))
            queries = [q.strip() for q in raw_q.split("|") if q.strip()]
            gsc_map[url] = {
                "gsc_impressions": int(float(rec.get("impressions", 0) or 0)),
                "gsc_clicks": int(float(rec.get("clicks", 0) or 0)),
                "gsc_avg_position": float(rec.get("avg_position", 0.0) or 0.0),
                "top_queries": queries,
            }

    ga4_map: dict[str, dict] = {}
    if ga4_csv_path and Path(ga4_csv_path).exists():
        adf = pd.read_csv(ga4_csv_path, encoding="utf-8-sig")
        for rec in adf.fillna("").to_dict(orient="records"):
            url = str(rec.get("landing_url") or rec.get("landingPagePlusQueryString") or "").strip()
            if not url:
                continue
            ga4_map[url] = {
                "ga4_sessions": int(float(rec.get("sessions", 0) or 0)),
                "ga4_engaged_sessions": int(float(rec.get("engaged_sessions", 0) or 0)),
                "ga4_key_events": int(float(rec.get("key_events", 0) or 0)),
                "internal_link_clicks": int(float(rec.get("internal_link_clicks", 0) or 0)),
                "bounce_rate": float(rec.get("bounce_rate", 0.0) or 0.0),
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
