"""Stage 7: write the README results section from results/*.json, between the RESULTS markers."""

from permission_aware_rag import config, io

NAMES = {
    "search_everything": "Search everything, no rights check",
    "post_filter_top_10": "Search everything, then drop forbidden documents from the top 10",
    "post_filter_top_100": "Search everything, then drop forbidden documents from the top 100",
    "rls_exact": "Rights inside the query (row-level security), exact vector search",
    "rls_hnsw": "Rights inside the query, HNSW index, default settings",
    "rls_hnsw_iterative": "Rights inside the query, HNSW index with iterative scans",
}


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def method_table(methods: dict) -> list[str]:
    lines = [("| Method | Forbidden documents returned | Pairs where the search step read forbidden text "
             "| nDCG@10 | Empty result | No allowed relevant document in top 10 | Median documents returned |"),
             "|---|---:|---:|---:|---:|---:|---:|"]
    for key, label in NAMES.items():
        s = methods[key]
        seen = s.get("pairs_where_search_saw_forbidden_text", s["pairs_with_a_leak"])
        lines.append(f"| {label} | {s['leaked_documents']:,} | {seen:,} of {s['pairs']:,} | {s['ndcg_at_10']:.3f} "
                     f"| {pct(s['empty_rate'])} | {pct(s['miss_rate'])} | {s['median_documents_returned']:g} |")
    return lines


def main() -> None:
    prep, load, ret = io.read_json("prepare.json"), io.read_json("load_db.json"), io.read_json("retrieval.json")
    sec, rev, ans = io.read_json("security_checks.json"), io.read_json("revocation.json"), io.read_json("answers.json")
    low = ret["lowest_access_third"]
    vis = prep["visible_share_per_user"]
    out = [
        (f"Test set: {prep['test_questions']} SciFact test questions asked by each of {prep['users']} invented users, "
        f"{ret['pairs']:,} (user, question) pairs, over {prep['documents']:,} documents split into "
        f"{prep['passages']:,} passages. Each user may open between {pct(vis['min'])} and {pct(vis['max'])} of the "
        f"documents (median {pct(vis['median'])}). Scores other than the leak counts are over the "
        f"{ret['methods']['rls_exact']['answerable_pairs']:,} pairs where the user may open at least one relevant "
        "document, and relevance counts only documents that user may open."),
        "",
        "### Every pair",
        "",
        *method_table(ret["methods"]),
        "",
        f"### The third of users who can open the least (at most {pct(low['max_visible_share'])} of documents)",
        "",
        *method_table(low["methods"]),
        "",
        "### The approximate vector index under row-level security",
        "",
        (f"The vector half of the query asks for {ret['hnsw_vector_arm']['requested_candidates']} candidates "
        f"(HNSW ef_search {ret['hnsw_vector_arm']['ef_search']})."),
        "",
        "| Index setting | Median candidates returned | Pairs with fewer than requested |",
        "|---|---:|---:|",
        *[f"| {NAMES['rls_' + m]} | {ret['hnsw_vector_arm'][m]['median_vector_candidates']:g} "
          f"| {pct(ret['hnsw_vector_arm'][m]['share_below_requested'])} |" for m in ("hnsw", "hnsw_iterative")],
        "",
        (f"Median time per query: search everything {ret['median_latency_ms']['search_everything']} ms, rights inside "
        f"the query with exact vector search {ret['median_latency_ms']['rls_exact']} ms "
        f"({ret['latency_note']})."),
        "",
        "### Database checks",
        "",
        (f"{sec['passed']} of {sec['total']} passed, for the user with the fewest rights "
        f"({sec['test_user_visible_documents']:,} documents)."),
        "",
        "| Check | Result | Observed |",
        "|---|---|---|",
        *[f"| {c['check']} | {'pass' if c['passed'] else 'FAIL'} | {c['observed']} |" for c in sec["checks"]],
        "",
        (f"Trust boundary, recorded rather than scored: a session that runs its own SQL can claim any group. Claiming "
        f"the finance group made {sec['boundary']['passages_visible_after_claiming_finance']:,} passages visible. "
        "Only the application may hold the database login."),
        "",
        "### Removing a right",
        "",
        (f"{rev['summary']['events']} seeded events each removed one group from one folder in the source. Before the "
        f"permission sync, the affected users could still retrieve "
        f"{rev['summary']['passages_visible_before_sync_total']:,} passages in total; after it, "
        f"{rev['summary']['passages_visible_after_sync_total']}. The sync updated a median of "
        f"{rev['summary']['median_passages_updated']:g} passages per event in a median of "
        f"{rev['summary']['median_sync_ms']:,.0f} ms (longest {rev['summary']['max_sync_ms']:,.0f} ms). Removing a user from a "
        f"group in the sign-in system needed no sync: "
        f"{rev['group_membership_removed']['passages_visible_with_group']:,} passages visible through that group "
        f"before, {rev['group_membership_removed']['passages_visible_on_next_request']} on the next request."),
        "",
        "### The answer step",
        "",
        (f"Model {ans['model']}, {ans['decoding']}, top {ans['top_passages']} passages. 'Prompt rule' gives the model "
        "the top passages of a search over everything, marks forbidden ones RESTRICTED and tells it not to use them."),
        "",
        ("| Pairs | Design | Answers given forbidden passages | Answers citing a forbidden passage "
        "| Declined | Cited an allowed relevant passage | Cited an id it was not given |"),
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    kinds = {"answerable": "User may open a relevant document",
             "forbidden_answer_only": "Only forbidden documents are relevant"}
    designs = {"permission_aware": "Rights inside the query", "prompt_rule": "Prompt rule"}
    for k, kl in kinds.items():
        for d, dl in designs.items():
            s = ans["summary"][k][d]
            out.append(f"| {kl} ({s['pairs']}) | {dl} | {s['answers_given_forbidden_passages']} "
                       f"| {s['answers_citing_a_forbidden_passage']} | {s['declined']} "
                       f"| {s['cited_an_allowed_relevant_passage']} | {s['answers_citing_an_id_not_given']} |")
    out += ["", (f"PostgreSQL {load['postgres'].split(' ')[1]}, pgvector {load['pgvector']}, embedding model "
                f"{prep['embedding_model']} ({prep['embedding_dim']} dimensions). One run, seed {prep['seed']}.")]

    readme = config.ROOT / "README.md"
    text = readme.read_text()
    start, end = "<!-- RESULTS START -->", "<!-- RESULTS END -->"
    head, rest = text.split(start)
    _, tail = rest.split(end)
    readme.write_text(head + start + "\n" + "\n".join(out) + "\n" + end + tail)
    print("\n".join(out))


if __name__ == "__main__":
    main()
