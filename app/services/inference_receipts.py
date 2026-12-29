"""Ed25519-signed, short-lived UAIA receipts with explicit key IDs and rotation overlap."""
import base64
import hashlib
import json
import os
import time
import uuid
from typing import Any, Dict

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


ACTIVE_KID_ENV = "GAIA_UAIA_RECEIPT_ACTIVE_KID"
PUBLIC_KEYS_ENV = "GAIA_UAIA_RECEIPT_PUBLIC_KEYS_JSON"
LEGACY_PUBLIC_KEY_ENV = "GAIA_UAIA_RECEIPT_LEGACY_PUBLIC_KEY"
DEFAULT_KID = "legacy-v1"
MAX_RECEIPT_TTL_SECONDS = 300
CLOCK_SKEW_SECONDS = 30


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _decode_key_material(raw: str) -> bytes:
    value = raw.strip()
    if value.startswith("-----BEGIN"):
        return value.encode("utf-8")
    try:
        return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 Ed25519 key material") from exc


def _private_key() -> Ed25519PrivateKey:
    raw = os.environ.get("GAIA_UAIA_RECEIPT_PRIVATE_KEY", "").strip()
    if not raw:
        raise RuntimeError("GAIA_UAIA_RECEIPT_PRIVATE_KEY is not configured")
    material = _decode_key_material(raw)
    if material.startswith(b"-----BEGIN"):
        key = serialization.load_pem_private_key(material, password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise RuntimeError("UAIA receipt key must be Ed25519")
        return key
    if len(material) != 32:
        raise RuntimeError("UAIA Ed25519 private key must decode to 32 raw bytes or PEM")
    return Ed25519PrivateKey.from_private_bytes(material)


def _active_kid() -> str:
    kid = os.environ.get(ACTIVE_KID_ENV, DEFAULT_KID).strip()
    if not kid or len(kid) > 64 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for ch in kid):
        raise RuntimeError("UAIA receipt active key ID is invalid")
    return kid


def _load_public_key(raw: str) -> Ed25519PublicKey:
    material = _decode_key_material(raw)
    if material.startswith(b"-----BEGIN"):
        key = serialization.load_pem_public_key(material)
        if not isinstance(key, Ed25519PublicKey):
            raise ValueError("UAIA receipt public key must be Ed25519")
        return key
    if len(material) != 32:
        raise ValueError("UAIA Ed25519 public key must decode to 32 raw bytes or PEM")
    return Ed25519PublicKey.from_public_bytes(material)


def _public_key_ring() -> Dict[str, Ed25519PublicKey]:
    ring: Dict[str, Ed25519PublicKey] = {}
    raw_ring = os.environ.get(PUBLIC_KEYS_ENV, "").strip()
    if raw_ring:
        try:
            parsed = json.loads(raw_ring)
        except Exception as exc:
            raise RuntimeError("UAIA receipt public-key ring is malformed JSON") from exc
        if not isinstance(parsed, dict) or not parsed:
            raise RuntimeError("UAIA receipt public-key ring must be a non-empty object")
        for kid, material in parsed.items():
            if not isinstance(kid, str) or not kid or len(kid) > 64 or not isinstance(material, str):
                raise RuntimeError("UAIA receipt public-key ring entry is malformed")
            ring[kid] = _load_public_key(material)

    # The active private key's public half is always accepted, which supports
    # single-key deployments and a safe staged migration to an explicit ring.
    if os.environ.get("GAIA_UAIA_RECEIPT_PRIVATE_KEY", "").strip():
        active_public = _private_key().public_key()
        active_kid = _active_kid()
        existing = ring.get(active_kid)
        if existing is not None:
            left = existing.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
            right = active_public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
            if left != right:
                raise RuntimeError("Active receipt key ID conflicts with configured public-key ring")
        ring[active_kid] = active_public
    return ring


def signing_key_status() -> Dict[str, Any]:
    """Safe readiness metadata; never returns key material."""
    configured = bool(os.environ.get("GAIA_UAIA_RECEIPT_PRIVATE_KEY", "").strip())
    try:
        if not configured:
            return {"configured": False, "valid": False, "algorithm": "Ed25519",
                    "active_kid": None, "verifier_key_count": 0, "keyring_valid": False}
        _private_key()
        kid = _active_kid()
        ring = _public_key_ring()
        return {"configured": True, "valid": True, "algorithm": "Ed25519",
                "active_kid": kid, "verifier_key_count": len(ring), "keyring_valid": True}
    except Exception:
        return {"configured": configured, "valid": False, "algorithm": "Ed25519",
                "active_kid": None, "verifier_key_count": 0, "keyring_valid": False}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def canonical_result_json(result: Dict[str, Any]) -> str:
    return canonical_json(result).decode("utf-8")


def issue_receipt(*, user_id: str, case_id: str, evidence_id: str,
                  specialist_id: str, result: Dict[str, Any]) -> str:
    now = int(time.time())
    kid = _active_kid()
    claims = {
        "v": 2, "kid": kid, "iss": "gaia-api", "jti": str(uuid.uuid4()),
        "sub": user_id, "case_id": case_id, "evidence_id": evidence_id,
        "specialist_id": specialist_id, "iat": now, "exp": now + MAX_RECEIPT_TTL_SECONDS,
        "result_sha256": hashlib.sha256(canonical_json(result)).hexdigest(),
    }
    body = _b64(canonical_json(claims))
    signature = _private_key().sign(body.encode("ascii"))
    return body + "." + _b64(signature)


def verify_receipt(token: str, *, user_id: str, result: Dict[str, Any] | str) -> Dict[str, Any]:
    try:
        body, signature = token.split(".", 1)
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if not isinstance(claims, dict):
            raise ValueError("Receipt claims must be an object")
        version = claims.get("v")
        if version == 2:
            kid = claims.get("kid")
            if not isinstance(kid, str) or not kid:
                raise ValueError("Receipt key ID is missing")
            public_key = _public_key_ring().get(kid)
            if public_key is None:
                raise ValueError("Unknown inference receipt key ID")
        elif version == 1:
            # Legacy receipts had no KID. During rotation, retain their verifier
            # only through an explicitly configured legacy public key. If absent,
            # the active key's public half preserves same-key deployments.
            legacy = os.environ.get(LEGACY_PUBLIC_KEY_ENV, "").strip()
            if legacy:
                public_key = _load_public_key(legacy)
            elif os.environ.get("GAIA_UAIA_RECEIPT_PRIVATE_KEY", "").strip():
                public_key = _private_key().public_key()
            else:
                raise ValueError("Legacy receipt verification key is not configured")
        else:
            raise ValueError("Unsupported inference receipt")
        public_key.verify(
            base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)),
            body.encode("ascii"),
        )
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid inference receipt signature") from exc

    now = int(time.time())
    if claims.get("iss") != "gaia-api" or claims.get("v") not in (1, 2):
        raise ValueError("Unsupported inference receipt")
    if claims.get("sub") != user_id:
        raise ValueError("Inference receipt belongs to another user")
    if not isinstance(claims.get("iat"), int) or not isinstance(claims.get("exp"), int):
        raise ValueError("Invalid receipt timestamps")
    if claims["iat"] > now + CLOCK_SKEW_SECONDS or claims["exp"] < now or claims["exp"] - claims["iat"] > MAX_RECEIPT_TTL_SECONDS:
        raise ValueError("Inference receipt expired or outside its validity window")
    raw_result = result.encode("utf-8") if isinstance(result, str) else canonical_json(result)
    digest = hashlib.sha256(raw_result).hexdigest()
    if digest != claims.get("result_sha256"):
        raise ValueError("Inference result does not match signed receipt")
    return claims
