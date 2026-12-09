"""Stage 5: what happens when a right is removed, in the source system or in the sign-in system."""

import random
import time
from statistics import median

from scripts_common import load_access

from permission_aware_rag import access, config, db, io

EVENTS = 20


def visible_in_folder(conn, principals, docs) -> int:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT set_config('app.principals', %s, true)", (",".join(principals),))
        return cur.execute("SELECT count(*) FROM passages WHERE doc_id = ANY(%s)", (docs,)).fetchone()[0]


def main() -> None:
    model = load_access()
    rng = random.Random(config.SEED)
    candidates = sorted((f, g) for f, acl in model.folders.items() for g in acl
                        if g.startswith("g:") and g != access.ALL_STAFF)
    events = rng.sample(candidates, min(EVENTS, len(candidates)))
    folder_docs = {}
    for d, f in model.doc_folder.items():
        folder_docs.setdefault(f, []).append(d)

    rows = []
    with db.connect(config.APP_ROLE) as app, db.admin() as adm:
        for folder, group in events:
            after = access.revoke_group(model, folder, group)
            docs = sorted(folder_docs.get(folder, []))
            # Users who lose the folder through this change: in the group, and no other route to the folder.
            losers = [u for u in sorted(model.users) if group in model.users[u]
                      and not set(after.principals(u)) & set(after.folders[folder])]
            if not losers or not docs:
                continue
            u = losers[0]
            before_sync = visible_in_folder(app, model.principals(u), docs)
            t = time.perf_counter()
            with adm.transaction():
                n = adm.execute("UPDATE passages SET acl = %s WHERE doc_id = ANY(%s)",
                                (after.folders[folder], docs)).rowcount
            sync_ms = (time.perf_counter() - t) * 1000
            after_sync = visible_in_folder(app, model.principals(u), docs)
            with adm.transaction():
                adm.execute("UPDATE passages SET acl = %s WHERE doc_id = ANY(%s)", (model.folders[folder], docs))
            rows.append({"folder": folder, "group_removed": group, "documents": len(docs), "passages_updated": n,
                         "users_losing_access": len(losers), "visible_before_sync": before_sync,
                         "visible_after_sync": after_sync, "sync_ms": round(sync_ms, 1)})

        # Removing a user from a group in the sign-in system needs no sync: the next request carries fewer groups.
        u = next(u for u in sorted(model.users) if len(model.users[u]) > 1)
        dept = model.users[u][-1]
        dept_only = sorted(d for d in model.allowed_docs(u)
                           if not (set(model.principals(u)) - {dept}) & set(model.acl(d)))
        with_group = visible_in_folder(app, model.principals(u), dept_only)
        without = visible_in_folder(app, [p for p in model.principals(u) if p != dept], dept_only)

    io.write_json("revocation.json", {
        "events": rows,
        "summary": {
            "events": len(rows),
            "passages_visible_before_sync_total": sum(r["visible_before_sync"] for r in rows),
            "passages_visible_after_sync_total": sum(r["visible_after_sync"] for r in rows),
            "median_passages_updated": median(r["passages_updated"] for r in rows),
            "median_sync_ms": round(median(r["sync_ms"] for r in rows), 1),
            "max_sync_ms": max(r["sync_ms"] for r in rows),
        },
        "group_membership_removed": {"passages_visible_with_group": with_group,
                                     "passages_visible_on_next_request": without},
    })
    s = io.read_json("revocation.json")["summary"]
    print(s, with_group, without)


if __name__ == "__main__":
    main()
