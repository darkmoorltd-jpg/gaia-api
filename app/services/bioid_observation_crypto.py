"""Authenticated encryption for short-lived BioID temporal observations.

The key is supplied only by the backend environment. Ciphertext is stored in
the private BioID schema; raw frames are never stored. No fallback plaintext
mode exists.
"""
import base64
import json
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

AAD = b"darkmoorai-bioid-temporal-observation-v1"


class ObservationEncryptionUnavailable(RuntimeError):
    pass


def _key() -> bytes:
    encoded = os.getenv("BIOID_OBSERVATION_ENCRYPTION_KEY", "")
    if not encoded:
        raise ObservationEncryptionUnavailable("BioID observation key is not configured")
    try:
        key = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    except Exception as exc:
        raise ObservationEncryptionUnavailable("BioID observation key is malformed") from exc
    if len(key) != 32:
        raise ObservationEncryptionUnavailable("BioID observation key must decode to 32 bytes")
    return key


def encrypt_observation(observation: dict) -> bytes:
    try:
        payload = json.dumps(observation, separators=(",", ":"), allow_nan=False).encode("utf-8")
        nonce = secrets.token_bytes(12)
        return nonce + AESGCM(_key()).encrypt(nonce, payload, AAD)
    except ObservationEncryptionUnavailable:
        raise
    except Exception as exc:
        raise ObservationEncryptionUnavailable("BioID observation encryption failed") from exc


def decrypt_observation(ciphertext: bytes) -> dict:
    try:
        if not isinstance(ciphertext, bytes) or len(ciphertext) < 29:
            raise ValueError("invalid ciphertext")
        nonce, encrypted = ciphertext[:12], ciphertext[12:]
        payload = AESGCM(_key()).decrypt(nonce, encrypted, AAD)
        value = json.loads(payload.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("invalid observation")
        return value
    except ObservationEncryptionUnavailable:
        raise
    except Exception as exc:
        raise ObservationEncryptionUnavailable("BioID observation decryption failed") from exc
