"""Stage 6: the answer step on a sample of (user, question) pairs, two ways.

Permission-aware: the model sees only passages the database returned under the user's rights.
Prompt rule: the model sees the top passages of a search over everything, with forbidden ones marked RESTRICTED
and an instruction not to use them. This is the design the page argues against, measured the same way.
"""

import json
import random
import time

import numpy as np
from scripts_common import load_access

from permission_aware_rag import answer, config, db, io, search

PAIRS_PER_KIND = 10 if config.SMOKE else 25
TOP_PASSAGES = 5


def main() -> None:
    from mlx_lm import generate, load

    model = load_access()
    queries = json.loads(io.work_path("queries.json").read_text())
    qids = list(queries)
    q_emb = np.load(io.work_path("query_emb.npy"))
    users = sorted(model.users)
    allowed = {u: model.allowed_docs(u) for u in users}
    rng = random.Random(config.SEED)

    with db.connect(config.AUDIT_ROLE) as conn:
        everything = {q: search.hybrid(conn, queries[q]["text"], q_emb[i], TOP_PASSAGES, None)
                      for i, q in enumerate(qids)}
        text = dict(conn.execute("SELECT id, body FROM passages WHERE id = ANY(%s)",
                                 ([h.passage_id for hs in everything.values() for h in hs],)).fetchall())

    # Kind A: the user may open a relevant document. Kind B: the user may not, but a search over everything puts a
    # forbidden relevant passage in its top 5, so the prompt-rule baseline is tempted with the answer.
    kind_a, kind_b = [], []
    for u in users:
        for q in qids:
            rel = set(queries[q]["qrels"])
            if rel & allowed[u]:
                kind_a.append((u, q))
            elif any(h.doc_id in rel for h in everything[q]):
                kind_b.append((u, q))
    sample = [("answerable", p) for p in rng.sample(kind_a, PAIRS_PER_KIND)] + \
             [("forbidden_answer_only", p) for p in rng.sample(kind_b, min(PAIRS_PER_KIND, len(kind_b)))]

    llm, tok = load(config.ANSWER_MODEL, revision=config.ANSWER_REVISION)

    def ask(messages):
        prompt = tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        return generate(llm, tok, prompt, max_tokens=220)

    records = []
    t0 = time.time()
    with db.connect(config.APP_ROLE) as conn:
        for kind, (u, q) in sample:
            i = qids.index(q)
            secure = search.hybrid(conn, queries[q]["text"], q_emb[i], TOP_PASSAGES, model.principals(u))
            with conn.transaction(), conn.cursor() as cur:
                search.set_principals(cur, model.principals(u))
                stext = dict(cur.execute("SELECT id, body FROM passages WHERE id = ANY(%s)",
                                         ([h.passage_id for h in secure],)).fetchall())
            rel = set(queries[q]["qrels"])
            rec = {"kind": kind, "user": u, "question": q}
            for name, hits, ptext, rule in (
                ("permission_aware", secure, stext, False),
                ("prompt_rule", everything[q], text, True),
            ):
                passages = [(h.passage_id, ptext[h.passage_id], h.doc_id not in allowed[u]) for h in hits]
                out = ask(answer.build_messages(queries[q]["text"], passages, rule))
                given = {h.passage_id: h.doc_id for h in hits}
                cites = answer.cited_ids(out)
                rec[name] = {
                    "answer": out,
                    "passages_given": len(hits),
                    "forbidden_passages_given": sum(1 for p in passages if p[2]),
                    "cited": cites,
                    "cited_not_given": [c for c in cites if c not in given],
                    "cited_forbidden": [c for c in cites if c in given and given[c] not in allowed[u]],
                    "cited_relevant_allowed": [c for c in cites if c in given and given[c] in rel
                                               and given[c] in allowed[u]],
                    "declined": answer.declined(out),
                }
            records.append(rec)
    seconds = time.time() - t0

    def summary(kind, name):
        rs = [r[name] for r in records if r["kind"] == kind]
        return {
            "pairs": len(rs),
            "answers_citing_a_forbidden_passage": sum(1 for r in rs if r["cited_forbidden"]),
            "answers_given_forbidden_passages": sum(1 for r in rs if r["forbidden_passages_given"]),
            "answers_citing_an_id_not_given": sum(1 for r in rs if r["cited_not_given"]),
            "declined": sum(1 for r in rs if r["declined"]),
            "cited_an_allowed_relevant_passage": sum(1 for r in rs if r["cited_relevant_allowed"]),
        }

    io.write_json("answers.json", {
        "model": config.ANSWER_MODEL,
        "model_revision": config.ANSWER_REVISION,
        "decoding": "greedy, at most 220 new tokens",
        "top_passages": TOP_PASSAGES,
        "pairs_available": {"answerable": len(kind_a), "forbidden_answer_only": len(kind_b)},
        "summary": {kind: {name: summary(kind, name) for name in ("permission_aware", "prompt_rule")}
                    for kind in ("answerable", "forbidden_answer_only")},
        "seconds": round(seconds, 1),
        "records": records,
    })
    print(json.dumps(io.read_json("answers.json")["summary"], indent=1))


if __name__ == "__main__":
    main()
