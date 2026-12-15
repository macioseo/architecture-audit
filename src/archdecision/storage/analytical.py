"""Armazenamento analítico local em DuckDB + Parquet versionado por snapshot.

Preparado para exportar diretamente para BigQuery ou Postgres + pgvector.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from archdecision.schemas import BehavioralRecord, LinkEdgeRecord, PageRecord, SectionRecord


class AnalyticalStore:
    def __init__(self, processed_dir: str | Path) -> None:
        self.processed_dir = Path(processed_dir)
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self.duckdb_path = self.processed_dir / "analytics.duckdb"

    def snapshot_dir(self, snapshot_id: str) -> Path:
        path = self.processed_dir / snapshot_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_snapshot_data(
        self,
        snapshot_id: str,
        pages: list[PageRecord],
        sections: list[SectionRecord],
        edges: list[LinkEdgeRecord],
        behavior: list[BehavioralRecord] | None = None,
        sf_baseline_df: pd.DataFrame | None = None,
    ) -> Path:
        sdir = self.snapshot_dir(snapshot_id)

        pages_df = pd.DataFrame([p.model_dump() for p in pages])
        pages_df.to_parquet(sdir / "pages.parquet", index=False)

        sections_rows = []
        for s in sections:
            d = s.model_dump()
            d["existing_links_json"] = json.dumps(d.pop("existing_links"), ensure_ascii=False)
            sections_rows.append(d)
        if sections_rows:
            sections_df = pd.DataFrame(sections_rows)
        else:
            sec_cols = [c for c in SectionRecord.model_fields if c != "existing_links"] + ["existing_links_json"]
            sections_df = pd.DataFrame(columns=sec_cols)
        sections_df.to_parquet(sdir / "sections.parquet", index=False)

        if edges:
            edges_df = pd.DataFrame([e.model_dump() for e in edges])
        else:
            edges_df = pd.DataFrame(columns=list(LinkEdgeRecord.model_fields.keys()))
        edges_df.to_parquet(sdir / "edges.parquet", index=False)

        if behavior:
            beh_rows = []
            for b in behavior:
                d = b.model_dump()
                d["top_queries_json"] = json.dumps(d.pop("top_queries"), ensure_ascii=False)
                beh_rows.append(d)
            pd.DataFrame(beh_rows).to_parquet(sdir / "behavior.parquet", index=False)

        if sf_baseline_df is not None and not sf_baseline_df.empty:
            sf_baseline_df.to_parquet(sdir / "sf_baseline.parquet", index=False)

        self._refresh_duckdb_views(snapshot_id)
        return sdir

    def _refresh_duckdb_views(self, snapshot_id: str) -> None:
        sdir = self.snapshot_dir(snapshot_id)
        with duckdb.connect(str(self.duckdb_path)) as con:
            for name in ("pages", "sections", "edges", "behavior", "sf_baseline"):
                pq = sdir / f"{name}.parquet"
                if pq.exists():
                    safe_path = str(pq).replace("\\", "/")
                    con.execute(
                        f"CREATE OR REPLACE VIEW latest_{name} AS SELECT * FROM read_parquet('{safe_path}')"
                    )

    def load_pages(self, snapshot_id: str) -> list[PageRecord]:
        df = pd.read_parquet(self.snapshot_dir(snapshot_id) / "pages.parquet")
        return [PageRecord(**rec) for rec in df.to_dict(orient="records")]

    def load_sections(self, snapshot_id: str) -> list[SectionRecord]:
        df = pd.read_parquet(self.snapshot_dir(snapshot_id) / "sections.parquet")
        out: list[SectionRecord] = []
        for rec in df.to_dict(orient="records"):
            links_raw = rec.pop("existing_links_json", "[]")
            rec["existing_links"] = json.loads(links_raw) if isinstance(links_raw, str) else []
            out.append(SectionRecord(**rec))
        return out

    def load_edges(self, snapshot_id: str) -> list[LinkEdgeRecord]:
        df = pd.read_parquet(self.snapshot_dir(snapshot_id) / "edges.parquet")
        return [LinkEdgeRecord(**rec) for rec in df.to_dict(orient="records")]

    def load_behavior(self, snapshot_id: str) -> list[BehavioralRecord]:
        pq = self.snapshot_dir(snapshot_id) / "behavior.parquet"
        if not pq.exists():
            return []
        df = pd.read_parquet(pq)
        out: list[BehavioralRecord] = []
        for rec in df.to_dict(orient="records"):
            q_raw = rec.pop("top_queries_json", "[]")
            rec["top_queries"] = json.loads(q_raw) if isinstance(q_raw, str) else []
            out.append(BehavioralRecord(**rec))
        return out

    def load_sf_baseline(self, snapshot_id: str) -> dict[tuple[str, str], float]:
        pq = self.snapshot_dir(snapshot_id) / "sf_baseline.parquet"
        if not pq.exists():
            return {}
        df = pd.read_parquet(pq)
        result: dict[tuple[str, str], float] = {}
        for rec in df.to_dict(orient="records"):
            result[(str(rec["source_url"]), str(rec["target_url"]))] = float(rec["similarity"])
        return result

    def save_embeddings(
        self,
        snapshot_id: str,
        model_slug: str,
        granularity: str,  # "page" | "section"
        keys: list[str],
        content_hashes: list[str],
        vectors: np.ndarray,
    ) -> Path:
        sdir = self.snapshot_dir(snapshot_id)
        out_path = sdir / f"embeddings_{granularity}_{model_slug}.parquet"
        df = pd.DataFrame(
            {
                "item_key": keys,
                "content_hash": content_hashes,
                "embedding": [v.astype(np.float32).tolist() for v in vectors],
            }
        )
        df.to_parquet(out_path, index=False)
        return out_path

    def load_embeddings(
        self, snapshot_id: str, model_slug: str, granularity: str
    ) -> dict[str, tuple[str, np.ndarray]]:
        path = self.snapshot_dir(snapshot_id) / f"embeddings_{granularity}_{model_slug}.parquet"
        if not path.exists():
            return {}
        df = pd.read_parquet(path)
        cache: dict[str, tuple[str, np.ndarray]] = {}
        for rec in df.to_dict(orient="records"):
            cache[str(rec["item_key"])] = (
                str(rec["content_hash"]),
                np.asarray(rec["embedding"], dtype=np.float32),
            )
        return cache

    def query_duckdb(self, sql: str) -> list[dict[str, Any]]:
        with duckdb.connect(str(self.duckdb_path), read_only=True) as con:
            df = con.execute(sql).fetchdf()
            return df.to_dict(orient="records")
