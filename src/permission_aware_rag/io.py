"""Reading and writing the run's files. Results hold no local paths."""

from __future__ import annotations

import json
import platform
from importlib.metadata import version
from pathlib import Path
from typing import Any

from permission_aware_rag import config


def write_json(name: str, payload: dict[str, Any]) -> Path:
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    path = config.RESULTS / (f"smoke-{name}" if config.SMOKE else name)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n")
    return path


def read_json(name: str) -> dict[str, Any]:
    return json.loads((config.RESULTS / (f"smoke-{name}" if config.SMOKE else name)).read_text())


def work_path(name: str) -> Path:
    config.WORK.mkdir(parents=True, exist_ok=True)
    return config.WORK / (f"smoke-{name}" if config.SMOKE else name)


def environment() -> dict[str, str]:
    pkgs = ["torch", "sentence-transformers", "psycopg", "pgvector", "datasets", "mlx-lm", "numpy"]
    return {"python": platform.python_version(), "machine": platform.machine(),
            **{p: version(p) for p in pkgs}}
