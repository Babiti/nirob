# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""Encryption at rest.

The vault is one file: a fixed header followed by AES-256-GCM ciphertext. The header is
bound to the ciphertext as associated data, so changing either one makes decryption fail.

Two key sources are supported:

* ``keychain``: a random 256-bit key kept in the operating system's credential store
  (Windows Credential Manager, macOS Keychain, Secret Service on Linux);
* ``passphrase``: a key derived from a passphrase with scrypt. The salt and cost are in
  the header.

Layout::

    magic    8 bytes   b"NIROBV1\\0"
    kdf      1 byte    1 = keychain, 2 = scrypt passphrase
    log2_n   1 byte    scrypt cost (0 for keychain)
    salt     16 bytes  scrypt salt (zeros for keychain)
    nonce    12 bytes  fresh for every write
    data     rest      ciphertext and 16-byte tag
"""

from __future__ import annotations

import base64
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"NIROBV1\0"
KDF_KEYCHAIN = 1
KDF_SCRYPT = 2
DEFAULT_LOG2_N = 17  # scrypt N = 131072, r = 8, p = 1: about 128 MiB and a fraction of a second
KEYRING_SERVICE = "nirob"
_HEADER_LEN = len(MAGIC) + 1 + 1 + 16 + 12


class VaultError(Exception):
    """The vault could not be read or written."""


class KeySpec:
    """Everything needed to turn a key source into the 256-bit data key."""

    def __init__(self, kdf: int, key: bytes, salt: bytes = b"\0" * 16, log2_n: int = 0):
        if len(key) != 32:
            raise VaultError("the data key must be 32 bytes")
        self.kdf = kdf
        self.key = key
        self.salt = salt
        self.log2_n = log2_n


def derive_passphrase_key(passphrase: str, salt: bytes, log2_n: int) -> bytes:
    if not passphrase:
        raise VaultError("the passphrase is empty")
    if not 14 <= log2_n <= 22:
        raise VaultError("scrypt cost out of range")
    kdf = Scrypt(salt=salt, length=32, n=2**log2_n, r=8, p=1)
    return kdf.derive(passphrase.encode("utf-8"))


def new_passphrase_key(passphrase: str, log2_n: int = DEFAULT_LOG2_N) -> KeySpec:
    salt = secrets.token_bytes(16)
    return KeySpec(KDF_SCRYPT, derive_passphrase_key(passphrase, salt, log2_n), salt, log2_n)


def new_keychain_key(ledger_id: str) -> KeySpec:
    import keyring

    key = secrets.token_bytes(32)
    try:
        keyring.set_password(KEYRING_SERVICE, ledger_id, base64.b64encode(key).decode("ascii"))
    except Exception as exc:  # keyring raises backend-specific errors
        raise VaultError(f"could not save the key in the system keychain: {exc}") from exc
    return KeySpec(KDF_KEYCHAIN, key)


def load_keychain_key(ledger_id: str) -> bytes:
    import keyring

    try:
        stored = keyring.get_password(KEYRING_SERVICE, ledger_id)
    except Exception as exc:
        raise VaultError(f"could not read the key from the system keychain: {exc}") from exc
    if not stored:
        raise VaultError("the ledger key is not in this device's keychain")
    return base64.b64decode(stored)


def delete_keychain_key(ledger_id: str) -> None:
    import keyring

    try:
        keyring.delete_password(KEYRING_SERVICE, ledger_id)
    except Exception:  # noqa: S110 - best effort cleanup
        pass


def read_header(blob: bytes) -> tuple[int, int, bytes]:
    if len(blob) < _HEADER_LEN + 16 or not blob.startswith(MAGIC):
        raise VaultError("this is not a NiroB vault, or it is damaged")
    kdf = blob[8]
    log2_n = blob[9]
    salt = blob[10:26]
    if kdf not in (KDF_KEYCHAIN, KDF_SCRYPT):
        raise VaultError("unknown key type in vault header")
    return kdf, log2_n, salt


def encrypt(plaintext: bytes, spec: KeySpec) -> bytes:
    nonce = secrets.token_bytes(12)
    header = MAGIC + bytes([spec.kdf, spec.log2_n]) + spec.salt + nonce
    return header + AESGCM(spec.key).encrypt(nonce, plaintext, header)


def decrypt(blob: bytes, key: bytes) -> bytes:
    read_header(blob)
    header = blob[:_HEADER_LEN]
    nonce = blob[_HEADER_LEN - 12 : _HEADER_LEN]
    try:
        return AESGCM(key).decrypt(nonce, blob[_HEADER_LEN:], header)
    except InvalidTag as exc:
        raise VaultError(
            "could not decrypt the ledger: wrong key or passphrase, or the file was changed"
        ) from exc


def write_atomic(path: str, data: bytes) -> None:
    """Write to a temporary file in the same folder, flush it, then replace the target."""
    folder = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{secrets.token_hex(4)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
