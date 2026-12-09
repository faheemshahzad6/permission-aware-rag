"""Scores for one ranked list of document ids."""

from __future__ import annotations

import math


def dedupe(doc_ids: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for d in doc_ids:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def ndcg_at_k(ranked: list[str], relevant: dict[str, int], k: int = 10) -> float:
    if not relevant:
        raise ValueError("no relevant documents")
    dcg = sum(relevant.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ranked[:k]))
    ideal = sorted(relevant.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg


def leaks(doc_ids: list[str], allowed: set[str]) -> int:
    return sum(1 for d in doc_ids if d not in allowed)


def post_filter(ranked: list[str], allowed: set[str], fetch: int, k: int = 10) -> list[str]:
    """Search everything, keep the first `fetch` documents, drop the ones the user may not open, return up to k."""
    return [d for d in ranked[:fetch] if d in allowed][:k]
