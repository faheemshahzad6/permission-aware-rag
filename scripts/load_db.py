"""Stage 2: create the database, roles and policy; load passages with their access lists; build the HNSW index."""

import json
import time

import numpy as np
from scripts_common import load_access

from permission_aware_rag import db, io


def main() -> None:
    passages = [json.loads(line) for line in io.work_path("passages.jsonl").read_text().splitlines()]
    emb = np.load(io.work_path("passage_emb.npy"))
    model = load_access()
    db.recreate(emb.shape[1])
    t0 = time.time()
    with db.admin() as conn, conn.cursor() as cur:
        titles = {p["doc_id"]: p["title"] for p in passages}
        with cur.copy("COPY documents (doc_id, title, folder) FROM STDIN") as cp:
            for d, t in titles.items():
                cp.write_row((d, t, model.doc_folder[d]))
        with cur.copy("COPY passages (id, doc_id, body, acl, embedding) FROM STDIN") as cp:
            for p, e in zip(passages, emb, strict=True):
                cp.write_row((p["id"], p["doc_id"], p["body"], model.acl(p["doc_id"]), "[" + ",".join(map(str, e.tolist())) + "]"))
        t1 = time.time()
        cur.execute("CREATE INDEX passages_hnsw ON passages USING hnsw (embedding vector_cosine_ops) "
                    "WITH (m = 16, ef_construction = 64)")
        cur.execute("ANALYZE passages")
        t2 = time.time()
        size = cur.execute("SELECT pg_size_pretty(pg_total_relation_size('passages'))").fetchone()[0]
        versions = cur.execute("SELECT version(), extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    io.write_json("load_db.json", {
        "passages_loaded": len(passages),
        "load_seconds": round(t1 - t0, 1),
        "hnsw_build_seconds": round(t2 - t1, 1),
        "table_size": size,
        "postgres": versions[0].split(" on ")[0],
        "pgvector": versions[1],
    })
    print(f"loaded {len(passages)} passages in {t1 - t0:.0f} s, hnsw {t2 - t1:.0f} s, {size}")


if __name__ == "__main__":
    main()
