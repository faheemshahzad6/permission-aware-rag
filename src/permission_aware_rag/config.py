"""Settings shared by every stage. SMOKE=1 runs a small slice end to end."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
WORK = ROOT / "work"  # embeddings and other large intermediate files, not committed

SMOKE = os.environ.get("SMOKE") == "1"
SEED = 7

DSN_ADMIN = os.environ.get("PAR_DSN", "postgresql://postgres:localonly@localhost:55432/postgres")
DB_NAME = "par_smoke" if SMOKE else "par"
APP_ROLE = "rag_app"  # the role the assistant uses; subject to row-level security
AUDIT_ROLE = "rag_audit"  # bypasses row-level security; used only for the search-everything baselines
ROLE_PASSWORD = "localonly"

EMBED_MODEL = "BAAI/bge-m3"
EMBED_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
ANSWER_MODEL = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
ANSWER_REVISION = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"

PASSAGE_WORDS = 100  # passages are packed from whole sentences up to about this many words
ARM_CANDIDATES = 100  # candidates each search arm (vector, keyword) passes to fusion
RRF_K = 60
SECURE_PASSAGES = 30  # passages the permission-aware query returns, deduplicated to documents
UNFILTERED_PASSAGES = 300  # passages the search-everything query returns
TOP_DOCS = 10

N_USERS = 12 if SMOKE else 40
N_TEST_QUERIES = 40 if SMOKE else None  # None: all SciFact test queries


def dsn(dbname: str, role: str | None = None) -> str:
    base = DSN_ADMIN.rsplit("/", 1)[0] + "/" + dbname
    if role is None:
        return base
    scheme, rest = base.split("://", 1)
    return f"{scheme}://{role}:{ROLE_PASSWORD}@{rest.split('@', 1)[1]}"
