"""SciFact (BEIR copy) and the split of abstracts into passages."""

from __future__ import annotations

import re
from dataclasses import dataclass

CORPUS_REPO = "BeIR/scifact"
QRELS_REPO = "BeIR/scifact-qrels"

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(])")


@dataclass
class Corpus:
    doc_ids: list[str]
    titles: list[str]
    texts: list[str]
    queries: dict[str, str]
    qrels: dict[str, dict[str, int]]  # test query id -> doc id -> grade


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(text.strip()) if s.strip()]


def to_passages(title: str, text: str, max_words: int) -> list[str]:
    """Pack whole sentences into passages of about max_words words; each passage starts with the title."""
    chunks: list[list[str]] = []
    count = 0
    for sentence in split_sentences(text):
        words = len(sentence.split())
        if chunks and count + words <= max_words:
            chunks[-1].append(sentence)
            count += words
        else:
            chunks.append([sentence])
            count = words
    if not chunks:
        chunks = [[""]]
    return [f"{title}. {' '.join(c)}".strip() for c in chunks]


def parse_qrels(rows) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        if int(row["score"]) > 0:
            out.setdefault(str(row["query-id"]), {})[str(row["corpus-id"])] = int(row["score"])
    return out


def load() -> Corpus:
    from datasets import load_dataset

    corpus = load_dataset(CORPUS_REPO, "corpus", split="corpus")
    queries = load_dataset(CORPUS_REPO, "queries", split="queries")
    rows = load_dataset(QRELS_REPO, data_files={"test": "test.tsv"}, split="test", delimiter="\t")
    return Corpus(
        doc_ids=[str(i) for i in corpus["_id"]],
        titles=[t or "" for t in corpus["title"]],
        texts=[t or "" for t in corpus["text"]],
        queries={str(i): t for i, t in zip(queries["_id"], queries["text"], strict=True)},
        qrels=parse_qrels(rows),
    )
