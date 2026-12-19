# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
import pytest

from nirob.ledger import Ledger, new_document
from nirob.store import Store

PASSPHRASE = "correct horse battery staple"


@pytest.fixture
def ledger() -> Ledger:
    return Ledger(new_document("Sage"))


@pytest.fixture
def store(tmp_path, monkeypatch) -> Store:
    monkeypatch.setenv("NIROB_PASSPHRASE", PASSPHRASE)
    store = Store(tmp_path / "home")
    store.create("Sage", key_source="passphrase", passphrase=PASSPHRASE, scrypt_log2_n=14)
    return store
