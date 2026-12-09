"""Turns ranked document lists per (user, question) into the scores in results/retrieval.json."""

from __future__ import annotations

from statistics import mean, median

from permission_aware_rag import metrics


def score_pairs(rows: list[dict]) -> dict:
    """rows: one per (user, question) with keys docs, allowed (set), qrels (dict), and optionally seen_forbidden."""
    answerable = [r for r in rows if any(d in r["allowed"] for d in r["qrels"])]
    out = {
        "pairs": len(rows),
        "answerable_pairs": len(answerable),
        "leaked_documents": sum(metrics.leaks(r["docs"], r["allowed"]) for r in rows),
        "pairs_with_a_leak": sum(1 for r in rows if metrics.leaks(r["docs"], r["allowed"]) > 0),
    }
    if answerable:
        ndcg = [metrics.ndcg_at_k(r["docs"], {d: g for d, g in r["qrels"].items() if d in r["allowed"]})
                for r in answerable]
        out |= {
            "ndcg_at_10": round(mean(ndcg), 4),
            "empty_rate": round(sum(1 for r in answerable if not r["docs"]) / len(answerable), 4),
            "short_list_rate": round(sum(1 for r in answerable if len(r["docs"]) < 10) / len(answerable), 4),
            "miss_rate": round(sum(1 for r in answerable if not any(
                d in r["allowed"] and d in r["qrels"] for d in r["docs"][:10])) / len(answerable), 4),
            "median_documents_returned": median(len(r["docs"]) for r in answerable),
        }
    if rows and "seen_forbidden" in rows[0]:
        out["pairs_where_search_saw_forbidden_text"] = sum(1 for r in rows if r["seen_forbidden"] > 0)
        out["forbidden_documents_seen_before_filter"] = sum(r["seen_forbidden"] for r in rows)
    return out
