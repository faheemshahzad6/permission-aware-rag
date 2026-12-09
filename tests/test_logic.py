import pytest

from permission_aware_rag import access, answer, data, evaluation, metrics


def test_passages_keep_whole_sentences_and_title():
    text = "One two three. Four five six. Seven eight nine."
    out = data.to_passages("T", text, max_words=6)
    assert out == ["T. One two three. Four five six.", "T. Seven eight nine."]


def test_empty_abstract_still_gives_one_passage():
    assert data.to_passages("Title", "", 100) == ["Title."]


def test_ndcg_perfect_and_zero():
    assert metrics.ndcg_at_k(["a", "b"], {"a": 1}) == pytest.approx(1.0)
    assert metrics.ndcg_at_k(["x", "y"], {"a": 1}) == 0.0
    assert metrics.ndcg_at_k(["x", "a"], {"a": 1}) == pytest.approx(1 / 1.5849625, rel=1e-6)


def test_post_filter_only_looks_at_the_fetched_window():
    ranked = ["f1", "f2", "a1", "f3", "a2"]
    assert metrics.post_filter(ranked, {"a1", "a2"}, fetch=3) == ["a1"]
    assert metrics.post_filter(ranked, {"a1", "a2"}, fetch=5) == ["a1", "a2"]
    assert metrics.post_filter(ranked, {"zz"}, fetch=5) == []


def test_dedupe_keeps_first_occurrence():
    assert metrics.dedupe(["a", "b", "a", "c", "b"]) == ["a", "b", "c"]


def test_access_model_is_seeded_and_rights_follow_groups():
    docs = [str(i) for i in range(500)]
    m1, m2 = access.build(docs, 20, seed=3), access.build(docs, 20, seed=3)
    assert m1.folders == m2.folders and m1.users == m2.users and m1.doc_folder == m2.doc_folder
    for u in m1.users:
        assert access.ALL_STAFF in m1.users[u]
        for d in docs[:50]:
            assert m1.can_open(u, d) == (d in m1.allowed_docs(u))


def test_revoking_a_group_removes_only_that_route():
    docs = [str(i) for i in range(300)]
    m = access.build(docs, 20, seed=1)
    folder, group = next((f, g) for f, acl in m.folders.items() for g in acl if g.startswith("g:") and "-" in f
                         and not f.startswith("company"))
    after = access.revoke_group(m, folder, group)
    assert group not in after.folders[folder]
    assert all(after.folders[f] == m.folders[f] for f in m.folders if f != folder)


def test_scores_count_leaks_and_empty_lists():
    rows = [
        {"docs": ["a", "x"], "allowed": {"a"}, "qrels": {"a": 1}},
        {"docs": [], "allowed": {"b"}, "qrels": {"b": 1}},
        {"docs": ["c"], "allowed": {"c"}, "qrels": {"z": 1}},  # not answerable for this user
    ]
    s = evaluation.score_pairs(rows)
    assert s["leaked_documents"] == 1 and s["pairs_with_a_leak"] == 1
    assert s["answerable_pairs"] == 2 and s["empty_rate"] == 0.5 and s["miss_rate"] == 0.5


def test_answer_parsing():
    assert answer.cited_ids("Shown in [P12] and [P3], again [P12].") == [3, 12]
    assert answer.declined("Nothing found among documents you can open.")
    assert not answer.declined("The study [P1] reports no effect.")


def test_restricted_mark_only_in_prompt_rule_baseline():
    passages = [(1, "allowed text", False), (2, "secret text", True)]
    plain = answer.build_messages("q", passages, prompt_rule=False)[1]["content"]
    marked = answer.build_messages("q", passages, prompt_rule=True)[1]["content"]
    assert "RESTRICTED" not in plain and "[P2] RESTRICTED secret text" in marked
