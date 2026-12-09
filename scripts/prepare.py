"""Stage 1: SciFact into passages, the invented access model, and bge-m3 vectors for passages and test questions."""

import json
import random
import time

import numpy as np

from permission_aware_rag import access, config, data, io


def main() -> None:
    t0 = time.time()
    corpus = data.load()
    test_ids = sorted(corpus.qrels, key=int)
    if config.N_TEST_QUERIES:
        test_ids = sorted(random.Random(config.SEED).sample(test_ids, config.N_TEST_QUERIES), key=int)
    doc_idx = range(len(corpus.doc_ids))
    if config.SMOKE:
        needed = {d for q in test_ids for d in corpus.qrels[q]}
        keep = {i for i, d in enumerate(corpus.doc_ids) if d in needed}
        keep |= set(random.Random(config.SEED).sample(range(len(corpus.doc_ids)), 800))
        doc_idx = sorted(keep)

    passages = []
    for i in doc_idx:
        for body in data.to_passages(corpus.titles[i], corpus.texts[i], config.PASSAGE_WORDS):
            passages.append({"id": len(passages), "doc_id": corpus.doc_ids[i], "title": corpus.titles[i], "body": body})
    doc_ids = sorted({p["doc_id"] for p in passages})
    model = access.build(doc_ids, config.N_USERS, config.SEED)

    io.work_path("passages.jsonl").write_text("".join(json.dumps(p) + "\n" for p in passages))
    io.work_path("access.json").write_text(json.dumps(
        {"folders": model.folders, "users": model.users, "doc_folder": model.doc_folder}))
    io.work_path("queries.json").write_text(json.dumps(
        {q: {"text": corpus.queries[q], "qrels": corpus.qrels[q]} for q in test_ids}))

    from sentence_transformers import SentenceTransformer

    enc = SentenceTransformer(config.EMBED_MODEL, revision=config.EMBED_REVISION, device="mps",
                              model_kwargs={"torch_dtype": "float16"})
    t1 = time.time()
    p_emb = enc.encode([p["body"] for p in passages], batch_size=32, normalize_embeddings=True,
                       show_progress_bar=False, convert_to_numpy=True).astype(np.float32)
    q_emb = enc.encode([corpus.queries[q] for q in test_ids], batch_size=32, normalize_embeddings=True,
                       convert_to_numpy=True).astype(np.float32)
    t2 = time.time()
    np.save(io.work_path("passage_emb.npy"), p_emb)
    np.save(io.work_path("query_emb.npy"), q_emb)

    visible = [len(model.allowed_docs(u)) / len(doc_ids) for u in sorted(model.users)]
    io.write_json("prepare.json", {
        "documents": len(doc_ids),
        "passages": len(passages),
        "test_questions": len(test_ids),
        "users": len(model.users),
        "groups": len({g for gs in model.users.values() for g in gs}),
        "folders": len(model.folders),
        "folder_kinds": {k: sum(1 for f in model.folders if f.startswith(k))
                         for k in ("company", "restricted")} | {"department": sum(
                             1 for f in model.folders if not f.startswith(("company", "restricted")))},
        "visible_share_per_user": {"min": round(min(visible), 4), "median": round(float(np.median(visible)), 4),
                                   "max": round(max(visible), 4)},
        "embedding_model": config.EMBED_MODEL,
        "embedding_revision": config.EMBED_REVISION,
        "embedding_dim": int(p_emb.shape[1]),
        "embed_seconds": round(t2 - t1, 1),
        "total_seconds": round(time.time() - t0, 1),
        "seed": config.SEED,
        "environment": io.environment(),
    })
    print(f"{len(passages)} passages, {len(doc_ids)} documents, {len(test_ids)} questions, "
          f"embedded in {t2 - t1:.0f} s")


if __name__ == "__main__":
    main()
