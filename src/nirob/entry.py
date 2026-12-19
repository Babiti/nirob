# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""Ledger entries, their bounded version history and the hash chain (spec sections 3-4)."""

from __future__ import annotations

import copy
from typing import Any

from nirob.util import canonical_json, new_ulid, now, sha256_tag

CATEGORIES = ("instruction", "context", "style", "prompt", "playbook", "correction")
STATUSES = ("active", "superseded", "archived")
SENSITIVITIES = ("public", "personal", "confidential", "restricted")
TRIGGERS = ("note", "repeat", "manual", "import")
ORIGINS = ("user_typed", "user_pasted", "file", "web", "tool_output", "model_output")
UNTRUSTED_ORIGINS = ("file", "web", "tool_output", "model_output")

Entry = dict[str, Any]
Version = dict[str, Any]


class EntryError(ValueError):
    """An entry or a change to one breaks the ledger format rules."""


def version_hash(content: str, changed_at: str, prev_hash: str | None) -> str:
    payload = {"content": content, "changed_at": changed_at, "prev_hash": prev_hash}
    return sha256_tag(canonical_json(payload))


def make_version(content: str, changed_at: str, prev_hash: str | None) -> Version:
    return {
        "content": content,
        "changed_at": changed_at,
        "prev_hash": prev_hash,
        "hash": version_hash(content, changed_at, prev_hash),
    }


def new_entry(
    content: str,
    category: str,
    *,
    trigger: str,
    origin: str,
    verified_origin: bool,
    tool: str = "nirob-app",
    sensitivity: str = "personal",
    models: list[str] | None = None,
    projects: list[str] | None = None,
    confirmations: int = 1,
    supersedes: str | None = None,
    at: str | None = None,
) -> Entry:
    _check_choice("category", category, CATEGORIES)
    _check_choice("trigger", trigger, TRIGGERS)
    _check_choice("origin", origin, ORIGINS)
    _check_choice("sensitivity", sensitivity, SENSITIVITIES)
    if trigger in ("note", "repeat") and origin in UNTRUSTED_ORIGINS:
        # Spec 5: web, file, tool and model text never creates entries by note or repeat.
        raise EntryError(f"a {trigger} cannot come from {origin} text")
    if not content.strip():
        raise EntryError("content is empty")
    at = at or now()
    return {
        "id": new_ulid(),
        "category": category,
        "content": content,
        "status": "active",
        "sensitivity": sensitivity,
        "scope": {"models": list(models or ["*"]), "projects": list(projects or [])},
        "source": {
            "tool": tool,
            "conversation_ref": None,
            "trigger": trigger,
            "origin": origin,
            "verified_origin": verified_origin,
        },
        "confirmations": max(1, confirmations),
        "use_count": 0,
        "created_at": at,
        "updated_at": at,
        "current": make_version(content, at, None),
        "previous_versions": [],
        "supersedes": supersedes,
    }


def rechain(entry: Entry) -> None:
    """Recompute every hash from the oldest kept version up to ``current``.

    The oldest kept version is the anchor (``prev_hash`` null). Changing any
    hash changes every newer one, so the whole chain is rebuilt in order.
    """
    chain = list(reversed(entry["previous_versions"])) + [entry["current"]]
    prev: str | None = None
    for version in chain:
        version["prev_hash"] = prev
        version["hash"] = version_hash(version["content"], version["changed_at"], prev)
        prev = version["hash"]


def revise(entry: Entry, content: str, window: int, at: str | None = None) -> bool:
    """Change an entry's wording, keeping at most ``window`` earlier versions.

    Returns False (and changes nothing) when the content is unchanged.
    """
    if window not in (2, 3):
        raise EntryError("version_window must be 2 or 3")
    if not content.strip():
        raise EntryError("content is empty")
    if content == entry["current"]["content"]:
        return False
    at = at or now()
    previous = [entry["current"], *entry["previous_versions"]]
    dropped = len(previous) > window
    entry["previous_versions"] = previous[:window]
    entry["current"] = make_version(content, at, entry["previous_versions"][0]["hash"])
    if dropped:
        rechain(entry)  # re-anchor on the new oldest version
    entry["content"] = content
    entry["updated_at"] = at
    return True


def verify_chain(entry: Entry) -> list[str]:
    """Return a list of problems; empty means the chain and top-level content agree."""
    problems = []
    chain = list(reversed(entry.get("previous_versions", []))) + [entry["current"]]
    prev: str | None = None
    for index, version in enumerate(chain):
        label = "current" if index == len(chain) - 1 else f"version {len(chain) - 1 - index}"
        if version.get("prev_hash") != prev:
            problems.append(f"{label}: prev_hash does not link to the older version")
        expected = version_hash(version["content"], version["changed_at"], version.get("prev_hash"))
        if version.get("hash") != expected:
            problems.append(f"{label}: hash does not match its content")
        prev = version.get("hash")
    if entry.get("content") != entry["current"]["content"]:
        problems.append("content does not match current version")
    return problems


def validate_entry(entry: Entry, window: int = 3) -> list[str]:
    """Structural checks that mirror schema/ledger-entry.schema.json."""
    problems = []
    required = (
        "id",
        "category",
        "content",
        "status",
        "sensitivity",
        "scope",
        "source",
        "confirmations",
        "use_count",
        "created_at",
        "updated_at",
        "current",
        "previous_versions",
        "supersedes",
    )
    for key in required:
        if key not in entry:
            problems.append(f"missing {key}")
    if problems:
        return problems
    for key, allowed in (
        ("category", CATEGORIES),
        ("status", STATUSES),
        ("sensitivity", SENSITIVITIES),
    ):
        if entry[key] not in allowed:
            problems.append(f"{key} {entry[key]!r} is not one of {', '.join(allowed)}")
    source = entry["source"]
    if source.get("trigger") not in TRIGGERS:
        problems.append("source.trigger is not valid")
    if source.get("origin") not in ORIGINS:
        problems.append("source.origin is not valid")
    if not isinstance(source.get("verified_origin"), bool):
        problems.append("source.verified_origin must be true or false")
    if not entry["scope"].get("models"):
        problems.append("scope.models must list at least one model")
    if len(entry["previous_versions"]) > window:
        problems.append(f"more than {window} previous versions")
    problems.extend(verify_chain(entry))
    return problems


def clone(entry: Entry) -> Entry:
    return copy.deepcopy(entry)


def _check_choice(name: str, value: str, allowed: tuple[str, ...]) -> None:
    if value not in allowed:
        raise EntryError(f"{name} must be one of {', '.join(allowed)}, not {value!r}")
