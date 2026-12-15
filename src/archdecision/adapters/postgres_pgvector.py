"""Adaptador opcional para Postgres + pgvector (ADR-0001).

Segue exatamente sql/migration_postgres_pgvector.sql:
- Usa busca exata (<=>) como baseline antes de introduzir HNSW.
- Todas as queries usam placeholders parametrizados (zero SQL injection).
- Dependência opcional (`psycopg`): não pesa no piloto SQLite/DuckDB.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from typing import Any, Protocol, Sequence


class CursorLike(Protocol):
    def execute(self, query: str, params: Sequence[Any] | None = None) -> Any: ...
    def fetchall(self) -> list[Any]: ...


class ConnectionLike(Protocol):
    def cursor(self) -> Any: ...
    def commit(self) -> None: ...


def format_pgvector_literal(vector: Sequence[float]) -> str:
    return "[" + ",".join(f"{float(v):.6f}" for v in vector) + "]"


class PostgresPgvectorRepository:
    """Repositório vetorial + relacional sobre Postgres + pgvector."""

    def __init__(self, dsn: str | None = None, connection: ConnectionLike | None = None) -> None:
        self.dsn = dsn
        self._conn = connection

    def _get_conn(self) -> ConnectionLike:
        if self._conn is not None:
            return self._conn
        if not self.dsn:
            raise ValueError("Informe `dsn` ou `connection` para PostgresPgvectorRepository.")
        try:
            import psycopg  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "Pacote `psycopg` não instalado. Instale `psycopg[binary]` apenas quando migrar para Postgres."
            ) from exc
        self._conn = psycopg.connect(self.dsn)
        return self._conn

    def upsert_section_vectors(
        self,
        snapshot_id: str,
        rows: list[dict[str, Any]],
    ) -> int:
        """Persiste seções e vetores no Postgres com SQL parametrizado."""
        conn = self._get_conn()
        sql = """
            INSERT INTO sections (
                snapshot_id, section_uid, url, dom_zone, heading_path,
                section_index, text_content, text_hash, implicit_question, section_embedding
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
            ON CONFLICT (snapshot_id, section_uid) DO UPDATE SET
                text_content = EXCLUDED.text_content,
                text_hash = EXCLUDED.text_hash,
                implicit_question = EXCLUDED.implicit_question,
                section_embedding = EXCLUDED.section_embedding
        """
        with conn.cursor() as cur:
            for r in rows:
                vec_lit = format_pgvector_literal(r["embedding"])
                cur.execute(
                    sql,
                    (
                        snapshot_id,
                        r["section_uid"],
                        r["url"],
                        r.get("dom_zone", "Content"),
                        r["heading_path"],
                        int(r["section_index"]),
                        r["text_content"],
                        r["text_hash"],
                        r.get("implicit_question", ""),
                        vec_lit,
                    ),
                )
        conn.commit()
        return len(rows)

    def search_similar_pages_exact(
        self,
        snapshot_id: str,
        query_vector: Sequence[float],
        exclude_url: str,
        top_k: int = 12,
    ) -> list[dict[str, Any]]:
        """Busca exata por distância de cosseno (<=>) conforme ADR-0001."""
        conn = self._get_conn()
        vec_lit = format_pgvector_literal(query_vector)
        sql = """
            SELECT url, page_role, title, http_status, indexable,
                   1 - (page_embedding <=> %s::vector) AS cosine_similarity
            FROM pages
            WHERE snapshot_id = %s
              AND url <> %s
              AND page_embedding IS NOT NULL
            ORDER BY page_embedding <=> %s::vector ASC
            LIMIT %s
        """
        with conn.cursor() as cur:
            cur.execute(sql, (vec_lit, snapshot_id, exclude_url, vec_lit, int(top_k)))
            rows = cur.fetchall()
        out = []
        for row in rows:
            if isinstance(row, dict):
                out.append(row)
            else:
                out.append(
                    {
                        "url": row[0],
                        "page_role": row[1],
                        "title": row[2],
                        "http_status": row[3],
                        "indexable": row[4],
                        "cosine_similarity": float(row[5]),
                    }
                )
        return out
