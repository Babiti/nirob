# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
import json

import pytest

from nirob import crypto
from nirob.crypto import VaultError
from nirob.store import Store, StoreError


def test_roundtrip_and_plaintext_never_on_disk(store):
    with store.open() as ledger:
        ledger.add_manual("My secret preference is UK spelling.")
    raw = store.vault_path.read_bytes()
    assert raw.startswith(crypto.MAGIC)
    assert b"UK spelling" not in raw and b"Sage" not in raw
    with store.open() as ledger:
        assert ledger.entries[0]["content"] == "My secret preference is UK spelling."


def test_config_holds_no_secrets(store):
    config = json.loads(store.config_path.read_text("utf-8"))
    assert set(config) == {"format", "ledger_id", "key_source", "vault"}


def test_wrong_passphrase_fails(store, monkeypatch):
    with pytest.raises(VaultError):
        with store.open(lambda: "wrong passphrase!!"):
            pass


def test_tampered_vault_fails(store):
    blob = bytearray(store.vault_path.read_bytes())
    blob[-5] ^= 0x01
    store.vault_path.write_bytes(bytes(blob))
    with pytest.raises(VaultError):
        with store.open():
            pass


def test_tampered_header_fails(store):
    blob = bytearray(store.vault_path.read_bytes())
    blob[12] ^= 0x01  # inside the salt, which is bound as associated data
    store.vault_path.write_bytes(bytes(blob))
    with pytest.raises(VaultError):
        with store.open():
            pass


def test_nonce_changes_every_write(store):
    with store.open() as ledger:
        ledger.add_manual("Use UK spelling.")
    first = store.vault_path.read_bytes()
    with store.open() as ledger:
        ledger.add_manual("Keep paragraphs short.")
    second = store.vault_path.read_bytes()
    assert first[26:38] != second[26:38]


def test_unchanged_ledger_is_not_rewritten(store):
    before = store.vault_path.read_bytes()
    with store.open() as ledger:
        ledger.active()
    assert store.vault_path.read_bytes() == before


def test_cannot_create_twice(store):
    with pytest.raises(StoreError):
        store.create("Again", key_source="passphrase", passphrase="another long passphrase")


def test_short_passphrase_refused(tmp_path):
    with pytest.raises(StoreError):
        Store(tmp_path).create("Sage", key_source="passphrase", passphrase="short")


def test_lock_is_released_after_error(store):
    with pytest.raises(RuntimeError):
        with store.open():
            raise RuntimeError("boom")
    assert not (store.home / "ledger.lock").exists()
    with store.open():
        pass


def test_keychain_key_source(tmp_path, monkeypatch):
    import keyring
    from keyring.backend import KeyringBackend

    class Memory(KeyringBackend):
        priority = 1
        data: dict = {}

        def set_password(self, service, username, password):
            self.data[(service, username)] = password

        def get_password(self, service, username):
            return self.data.get((service, username))

        def delete_password(self, service, username):
            self.data.pop((service, username), None)

    keyring.set_keyring(Memory())
    store = Store(tmp_path / "kc")
    store.create("Sage", key_source="keychain")
    with store.open() as ledger:
        ledger.add_manual("Use UK spelling.")
    with store.open() as ledger:
        assert len(ledger.entries) == 1
    store.destroy()
    assert Memory.data == {}
