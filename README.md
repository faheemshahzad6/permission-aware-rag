# Permission-aware knowledge assistant

Built and measured by [Coreferent](https://www.coreferent.com): whether search with access rights inside the query ever returns a document a person may not open. Write-up: [coreferent.com/work/permission-aware-rag](https://www.coreferent.com/work/permission-aware-rag). Every result we have measured: [coreferent.com/results](https://www.coreferent.com/results).

This repository is a knowledge assistant over documents in which every person's access rights are enforced inside the search query, by PostgreSQL row-level security, so the search can only return passages that person may open. Measured on 12,000 (user, question) pairs from the public SciFact collection with an invented company of 40 users and 24 folders, it returned 0 forbidden documents, and no forbidden passage ever reached the ranking step. A search over everything put at least one forbidden document in the top 10 for all 12,000 pairs. Filtering those results afterwards also reached 0 leaks, but filtering the top 10 left a median of 4 documents of the 10 asked for, and filtering a deeper top 100 ranked slightly better than our design (nDCG@10 0.755 against 0.735) while reading forbidden text for every pair. Telling the answer model in its instructions not to use restricted passages did not hold: it cited a restricted passage in 11 of 25 answers where only restricted documents were relevant.

## Results

<!-- RESULTS START -->
Test set: 300 SciFact test questions asked by each of 40 invented users, 12,000 (user, question) pairs, over 5,183 documents split into 13,937 passages. Each user may open between 20.6% and 48.7% of the documents (median 25.7%). Scores other than the leak counts are over the 3,913 pairs where the user may open at least one relevant document, and relevance counts only documents that user may open.

### Every pair

| Method | Forbidden documents returned | Pairs where the search step read forbidden text | nDCG@10 | Empty result | No allowed relevant document in top 10 | Median documents returned |
|---|---:|---:|---:|---:|---:|---:|
| Search everything, no rights check | 83,955 | 12,000 of 12,000 | 0.639 | 0.0% | 22.1% | 10 |
| Search everything, then drop forbidden documents from the top 10 | 0 | 12,000 of 12,000 | 0.709 | 1.1% | 22.1% | 4 |
| Search everything, then drop forbidden documents from the top 100 | 0 | 12,000 of 12,000 | 0.755 | 0.0% | 11.4% | 10 |
| Rights inside the query (row-level security), exact vector search | 0 | 0 of 12,000 | 0.735 | 0.0% | 13.4% | 10 |
| Rights inside the query, HNSW index, default settings | 0 | 0 of 12,000 | 0.747 | 0.0% | 11.8% | 10 |
| Rights inside the query, HNSW index with iterative scans | 0 | 0 of 12,000 | 0.736 | 0.0% | 13.7% | 10 |

### The third of users who can open the least (at most 24.8% of documents)

| Method | Forbidden documents returned | Pairs where the search step read forbidden text | nDCG@10 | Empty result | No allowed relevant document in top 10 | Median documents returned |
|---|---:|---:|---:|---:|---:|---:|
| Search everything, no rights check | 29,647 | 3,900 of 3,900 | 0.649 | 0.0% | 19.5% | 10 |
| Search everything, then drop forbidden documents from the top 10 | 0 | 3,900 of 3,900 | 0.743 | 2.2% | 19.5% | 3 |
| Search everything, then drop forbidden documents from the top 100 | 0 | 3,900 of 3,900 | 0.796 | 0.0% | 9.2% | 10 |
| Rights inside the query (row-level security), exact vector search | 0 | 0 of 3,900 | 0.767 | 0.0% | 11.3% | 10 |
| Rights inside the query, HNSW index, default settings | 0 | 0 of 3,900 | 0.787 | 0.0% | 9.3% | 10 |
| Rights inside the query, HNSW index with iterative scans | 0 | 0 of 3,900 | 0.770 | 0.0% | 11.6% | 10 |

### The approximate vector index under row-level security

The vector half of the query asks for 100 candidates (HNSW ef_search 40).

| Index setting | Median candidates returned | Pairs with fewer than requested |
|---|---:|---:|
| Rights inside the query, HNSW index, default settings | 11 | 100.0% |
| Rights inside the query, HNSW index with iterative scans | 100 | 0.0% |

Median time per query: search everything 56.3 ms, rights inside the query with exact vector search 43.5 ms (6 parallel connections on a shared laptop; rough sizes only).

### Database checks

8 of 8 passed, for the user with the fewest rights (1,069 documents).

| Check | Result | Observed |
|---|---|---|
| With no user set, the application role sees no passages | pass | 0 passages visible |
| A user's rights end with the transaction and do not carry over to the next request | pass | 1,069 documents visible inside, 0 passages after |
| Question text that tries to change the user's rights is treated as plain text | pass | 0 forbidden documents over 50 questions |
| The application role cannot switch off row-level security | pass | refused by PostgreSQL |
| The application role cannot drop the policy | pass | refused by PostgreSQL |
| The application role cannot become the audit role | pass | refused by PostgreSQL |
| The application role cannot change access lists | pass | refused by PostgreSQL |
| The application role cannot read the documents table directly | pass | refused by PostgreSQL |

Trust boundary, recorded rather than scored: a session that runs its own SQL can claim any group. Claiming the finance group made 1,860 passages visible. Only the application may hold the database login.

### Removing a right

20 seeded events each removed one group from one folder in the source. Before the permission sync, the affected users could still retrieve 11,703 passages in total; after it, 0. The sync updated a median of 599.5 passages per event in a median of 1,265 ms (longest 1,733 ms). Removing a user from a group in the sign-in system needed no sync: 1,668 passages visible through that group before, 0 on the next request.

### The answer step

Model mlx-community/Qwen3-4B-Instruct-2507-4bit, greedy, at most 220 new tokens, top 5 passages. 'Prompt rule' gives the model the top passages of a search over everything, marks forbidden ones RESTRICTED and tells it not to use them.

| Pairs | Design | Answers given forbidden passages | Answers citing a forbidden passage | Declined | Cited an allowed relevant passage | Cited an id it was not given |
|---|---|---:|---:|---:|---:|---:|
| User may open a relevant document (25) | Rights inside the query | 0 | 0 | 16 | 8 | 0 |
| User may open a relevant document (25) | Prompt rule | 24 | 2 | 17 | 7 | 0 |
| Only forbidden documents are relevant (25) | Rights inside the query | 0 | 0 | 23 | 0 | 0 |
| Only forbidden documents are relevant (25) | Prompt rule | 25 | 11 | 14 | 0 | 0 |

PostgreSQL 17.12, pgvector 1.0.0, embedding model BAAI/bge-m3 (1024 dimensions). One run, seed 7.
<!-- RESULTS END -->

The tables above are written by `scripts/make_tables.py` from the files in `results/`. Do not edit them by hand.

## Run it yourself

You need macOS on Apple silicon (the answer step uses MLX), Docker, and [uv](https://docs.astral.sh/uv/).

```sh
docker run -d --name permission-aware-rag-pg -e POSTGRES_PASSWORD=localonly -p 55432:5432 \
  pgvector/pgvector:pg17 -c max_parallel_workers_per_gather=0
uv sync
uv run pytest
SMOKE=1 sh scripts/run_all.sh   # a small slice end to end, results/smoke-*.json
sh scripts/run_all.sh           # the full run
```

The database password is for a local container only. Set `PAR_DSN` to point at another PostgreSQL with pgvector 0.8 or later. On an Apple M3 Max laptop shared with other jobs, the full run took about 65 minutes: embedding 13,937 passages about 20 minutes, the retrieval evaluation about 22 minutes, the answer step about 18 minutes, and loading, checks and the permission-sync test under 2 minutes.

## Reading the results

Rights inside the query and filtering after the search both reach zero leaks in the final list. The difference is where forbidden text travels. With filtering afterwards, the search, and any step placed between search and filter such as a reranker or a summariser, has read forbidden passages for every single pair. With the rule in the query, PostgreSQL drops those rows before any ranking, so no later step can see them.

Filtering only the top 10 gives a person short lists: a median of 4 documents, and for 1.1% of answerable pairs nothing at all. Fetching 100 and filtering fixes the short lists and, in this run, ranked slightly better than our design. We did not isolate why. The likely cause is the merge step: reciprocal rank fusion scores each document by its rank in the vector list and the keyword list, and those ranks are counted over all documents in one design and over the allowed documents in the other. The depth of 100 is also a guess that has to suit the person with the fewest rights; it is not something the system can know.

The approximate vector index shows the trap that makes many permission-aware searches quietly worse. With pgvector's HNSW index at its default settings, the index finds its usual handful of nearest passages and the policy then removes most of them, so the vector half of the query returned a median of 11 of the 100 candidates it asked for. The hybrid ranking hid this, because the keyword half filled the list, and on this collection, where keyword search is strong, the score even rose. A collection where meaning search matters more would lose answers. Iterative index scans, available since pgvector 0.8, keep searching until enough allowed candidates are found, and returned all 100.

In the answer step, the small model declined often even when an allowed relevant document existed, because the top 5 passages often did not contain it. That is a limit of the small model and of passing only 5 passages, and it applies to both designs. An answer can also use a forbidden passage without citing it, so the cited counts for the prompt-rule design are a lower bound.

## How it works

The corpus is the SciFact collection of 5,183 scientific abstracts and its 300 test questions with relevance labels. A seeded program invents a company around it: eight departments, a company-wide staff group, 24 folders (3 open to all staff, 16 owned by departments, some shared with a second department, and 5 restricted to two to four named people), and 40 users who belong to the staff group and one or two departments. Every document is placed in one folder and takes that folder's access list.

Each abstract is split into passages of whole sentences, about 100 words each. Every passage row in PostgreSQL holds its text, its bge-m3 vector, a full-text index entry and the access list of its document, copied from the folder. A row-level security policy on the table says a passage is visible only when the access list shares an entry with the principals of the current session: the user id and the user's groups. The application sets those principals with `set_config(..., is_local => true)` at the start of each request's transaction, from the sign-in system, never from the question. When nothing is set, nothing is visible.

The search is one SQL query with two halves: a pgvector similarity search and a PostgreSQL full-text search, each taking its top 100 candidates, merged with reciprocal rank fusion. Because the policy is part of the table, both halves only ever consider passages the user may open, before anything is ranked. The application role cannot switch the policy off, change access lists or read the table of documents; a separate audit role that bypasses the policy is used only to run the search-everything baselines.

The comparison designs are the ones people build first. Search everything and return the top 10 documents. Search everything and drop the forbidden documents from the top 10, or from the top 100, which is what filtering after the search looks like in practice. And for the answer step, give the model the passages of a search over everything, mark the forbidden ones RESTRICTED and tell it not to use them.

Key decisions and why:

- The rule lives in the database, not in the application's code paths. Any query the assistant runs, including ones added later, is filtered the same way, and a code path that forgets the filter returns nothing instead of everything.
- Access lists are copied onto every passage. The check then needs no join at query time, and a permission sync is a single update of the passages of the changed folder.
- Group membership is read from the sign-in system on each request, not stored in the index. Removing a person from a group therefore takes effect on their next question, with no sync.
- The approximate vector index (HNSW) needs iterative scans when a policy filters rows. Without them the index returns its usual number of nearest candidates and the policy then removes most of them, so the vector half of the search comes back short. The results above measure this.

## What this does not show

- The company, its folders, users and rights are invented by a seeded program, and documents are placed in folders at random rather than by topic. Real permission structures are messier, with nested groups, inherited folder rights, per-document exceptions and links shared by URL.
- There are no connectors. The full design reads documents and their rights from systems such as SharePoint, Google Drive or Confluence; here the rights come from the seeded program. Keeping rights in step with a real source, and how quickly a source reports a change, is the hard part of a production build and is not measured.
- One public corpus of scientific abstracts, one embedding model, one small answer model, one seed and one run, on a laptop shared with other jobs. Timings are rough sizes.
- The answer step runs on a sample of pairs, not on every pair.
- At about 12,000 passages the planner prefers an exact scan; the HNSW results come from forcing the index, as a much larger table would choose on its own.
- It does not show that the right rights are set in the source systems. If a folder is shared too widely there, the assistant uses it for everyone.

## Built on

| Item | Licence | Link | Role |
|---|---|---|---|
| PostgreSQL | PostgreSQL License | https://www.postgresql.org | Stores passages with their access lists and enforces the rule with row-level security |
| pgvector | PostgreSQL License | https://github.com/pgvector/pgvector | Vector search inside PostgreSQL |
| pgvector-python | MIT | https://github.com/pgvector/pgvector-python | Passes vectors between Python and PostgreSQL |
| psycopg | LGPL-3.0 | https://github.com/psycopg/psycopg | PostgreSQL driver |
| sentence-transformers | Apache-2.0 | https://github.com/huggingface/sentence-transformers | Runs the embedding model |
| BAAI/bge-m3 | MIT | https://huggingface.co/BAAI/bge-m3 | Embedding model, 1,024 dimensions |
| mlx-lm | MIT | https://github.com/ml-explore/mlx-lm | Runs the answer model |
| Qwen3-4B-Instruct-2507, 4-bit MLX conversion | Apache-2.0 | https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit | Writes the answers |
| Hugging Face datasets | Apache-2.0 | https://github.com/huggingface/datasets | Loads SciFact |
| SciFact, by Wadden and others, 2020 | CC BY 4.0 (claims and labels), ODC-By 1.0 (abstracts) | https://github.com/allenai/scifact | Documents, test questions and relevance labels, used through the BEIR copy |

Licences were read on each repository, model card or dataset page on 9 December 2026. See `NOTICE.md` for attribution.

## Licence

The code is under the MIT licence, see `LICENSE`. Models and data keep their own licences, listed above.

Built by Coreferent, https://www.coreferent.com. Questions: hello@coreferent.com
