"""Server-side Android Google Play Integrity Standard API verification.

The client-supplied token is opaque. This service sends it to Google's
decodeIntegrityToken endpoint using a backend-only service-account credential,
then validates request binding, freshness, app identity, signing certificate,
and device verdict. It never trusts decoded client-side JSON.
"""
import base64
import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Any

import jwt
import requests


TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/playintegrity"
_API_ROOT = "https://playintegrity.googleapis.com/v1"
_lock = threading.Lock()
_cached_access_token: tuple[str, float] | None = None


class PlayIntegrityUnavailable(RuntimeError):
    pass


class PlayIntegrityRejected(ValueError):
    pass


@dataclass(frozen=True)
class PlayIntegrityResult:
    package_name: str
    certificate_sha256_digest: str
    app_recognition_verdict: str
    device_recognition_verdict: tuple[str, ...]
    app_licensing_verdict: str | None
    timestamp_ms: int
    request_hash: str


def build_bioid_request_hash(*, user_id: str, session_id: str, nonce_hash_hex: str) -> str:
    if not user_id or not session_id or len(nonce_hash_hex) != 64:
        raise PlayIntegrityRejected("Invalid BioID attestation binding.")
    try:
        bytes.fromhex(nonce_hash_hex)
    except ValueError as exc:
        raise PlayIntegrityRejected("Invalid session nonce digest.") from exc
    message = f"darkmoorai-bioid-android-v1|{user_id}|{session_id}|{nonce_hash_hex}".encode()
    digest = hashlib.sha256(message).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _service_account_info() -> dict[str, Any]:
    raw = os.environ.get("BIOID_GOOGLE_SERVICE_ACCOUNT_JSON", "")
    if not raw:
        raise PlayIntegrityUnavailable("Google Play Integrity credentials are not configured.")
    try:
        info = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise PlayIntegrityUnavailable("Google Play Integrity credentials are invalid.") from exc
    if not all(info.get(k) for k in ("client_email", "private_key", "token_uri")):
        raise PlayIntegrityUnavailable("Google Play Integrity service-account fields are incomplete.")
    if info["token_uri"] != TOKEN_URL:
        raise PlayIntegrityUnavailable("Unexpected Google OAuth token endpoint.")
    return info


def _google_access_token() -> str:
    global _cached_access_token
    now = time.time()
    with _lock:
        if _cached_access_token and _cached_access_token[1] - 60 > now:
            return _cached_access_token[0]
        info = _service_account_info()
        assertion = jwt.encode(
            {
                "iss": info["client_email"],
                "scope": SCOPE,
                "aud": TOKEN_URL,
                "iat": int(now),
                "exp": int(now) + 300,
            },
            info["private_key"],
            algorithm="RS256",
        )
        try:
            response = requests.post(
                TOKEN_URL,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
                timeout=10,
            )
            response.raise_for_status()
            body = response.json()
            token = body["access_token"]
            expires_in = int(body.get("expires_in", 3600))
            if not token or expires_in < 120:
                raise ValueError("Invalid OAuth token response.")
        except Exception as exc:
            raise PlayIntegrityUnavailable("Google OAuth token exchange failed.") from exc
        _cached_access_token = (token, now + expires_in)
        return token


def validate_decoded_payload(
    payload: dict[str, Any], *, expected_package_name: str,
    expected_request_hash: str, allowed_certificate_digests: set[str],
    now_ms: int | None = None, max_age_ms: int = 120_000,
    require_licensed: bool = True,
) -> PlayIntegrityResult:
    if not isinstance(payload, dict):
        raise PlayIntegrityRejected("Google returned an invalid integrity payload.")
    request = payload.get("requestDetails") or {}
    app = payload.get("appIntegrity") or {}
    device = payload.get("deviceIntegrity") or {}
    account = payload.get("accountDetails") or {}

    if request.get("requestPackageName") != expected_package_name:
        raise PlayIntegrityRejected("Android request package binding failed.")
    if request.get("requestHash") != expected_request_hash:
        raise PlayIntegrityRejected("Android request hash does not match this BioID session.")
    try:
        timestamp_ms = int(request.get("timestampMillis"))
    except (TypeError, ValueError):
        raise PlayIntegrityRejected("Google attestation timestamp is invalid.")
    current_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    age = current_ms - timestamp_ms
    if age < -10_000 or age > max_age_ms:
        raise PlayIntegrityRejected("Google attestation is stale or from the future.")

    if app.get("appRecognitionVerdict") != "PLAY_RECOGNIZED":
        raise PlayIntegrityRejected("Android application is not Play-recognized.")
    if app.get("packageName") != expected_package_name:
        raise PlayIntegrityRejected("Android application package mismatch.")
    certs = app.get("certificateSha256Digest") or []
    matching_certs = sorted(set(certs).intersection(allowed_certificate_digests))
    if not matching_certs:
        raise PlayIntegrityRejected("Android signing certificate is not allowlisted.")

    device_verdicts = device.get("deviceRecognitionVerdict") or []
    if "MEETS_DEVICE_INTEGRITY" not in device_verdicts:
        raise PlayIntegrityRejected("Android device integrity requirements were not met.")
    licensing = account.get("appLicensingVerdict")
    if require_licensed and licensing != "LICENSED":
        raise PlayIntegrityRejected("Google Play app licensing verdict is not LICENSED.")
    testing = payload.get("testingDetails") or {}
    if testing.get("isTestingResponse") is True:
        raise PlayIntegrityRejected("Static testing verdicts cannot verify production identity.")

    return PlayIntegrityResult(
        package_name=expected_package_name,
        certificate_sha256_digest=matching_certs[0],
        app_recognition_verdict="PLAY_RECOGNIZED",
        device_recognition_verdict=tuple(sorted(set(device_verdicts))),
        app_licensing_verdict=licensing,
        timestamp_ms=timestamp_ms,
        request_hash=expected_request_hash,
    )


def decode_and_verify_play_integrity(
    integrity_token: str, *, expected_request_hash: str,
) -> PlayIntegrityResult:
    if not isinstance(integrity_token, str) or not 20 <= len(integrity_token) <= 20000:
        raise PlayIntegrityRejected("A valid bounded Android integrity token is required.")
    package_name = os.environ.get("BIOID_ANDROID_PACKAGE_NAME", "").strip()
    allowed_certs = {
        item.strip() for item in os.environ.get("BIOID_ANDROID_CERT_SHA256", "").split(",")
        if item.strip()
    }
    if not package_name or not allowed_certs:
        raise PlayIntegrityUnavailable("Android package identity and signing certificate allowlist are not configured.")
    try:
        response = requests.post(
            f"{_API_ROOT}/{package_name}:decodeIntegrityToken",
            headers={"Authorization": f"Bearer {_google_access_token()}"},
            json={"integrityToken": integrity_token},
            timeout=15,
        )
        if response.status_code in (400, 401, 403, 404):
            raise PlayIntegrityRejected("Google rejected the Android integrity token.")
        response.raise_for_status()
        body = response.json()
        payload = body.get("tokenPayloadExternal")
        return validate_decoded_payload(
            payload,
            expected_package_name=package_name,
            expected_request_hash=expected_request_hash,
            allowed_certificate_digests=allowed_certs,
            require_licensed=os.environ.get("BIOID_ANDROID_REQUIRE_LICENSED", "true").lower() == "true",
        )
    except PlayIntegrityRejected:
        raise
    except requests.RequestException as exc:
        raise PlayIntegrityUnavailable("Google Play Integrity service is temporarily unavailable.") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise PlayIntegrityRejected("Google returned an unreadable integrity response.") from exc
