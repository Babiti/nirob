# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""Small helpers: timestamps, ULIDs and canonical JSON (RFC 8785)."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from datetime import datetime, timezone

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def now() -> str:
    """Current time as an RFC 3339 UTC timestamp with second precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def new_ulid() -> str:
    """A ULID: 48-bit millisecond timestamp plus 80 random bits, Crockford base32."""
    value = (int(time.time() * 1000) << 80) | secrets.randbits(80)
    chars = []
    for _ in range(26):
        chars.append(_CROCKFORD[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def canonical_json(obj: object) -> bytes:
    """JSON Canonicalization Scheme (RFC 8785) for the values NiroB hashes.

    NiroB only hashes objects whose values are strings, integers and null, with
    ASCII keys. For those, sorted keys, no whitespace and minimal escaping (what
    ``json.dumps`` produces with these options) match RFC 8785 exactly.
    """
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def sha256_tag(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()
