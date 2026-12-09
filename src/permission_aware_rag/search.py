"""Hybrid search (pgvector plus PostgreSQL full-text search, merged with reciprocal rank fusion) in one SQL query.

The same query runs as the application role, where row-level security limits both arms to the passages the
session's principals may open before anything is ranked, and as the audit role, which sees everything.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg

from permission_aware_rag import config

# The keyword arm ORs the question's own lexemes; a plain AND query finds nothing for most long questions.
HYBRID_SQL = """
WITH q AS (
    SELECT (SELECT string_agg(quote_literal(lexeme), ' | ') FROM unnest(to_tsvector('english', %(text)s)))::tsquery
           AS tsq
),
vec AS (
    SELECT id, row_number() OVER (ORDER BY dist) AS r FROM (
        SELECT id, embedding <=> %(emb)s AS dist FROM passages ORDER BY embedding <=> %(emb)s LIMIT %(arm)s
    ) s
),
kw AS (
    SELECT id, row_number() OVER (ORDER BY rank DESC, id) AS r FROM (
        SELECT p.id, ts_rank_cd(p.tsv, q.tsq) AS rank FROM passages p, q
        WHERE p.tsv @@ q.tsq ORDER BY rank DESC, p.id LIMIT %(arm)s
    ) s
),
fused AS (
    SELECT id, sum(1.0 / (%(k)s + r)) AS score FROM (SELECT * FROM vec UNION ALL SELECT * FROM kw) u GROUP BY id
)
SELECT f.id, p.doc_id FROM fused f JOIN passages p USING (id) ORDER BY f.score DESC, f.id LIMIT %(limit)s
"""

_FORCE_INDEX = ["SET LOCAL enable_seqscan = off", "SET LOCAL enable_bitmapscan = off"]

MODES = {
    # Exact vector search: no vector index scan, every visible passage is compared.
    "exact": ["SET LOCAL enable_indexscan = off"],
    # Approximate HNSW index, default settings: candidates are found first, the policy is applied to them after.
    # At this table size the planner would pick an exact scan, so the index is forced, as a larger table would choose.
    "hnsw": [*_FORCE_INDEX, "SET LOCAL hnsw.ef_search = 40", "SET LOCAL hnsw.iterative_scan = off"],
    # HNSW with iterative scans: the index keeps searching until enough candidates pass the policy.
    "hnsw_iterative": [*_FORCE_INDEX, "SET LOCAL hnsw.ef_search = 40", "SET LOCAL hnsw.iterative_scan = relaxed_order",
                       "SET LOCAL hnsw.max_scan_tuples = 20000"],
}


@dataclass
class Hit:
    passage_id: int
    doc_id: str


def set_principals(cur: psycopg.Cursor, principals: list[str]) -> None:
    """Principals come from the sign-in system, never from the question; is_local=true scopes them to the transaction."""
    for p in principals:
        if "," in p:
            raise ValueError("principal ids may not contain commas")
    cur.execute("SELECT set_config('app.principals', %s, true)", (",".join(principals),))


def hybrid(conn: psycopg.Connection, text: str, emb: np.ndarray, limit: int, principals: list[str] | None,
           mode: str = "exact", arm: int = config.ARM_CANDIDATES) -> list[Hit]:
    with conn.transaction(), conn.cursor() as cur:
        for stmt in MODES[mode]:
            cur.execute(stmt)
        if principals is not None:
            set_principals(cur, principals)
        cur.execute(HYBRID_SQL, {"text": text, "emb": emb, "arm": arm, "k": config.RRF_K, "limit": limit})
        return [Hit(int(i), str(d)) for i, d in cur.fetchall()]


def vector_only(conn: psycopg.Connection, emb: np.ndarray, limit: int, principals: list[str],
                mode: str) -> list[Hit]:
    with conn.transaction(), conn.cursor() as cur:
        for stmt in MODES[mode]:
            cur.execute(stmt)
        set_principals(cur, principals)
        cur.execute("SELECT id, doc_id FROM passages ORDER BY embedding <=> %s LIMIT %s", (emb, limit))
        return [Hit(int(i), str(d)) for i, d in cur.fetchall()]
