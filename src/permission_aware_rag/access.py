"""An invented company: departments, folders, users and who may open what. Seeded, so every run builds the same."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

DEPARTMENTS = ["research", "clinical", "regulatory", "sales", "finance", "legal", "people", "engineering"]
ALL_STAFF = "g:all-staff"


@dataclass
class AccessModel:
    folders: dict[str, list[str]]  # folder -> principals allowed (group ids "g:..." or user ids "u:...")
    users: dict[str, list[str]]  # user id -> group ids, as the sign-in system reports them
    doc_folder: dict[str, str] = field(default_factory=dict)

    def principals(self, user: str) -> list[str]:
        """What the application puts in the session: the user id and the user's groups."""
        return [user, *self.users[user]]

    def acl(self, doc_id: str) -> list[str]:
        return self.folders[self.doc_folder[doc_id]]

    def can_open(self, user: str, doc_id: str) -> bool:
        return bool(set(self.principals(user)) & set(self.acl(doc_id)))

    def allowed_docs(self, user: str) -> set[str]:
        mine = set(self.principals(user))
        return {d for d, f in self.doc_folder.items() if mine & set(self.folders[f])}


def build(doc_ids: list[str], n_users: int, seed: int) -> AccessModel:
    rng = random.Random(seed)
    users: dict[str, list[str]] = {}
    for i in range(n_users):
        depts = rng.sample(DEPARTMENTS, 2 if rng.random() < 0.3 else 1)
        users[f"u:{i:03d}"] = [ALL_STAFF, *(f"g:{d}" for d in sorted(depts))]

    folders: dict[str, list[str]] = {}
    for i in range(3):
        folders[f"company-{i}"] = [ALL_STAFF]
    for d in DEPARTMENTS:
        for i in range(2):
            acl = [f"g:{d}"]
            if rng.random() < 0.35:
                acl.append(f"g:{rng.choice([x for x in DEPARTMENTS if x != d])}")
            folders[f"{d}-{i}"] = sorted(acl)
    user_ids = sorted(users)
    for i in range(5):
        folders[f"restricted-{i}"] = sorted(rng.sample(user_ids, rng.randint(2, 4)))

    names = sorted(folders)
    doc_folder = {d: rng.choice(names) for d in sorted(doc_ids)}
    return AccessModel(folders=folders, users=users, doc_folder=doc_folder)


def revoke_group(model: AccessModel, folder: str, group: str) -> AccessModel:
    """A copy of the model with one group removed from one folder, as a source system change would do."""
    folders = {f: [p for p in acl if not (f == folder and p == group)] for f, acl in model.folders.items()}
    return AccessModel(folders=folders, users=model.users, doc_folder=model.doc_folder)
