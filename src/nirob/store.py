# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""Where the ledger lives on disk, and how it is unlocked, locked and saved.

Files in the NiroB home folder:

* ``config.json``: not secret. The ledger id, the key source and the vault file name.
* ``ledger.nirob``: the encrypted vault (see ``nirob.crypto``).
* ``ledger.lock``: present while a process is changing the vault.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from nirob import crypto
from nirob.ledger import Ledger, new_document

CONFIG_NAME = "config.json"
VAULT_NAME = "ledger.nirob"
LOCK_NAME = "ledger.lock"
LOCK_TIMEOUT = 10.0
LOCK_STALE = 60.0

PassphraseSource = Callable[[], str]


class StoreError(Exception):
    pass


def default_home() -> Path:
    override = os.environ.get("NIROB_HOME")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "NiroB"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "NiroB"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "nirob"


def env_passphrase() -> str:
    value = os.environ.get("NIROB_PASSPHRASE", "")
    if not value:
        raise StoreError(
            "this ledger is protected by a passphrase; set NIROB_PASSPHRASE or use a terminal"
        )
    return value


class Store:
    def __init__(self, home: Path | None = None):
        self.home = Path(home) if home else default_home()

    @property
    def config_path(self) -> Path:
        return self.home / CONFIG_NAME

    @property
    def vault_path(self) -> Path:
        return self.home / VAULT_NAME

    def exists(self) -> bool:
        return self.config_path.exists() and self.vault_path.exists()

    def config(self) -> dict:
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise StoreError("no ledger here yet; run 'nirob init' first") from exc
        if data.get("format") != "nirob-config":
            raise StoreError(f"{self.config_path} is not a NiroB config file")
        return data

    # --- creating --------------------------------------------------------------------------

    def create(
        self,
        tool_name: str,
        *,
        key_source: str,
        passphrase: str | None = None,
        version_window: int = 3,
        scrypt_log2_n: int = crypto.DEFAULT_LOG2_N,
    ) -> Ledger:
        if self.exists():
            raise StoreError(f"a ledger already exists in {self.home}")
        doc = new_document(tool_name, version_window)
        ledger_id = doc["ledger"]["ledger_id"]
        if key_source == "keychain":
            spec = crypto.new_keychain_key(ledger_id)
        elif key_source == "passphrase":
            if not passphrase or len(passphrase) < 12:
                raise StoreError("use a passphrase of at least 12 characters")
            spec = crypto.new_passphrase_key(passphrase, scrypt_log2_n)
        else:
            raise StoreError("key source must be keychain or passphrase")
        self.home.mkdir(parents=True, exist_ok=True)
        _restrict(self.home, folder=True)
        config = {
            "format": "nirob-config",
            "ledger_id": ledger_id,
            "key_source": key_source,
            "vault": VAULT_NAME,
        }
        crypto.write_atomic(str(self.config_path), json.dumps(config, indent=2).encode("utf-8"))
        self._write(doc, spec)
        return Ledger(doc)

    # --- opening ---------------------------------------------------------------------------

    @contextmanager
    def open(self, passphrase: PassphraseSource | None = None) -> Iterator[Ledger]:
        """Unlock the ledger, hold the lock while it is used, and save it if it changed."""
        config = self.config()
        # Get the key before taking the lock, so a slow passphrase prompt never holds it.
        # The key type, salt and cost never change after the ledger is created.
        kdf, log2_n, salt = crypto.read_header(self.vault_path.read_bytes())
        if kdf == crypto.KDF_KEYCHAIN:
            key = crypto.load_keychain_key(config["ledger_id"])
        else:
            source = passphrase or env_passphrase
            key = crypto.derive_passphrase_key(source(), salt, log2_n)
        with self._lock():
            blob = self.vault_path.read_bytes()
            if crypto.read_header(blob) != (kdf, log2_n, salt):
                raise StoreError("the vault changed its key while opening; try again")
            doc = json.loads(crypto.decrypt(blob, key).decode("utf-8"))
            if doc.get("ledger", {}).get("ledger_id") != config["ledger_id"]:
                raise StoreError("the vault does not belong to this config")
            ledger = Ledger(doc)
            yield ledger
            if ledger.changed:
                self._write(doc, crypto.KeySpec(kdf, key, salt, log2_n))

    def _write(self, doc: dict, spec: crypto.KeySpec) -> None:
        plaintext = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        crypto.write_atomic(str(self.vault_path), crypto.encrypt(plaintext, spec))
        _restrict(self.vault_path)

    @contextmanager
    def _lock(self) -> Iterator[None]:
        path = self.home / LOCK_NAME
        deadline = time.monotonic() + LOCK_TIMEOUT
        while True:
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.write(fd, str(os.getpid()).encode("ascii"))
                os.close(fd)
                break
            except FileExistsError as exc:
                try:
                    if time.time() - path.stat().st_mtime > LOCK_STALE:
                        path.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > deadline:
                    raise StoreError("the ledger is busy in another NiroB process") from exc
                time.sleep(0.05)
        try:
            yield
        finally:
            path.unlink(missing_ok=True)

    def destroy(self) -> None:
        """Delete the vault, the config and the keychain key. Cannot be undone."""
        config = self.config()
        if config.get("key_source") == "keychain":
            crypto.delete_keychain_key(config["ledger_id"])
        for path in (self.vault_path, self.config_path, self.home / LOCK_NAME):
            path.unlink(missing_ok=True)


def _restrict(path: Path, folder: bool = False) -> None:
    """Owner-only permissions where the platform supports them (POSIX)."""
    if os.name == "posix":
        os.chmod(path, 0o700 if folder else 0o600)
