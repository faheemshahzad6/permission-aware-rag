"""Stage 3: every test user asks every test question, through each search method. Writes results/retrieval.json."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from statistics import median

import numpy as np
from scripts_common import load_access

from permission_aware_rag import config, db, evaluation, io, metrics, search

SECURE_MODES = ["exact", "hnsw", "hnsw_iterative"]
WORKERS = 6


def secure_runs(users, qids, texts, q_emb, model):
    """Each worker owns one connection as the application role and a slice of users."""
    def work(chunk):
        out = []
        with db.connect(config.APP_ROLE) as conn:
            for u in chunk:
                pr = model.principals(u)
                for i, q in enumerate(qids):
                    rec = {"user": u, "q": q}
                    for mode in SECURE_MODES:
                        t = time.perf_counter()
                        hits = search.hybrid(conn, texts[q], q_emb[i], config.SECURE_PASSAGES, pr, mode)
                        rec[mode] = metrics.dedupe([h.doc_id for h in hits])[: config.TOP_DOCS]
                        rec[mode + "_ms"] = (time.perf_counter() - t) * 1000
                        if mode != "exact":
                            rec[mode + "_vector_arm"] = len(search.vector_only(
                                conn, q_emb[i], config.ARM_CANDIDATES, pr, mode))
                    out.append(rec)
        return out

    chunks = [users[i::WORKERS] for i in range(WORKERS)]
    with ThreadPoolExecutor(WORKERS) as pool:
        return [r for part in pool.map(work, chunks) for r in part]


def main() -> None:
    model = load_access()
    queries = json.loads(io.work_path("queries.json").read_text())
    qids = list(queries)
    texts = {q: queries[q]["text"] for q in qids}
    q_emb = np.load(io.work_path("query_emb.npy"))
    users = sorted(model.users)
    allowed = {u: model.allowed_docs(u) for u in users}

    t0 = time.time()
    unfiltered, unf_ms = {}, []
    with db.connect(config.AUDIT_ROLE) as conn:
        for i, q in enumerate(qids):
            t = time.perf_counter()
            hits = search.hybrid(conn, texts[q], q_emb[i], config.UNFILTERED_PASSAGES, None, "exact",
                                 arm=config.UNFILTERED_PASSAGES)
            unf_ms.append((time.perf_counter() - t) * 1000)
            unfiltered[q] = metrics.dedupe([h.doc_id for h in hits])
    t1 = time.time()
    secure = secure_runs(users, qids, texts, q_emb, model)
    t2 = time.time()

    def rows(fn):
        return [fn(r) | {"allowed": allowed[r["user"]], "qrels": queries[r["q"]]["qrels"]} for r in secure]

    methods = {
        "search_everything": rows(lambda r: {"docs": unfiltered[r["q"]][: config.TOP_DOCS]}),
        "post_filter_top_10": rows(lambda r: {
            "docs": metrics.post_filter(unfiltered[r["q"]], allowed[r["user"]], 10),
            "seen_forbidden": metrics.leaks(unfiltered[r["q"]][:10], allowed[r["user"]])}),
        "post_filter_top_100": rows(lambda r: {
            "docs": metrics.post_filter(unfiltered[r["q"]], allowed[r["user"]], 100),
            "seen_forbidden": metrics.leaks(unfiltered[r["q"]][:100], allowed[r["user"]])}),
        **{f"rls_{m}": rows(lambda r, m=m: {"docs": r[m]}) for m in SECURE_MODES},
    }
    scores = {name: evaluation.score_pairs(rs) for name, rs in methods.items()}

    # The same scores for the third of users who can open the least, where filtering after the search hurts most.
    share = {u: len(allowed[u]) / len(model.doc_folder) for u in users}
    low = set(sorted(users, key=lambda u: (share[u], u))[: max(1, len(users) // 3)])
    scores_low = {name: evaluation.score_pairs([r for r, s in zip(rs, secure, strict=True) if s["user"] in low])
                  for name, rs in methods.items()}

    hnsw_arm = {m: {"median_vector_candidates": median(r[m + "_vector_arm"] for r in secure),
                    "share_below_requested": round(sum(1 for r in secure if r[m + "_vector_arm"] < config.ARM_CANDIDATES)
                                                   / len(secure), 4)}
                for m in SECURE_MODES if m != "exact"}

    io.write_json("retrieval.json", {
        "users": len(users),
        "questions": len(qids),
        "pairs": len(secure),
        "top_documents": config.TOP_DOCS,
        "methods": scores,
        "lowest_access_third": {"users": len(low), "max_visible_share": round(max(share[u] for u in low), 4),
                                "methods": scores_low},
        "hnsw_vector_arm": {"requested_candidates": config.ARM_CANDIDATES, "ef_search": 40, **hnsw_arm},
        "median_latency_ms": {"search_everything": round(median(unf_ms), 1),
                              **{f"rls_{m}": round(median(r[m + "_ms"] for r in secure), 1) for m in SECURE_MODES}},
        "latency_note": f"{WORKERS} parallel connections on a shared laptop; rough sizes only",
        "seconds": {"search_everything": round(t1 - t0, 1), "secure": round(t2 - t1, 1)},
    })
    for name, s in scores.items():
        print(f"{name:22s} leaks={s['leaked_documents']:6d} ndcg={s.get('ndcg_at_10')} empty={s.get('empty_rate')} "
              f"miss={s.get('miss_rate')}")


if __name__ == "__main__":
    main()
