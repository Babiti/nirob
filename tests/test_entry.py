# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path

import jsonschema
import pytest

from nirob.entry import EntryError, new_entry, revise, validate_entry, verify_chain, version_hash
from nirob.util import canonical_json, new_ulid

SCHEMA = json.loads(
    (Path(__file__).parents[1] / "schema" / "ledger-entry.schema.json").read_text("utf-8")
)


def make(content="Use UK spelling.", **kw):
    kw.setdefault("trigger", "manual")
    kw.setdefault("origin", "user_typed")
    kw.setdefault("verified_origin", True)
    return new_entry(content, "style", **kw)


def test_new_entry_matches_schema():
    entry = make()
    jsonschema.validate(entry, SCHEMA)
    assert validate_entry(entry) == []
    assert entry["current"]["prev_hash"] is None


def test_ulid_shape_and_uniqueness():
    ids = {new_ulid() for _ in range(1000)}
    assert len(ids) == 1000
    assert all(len(i) == 26 for i in ids)


def test_hash_uses_canonical_json():
    expected = canonical_json(
        {"content": "x", "changed_at": "2026-12-18T10:00:00Z", "prev_hash": None}
    )
    assert expected == b'{"changed_at":"2026-12-18T10:00:00Z","content":"x","prev_hash":null}'
    assert version_hash("x", "2026-12-18T10:00:00Z", None).startswith("sha256:")


@pytest.mark.parametrize("window", [2, 3])
def test_version_window_and_reanchoring(window):
    entry = make("v0")
    for number in range(1, 6):
        revise(entry, f"v{number}", window, at=f"2026-12-18T10:0{number}:00Z")
        assert len(entry["previous_versions"]) <= window
        assert verify_chain(entry) == []
        jsonschema.validate(entry, SCHEMA)
    assert entry["content"] == "v5"
    assert [v["content"] for v in entry["previous_versions"]] == [
        f"v{n}" for n in range(4, 4 - window, -1)
    ]
    assert entry["previous_versions"][-1]["prev_hash"] is None


def test_unchanged_content_is_not_a_new_version():
    entry = make()
    assert revise(entry, entry["content"], 3) is False
    assert entry["previous_versions"] == []


def test_tampering_is_detected():
    entry = make("v0")
    revise(entry, "v1", 3)
    entry["previous_versions"][0]["content"] = "something else"
    assert verify_chain(entry)
    entry = make("v0")
    entry["content"] = "edited at top level only"
    assert "content does not match current version" in verify_chain(entry)


@pytest.mark.parametrize("origin", ["web", "file", "tool_output", "model_output"])
def test_untrusted_origins_cannot_note_or_repeat(origin):
    for trigger in ("note", "repeat"):
        with pytest.raises(EntryError):
            make(trigger=trigger, origin=origin)
