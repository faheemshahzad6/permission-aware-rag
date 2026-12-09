"""Helpers shared by the stage scripts."""

import json

from permission_aware_rag import access, io


def load_access() -> access.AccessModel:
    raw = json.loads(io.work_path("access.json").read_text())
    return access.AccessModel(folders=raw["folders"], users=raw["users"], doc_folder=raw["doc_folder"])
