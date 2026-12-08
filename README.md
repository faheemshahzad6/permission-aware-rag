Status: placeholder. Nothing here has been run yet.

# Permission-aware knowledge assistant

A retrieval-augmented assistant in which each user's access rights are enforced inside the search query, so retrieval can never return a passage the user may not open.

The public description of this build is at https://www.coreferent.com/work/permission-aware-rag. This repository will hold the code, the scripts that produce every figure, and the results files. No figure will be published before a finished run of these scripts produces it.

## Design

- Each passage row in PostgreSQL carries the document's access list (user ids and group ids) copied from the source system.
- Row-level security policy: a passage is visible if the session's user id or any of its group ids is in the access list. The application sets the user and groups per request from the sign-in system, never from user input.
- pgvector similarity search and a keyword search run inside the same query under that policy, merged with reciprocal rank fusion, so the access condition applies before ranking.
- Permission sync runs more often than content sync; a revoked right is removed within the sync interval.
- Answers cite passages by id and link; empty retrieval returns a plain 'nothing found among documents you can open'.

## Planned stages

- [ ] Schema: documents, passages, access lists; RLS policies
- [ ] Synthetic access model over a public corpus (users, groups, folder rights)
- [ ] Embedding and indexing with bge-m3
- [ ] Hybrid query under RLS
- [ ] Answer step with citations
- [ ] Leakage test suite (users x questions)
- [ ] Comparison against post-filtering

## Datasets

| Name | Licence | Link |
|---|---|---|
| SciFact corpus and claims (used through BEIR), with invented folders and rights | CC BY 4.0 (claims), ODC-By 1.0 (abstracts) | https://github.com/allenai/scifact |

## Models

| Name | Licence | Link |
|---|---|---|
| BAAI/bge-m3 | MIT | https://huggingface.co/BAAI/bge-m3 |

## Libraries

| Name | Licence | Link |
|---|---|---|
| PostgreSQL | PostgreSQL License | https://www.postgresql.org |
| pgvector | PostgreSQL License | https://github.com/pgvector/pgvector |
| sentence-transformers | Apache-2.0 | https://github.com/huggingface/sentence-transformers |

Licences were read on each repository, model card or dataset page on 8 December 2026. Check them again before any release, because they can change.

## Measurement plan

- Metric 1 (must be zero): leakage count, the number of retrieved passages or cited sources a test user may not open, over every test user and question.
- Metric 2: nDCG@10 per user against relevance labels restricted to the documents that user may open.
- Metric 3: empty-answer rate for questions where an allowed relevant document exists.
- Baseline: search everything, then filter the top 10 by rights (post-filtering). Expected difference shows in metric 3; both must score zero on metric 1.
- Every run writes its settings, versions and scores to `results/`, and the figures on the public page are copied from those files only.

## Layout

- `src/permission_aware_rag/`: the package.
- `scripts/`: one script per stage, runnable from the command line.
- `tests/`: unit tests for checks, graders and metrics.
- `results/`: results files from finished runs.

## Licence

MIT. See `LICENSE`. Datasets and models keep their own licences, listed above.
