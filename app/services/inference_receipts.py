"""Ed25519-signed, short-lived receipts for trusted UAIA inference ingestion."""
import base64
import hashlib
import json
import os
import time
import uuid
from typing import Any, Dict

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _private_key() -> Ed25519PrivateKey:
    raw = os.environ.get("GAIA_UAIA_RECEIPT_PRIVATE_KEY", "").strip()
    if not raw:
        raise RuntimeError("GAIA_UAIA_RECEIPT_PRIVATE_KEY is not configured")
    if raw.startswith("-----BEGIN"):
        key = serialization.load_pem_private_key(raw.encode(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise RuntimeError("UAIA receipt key must be Ed25519")
        return key
    decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    if len(decoded) != 32:
        raise RuntimeError("UAIA Ed25519 private key must decode to 32 raw bytes or PEM")
    return Ed25519PrivateKey.from_private_bytes(decoded)


def signing_key_status() -> Dict[str, Any]:
    """Return safe readiness metadata without exposing private key material."""
    configured = bool(os.environ.get("GAIA_UAIA_RECEIPT_PRIVATE_KEY", "").strip())
    if not configured:
        return {"configured": False, "valid": False, "algorithm": "Ed25519"}
    try:
        _private_key()
    except Exception:
        return {"configured": True, "valid": False, "algorithm": "Ed25519"}
    return {"configured": True, "valid": True, "algorithm": "Ed25519"}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def canonical_result_json(result: Dict[str, Any]) -> str:
    return canonical_json(result).decode('utf-8')


def issue_receipt(*, user_id: str, case_id: str, evidence_id: str,
                  specialist_id: str, result: Dict[str, Any]) -> str:
    now = int(time.time())
    claims = {
        "v": 1, "iss": "gaia-api", "jti": str(uuid.uuid4()),
        "sub": user_id, "case_id": case_id, "evidence_id": evidence_id,
        "specialist_id": specialist_id, "iat": now, "exp": now + 300,
        "result_sha256": hashlib.sha256(canonical_json(result)).hexdigest(),
    }
    body = _b64(canonical_json(claims))
    signature = _private_key().sign(body.encode("ascii"))
    return body + "." + _b64(signature)


def verify_receipt(token: str, *, user_id: str, result: Dict[str, Any] | str) -> Dict[str, Any]:
    try:
        body, signature = token.split(".", 1)
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        _private_key().public_key().verify(
            base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)),
            body.encode("ascii"),
        )
    except Exception as exc:
        raise ValueError("Invalid inference receipt signature") from exc
    now = int(time.time())
    if claims.get("iss") != "gaia-api" or claims.get("v") != 1:
        raise ValueError("Unsupported inference receipt")
    if claims.get("sub") != user_id:
        raise ValueError("Inference receipt belongs to another user")
    if not isinstance(claims.get("iat"), int) or not isinstance(claims.get("exp"), int):
        raise ValueError("Invalid receipt timestamps")
    if claims["iat"] > now + 30 or claims["exp"] < now or claims["exp"] - claims["iat"] > 300:
        raise ValueError("Inference receipt expired or outside its validity window")
    raw_result = result.encode("utf-8") if isinstance(result, str) else canonical_json(result)
    digest = hashlib.sha256(raw_result).hexdigest()
    if digest != claims.get("result_sha256"):
        raise ValueError("Inference result does not match signed receipt")
    return claims
