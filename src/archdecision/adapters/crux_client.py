"""Conector e classificador CrUX (Chrome UX Report — Core Web Vitals reais de 28 dias).

Limiares oficiais (LCP <= 2500ms, INP <= 200ms, CLS <= 0.10):
- Suporta importação local de `crux_metrics.csv` (sem rede/API key)
- E consulta opcional à CrUX API oficial com guarda anti-SSRF.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from archdecision.domain.security import validate_safe_public_url

CRUX_API_ENDPOINT = "https://chromeuxreport.googleapis.com/v1/records:queryRecord"


def classify_cwv_status(
    lcp_ms: float | None,
    inp_ms: float | None,
    cls_val: float | None,
) -> dict[str, str]:
    def _grade(val: float | None, good_max: float, poor_min: float) -> str:
        if val is None:
            return "unknown"
        if val <= good_max:
            return "good"
        if val <= poor_min:
            return "needs_improvement"
        return "poor"

    lcp_s = _grade(lcp_ms, 2500.0, 4000.0)
    inp_s = _grade(inp_ms, 200.0, 500.0)
    cls_s = _grade(cls_val, 0.10, 0.25)

    statuses = [s for s in (lcp_s, inp_s, cls_s) if s != "unknown"]
    if not statuses:
        overall = "unknown"
    elif "poor" in statuses:
        overall = "poor"
    elif "needs_improvement" in statuses:
        overall = "needs_improvement"
    else:
        overall = "good"

    return {"lcp_status": lcp_s, "inp_status": inp_s, "cls_status": cls_s, "overall_cwv": overall}


def load_crux_csv(csv_path: str | Path) -> dict[str, Any]:
    path = Path(csv_path)
    if not path.exists():
        return {"available": False, "urls_with_crux": 0, "records": []}

    df = pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python").fillna("")
    records: list[dict[str, Any]] = []
    for rec in df.to_dict(orient="records"):
        url = str(rec.get("url") or rec.get("landing_url") or "").strip()
        if not url:
            continue
        lcp = float(rec["lcp_p75_ms"]) if str(rec.get("lcp_p75_ms", "")).strip() else None
        inp = float(rec["inp_p75_ms"]) if str(rec.get("inp_p75_ms", "")).strip() else None
        cls_v = float(rec["cls_p75"]) if str(rec.get("cls_p75", "")).strip() else None
        grades = classify_cwv_status(lcp, inp, cls_v)
        records.append(
            {
                "url": url,
                "form_factor": str(rec.get("form_factor", "PHONE")),
                "lcp_p75_ms": lcp,
                "inp_p75_ms": inp,
                "cls_p75": cls_v,
                **grades,
            }
        )

    return {
        "available": True,
        "urls_with_crux": len(records),
        "poor_cwv_count": sum(1 for r in records if r["overall_cwv"] == "poor"),
        "needs_improvement_count": sum(1 for r in records if r["overall_cwv"] == "needs_improvement"),
        "records": records,
    }


def fetch_crux_record(url: str, api_key: str, form_factor: str = "PHONE", timeout_s: float = 10.0) -> dict[str, Any]:
    """Consulta a CrUX API oficial para uma URL pública (protegida contra SSRF)."""
    validate_safe_public_url(url, resolve_dns=True)
    if not api_key:
        raise ValueError("Informe `api_key` da Chrome UX Report API.")

    with httpx.Client(timeout=timeout_s) as client:
        resp = client.post(
            f"{CRUX_API_ENDPOINT}?key={api_key}",
            json={"url": url, "formFactor": form_factor},
        )
        resp.raise_for_status()
        data = resp.json()

    metrics = data.get("record", {}).get("metrics", {})
    lcp = metrics.get("largest_contentful_paint", {}).get("percentiles", {}).get("p75")
    inp = metrics.get("interaction_to_next_paint", {}).get("percentiles", {}).get("p75")
    cls_raw = metrics.get("cumulative_layout_shift", {}).get("percentiles", {}).get("p75")
    cls_val = float(cls_raw) if cls_raw is not None else None
    lcp_val = float(lcp) if lcp is not None else None
    inp_val = float(inp) if inp is not None else None

    return {
        "url": url,
        "form_factor": form_factor,
        "lcp_p75_ms": lcp_val,
        "inp_p75_ms": inp_val,
        "cls_p75": cls_val,
        **classify_cwv_status(lcp_val, inp_val, cls_val),
    }
