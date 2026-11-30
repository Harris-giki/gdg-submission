"""
Password protection shared with the frontend (frontend/lib/crypto.ts uses the same formats).

- Login passwords are hashed one-way with scrypt:   scrypt$N$r$p$<salt b64>$<hash b64>
- IRIS passwords are encrypted with AES-256-GCM:   enc:v1:<b64 of iv(12) | tag(16) | ciphertext>
  because the automation must recover them to log in to the IRIS portal.

The AES key is IRIS_ENCRYPTION_KEY (base64 of 32 random bytes). Losing it makes every
stored IRIS password unreadable.
"""

import base64
import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ENC_PREFIX = "enc:v1:"
SCRYPT_PREFIX = "scrypt$"
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, _SCRYPT_LEN = 16384, 8, 1, 64


def _key() -> bytes:
    raw = os.getenv("IRIS_ENCRYPTION_KEY")
    if not raw:
        raise ValueError("Missing IRIS_ENCRYPTION_KEY environment variable")
    key = base64.b64decode(raw)
    if len(key) != 32:
        raise ValueError("IRIS_ENCRYPTION_KEY must be base64 of exactly 32 bytes")
    return key


def is_encrypted(value: str) -> bool:
    return isinstance(value, str) and value.startswith(ENC_PREFIX)


def encrypt_secret(plaintext: str) -> str:
    iv = os.urandom(12)
    # cryptography returns ciphertext || tag; store iv | tag | ciphertext to match Node
    sealed = AESGCM(_key()).encrypt(iv, plaintext.encode("utf-8"), None)
    ciphertext, tag = sealed[:-16], sealed[-16:]
    return ENC_PREFIX + base64.b64encode(iv + tag + ciphertext).decode("ascii")


def decrypt_secret(value: str) -> str:
    """Decrypt an enc:v1 value; values stored before encryption existed pass through unchanged."""
    if not is_encrypted(value):
        return value
    blob = base64.b64decode(value[len(ENC_PREFIX):])
    iv, tag, ciphertext = blob[:12], blob[12:28], blob[28:]
    return AESGCM(_key()).decrypt(iv, ciphertext + tag, None).decode("utf-8")


def is_hashed(value: str) -> bool:
    return isinstance(value, str) and value.startswith(SCRYPT_PREFIX)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_LEN
    )
    return "$".join([
        "scrypt", str(_SCRYPT_N), str(_SCRYPT_R), str(_SCRYPT_P),
        base64.b64encode(salt).decode("ascii"), base64.b64encode(digest).decode("ascii"),
    ])


def verify_password(password: str, stored: str) -> bool:
    if not is_hashed(stored):
        return False
    _, n, r, p, salt_b64, hash_b64 = stored.split("$")
    expected = base64.b64decode(hash_b64)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=base64.b64decode(salt_b64),
        n=int(n), r=int(r), p=int(p), dklen=len(expected),
    )
    return hmac.compare_digest(digest, expected)
