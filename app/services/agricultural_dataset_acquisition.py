"""Local dataset acquisition integrity checks for GAIA.

This module audits an already obtained, locally staged dataset. It never
downloads, extracts, accepts, or licenses a dataset. Rights approval is a
mandatory human-supplied gate before any file is read.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from PIL import Image, UnidentifiedImageError

STAGING_SCHEMA = "gaia.dataset-acquisition-staging.v1"
REPORT_SCHEMA = "gaia.dataset-acquisition-report.v1"
SPLITS = {"train", "validation", "test"}
IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
MAX_SAMPLES = 100_000
MAX_IMAGE_BYTES = 25 * 1024 * 1024


class DatasetAcquisitionError(ValueError):
    """Staged dataset failed provenance, integrity, or split checks."""


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DatasetAcquisitionError(f"{field} is required")
    return value.strip()


def _https(value: Any, field: str) -> str:
    url = _required_text(value, field)
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise DatasetAcquisitionError(f"{field} must be an HTTPS URL")
    return url


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_staged_dataset(root: str | Path, staging: dict[str, Any]) -> dict[str, Any]:
    """Verify staged image bytes and group-safe splits; produce an audit report.

    The caller is responsible for obtaining lawful access and safe extraction.
    This function refuses to process samples unless a named reviewer has
    explicitly approved the stated use against a license evidence URL.
    """
    if not isinstance(staging, dict) or staging.get("schema_version") != STAGING_SCHEMA:
        raise DatasetAcquisitionError("Unsupported staging manifest schema")

    dataset_id = _required_text(staging.get("dataset_id"), "dataset_id")
    version = _required_text(staging.get("version"), "version")
    source_url = _https(staging.get("source_url"), "source_url")
    release_id = _required_text(staging.get("release_id"), "release_id")

    rights = staging.get("rights_review")
    if not isinstance(rights, dict) or rights.get("status") != "approved_for_internal_evaluation":
        raise DatasetAcquisitionError("Rights review must approve internal evaluation before acquisition audit")
    reviewer = _required_text(rights.get("reviewer"), "rights_review.reviewer")
    reviewed_at = _required_text(rights.get("reviewed_at"), "rights_review.reviewed_at")
    permitted_use = _required_text(rights.get("permitted_use"), "rights_review.permitted_use")
    license_id = _required_text(rights.get("license_id"), "rights_review.license_id")
    license_evidence_url = _https(rights.get("evidence_url"), "rights_review.evidence_url")

    base = Path(root).resolve(strict=True)
    if not base.is_dir():
        raise DatasetAcquisitionError("Dataset root must be a directory")
    samples = staging.get("samples")
    if not isinstance(samples, list) or not samples or len(samples) > MAX_SAMPLES:
        raise DatasetAcquisitionError(f"samples must contain 1..{MAX_SAMPLES} entries")

    ids: set[str] = set()
    digest_to_sample: dict[str, str] = {}
    group_splits: dict[str, str] = {}
    split_counts = {name: 0 for name in SPLITS}
    formats: dict[str, int] = {}
    total_bytes = 0
    audited: list[dict[str, Any]] = []

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise DatasetAcquisitionError(f"samples[{index}] must be an object")
        sample_id = _required_text(sample.get("sample_id"), f"samples[{index}].sample_id")
        if sample_id in ids:
            raise DatasetAcquisitionError(f"Duplicate sample_id: {sample_id}")
        ids.add(sample_id)
        split = sample.get("split")
        if split not in SPLITS:
            raise DatasetAcquisitionError(f"{sample_id}: split must be train, validation, or test")
        split_counts[split] += 1
        group_id = _required_text(sample.get("group_id"), f"{sample_id}.group_id")
        previous = group_splits.get(group_id)
        if previous is not None and previous != split:
            raise DatasetAcquisitionError(f"Group leakage: {group_id} occurs in {previous} and {split}")
        group_splits[group_id] = split

        relative = _required_text(sample.get("path"), f"{sample_id}.path")
        rel_path = Path(relative)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            raise DatasetAcquisitionError(f"{sample_id}: path must be relative and cannot traverse directories")
        path = base / rel_path
        cursor = base
        for component in rel_path.parts:
            cursor = cursor / component
            if cursor.is_symlink():
                raise DatasetAcquisitionError(f"{sample_id}: symlinked image paths are not allowed")
        try:
            resolved = path.resolve(strict=True)
        except FileNotFoundError as exc:
            raise DatasetAcquisitionError(f"{sample_id}: image file is missing") from exc
        if base not in resolved.parents or not resolved.is_file():
            raise DatasetAcquisitionError(f"{sample_id}: image path escapes dataset root or is not a file")
        size = resolved.stat().st_size
        if size <= 0 or size > MAX_IMAGE_BYTES:
            raise DatasetAcquisitionError(f"{sample_id}: image size must be 1..{MAX_IMAGE_BYTES} bytes")
        try:
            with Image.open(resolved) as image:
                image_format = image.format
                width, height = image.size
                if width * height > 50_000_000:
                    raise DatasetAcquisitionError(f"{sample_id}: image exceeds 50 megapixel safety limit")
                image.verify()
            if image_format not in IMAGE_FORMATS or width < 2 or height < 2:
                raise DatasetAcquisitionError(f"{sample_id}: unsupported image format or dimensions")
            # Reopen and force decode: verify() alone does not decode every pixel.
            with Image.open(resolved) as image:
                image.load()
                if image.format != image_format:
                    raise DatasetAcquisitionError(f"{sample_id}: inconsistent image format")
        except (UnidentifiedImageError, OSError) as exc:
            raise DatasetAcquisitionError(f"{sample_id}: corrupt or undecodable image") from exc

        digest = _sha256(resolved)
        if digest in digest_to_sample:
            raise DatasetAcquisitionError(
                f"Exact duplicate image bytes: {sample_id} duplicates {digest_to_sample[digest]}"
            )
        digest_to_sample[digest] = sample_id
        total_bytes += size
        formats[image_format] = formats.get(image_format, 0) + 1
        audited.append({
            "sample_id": sample_id,
            "relative_path": rel_path.as_posix(),
            "split": split,
            "group_id": group_id,
            "sha256": digest,
            "bytes": size,
            "width": width,
            "height": height,
            "format": image_format,
        })

    if any(split_counts[name] == 0 for name in SPLITS):
        raise DatasetAcquisitionError("Train, validation, and test splits must all be non-empty")

    return {
        "schema_version": REPORT_SCHEMA,
        "dataset": {
            "dataset_id": dataset_id,
            "version": version,
            "release_id": release_id,
            "source_url": source_url,
            "license_id": license_id,
            "license_evidence_url": license_evidence_url,
            "rights_review": {
                "status": "approved_for_internal_evaluation",
                "reviewer": reviewer,
                "reviewed_at": reviewed_at,
                "permitted_use": permitted_use,
            },
        },
        "audit": {
            "status": "integrity_checks_passed_not_dataset_accepted",
            "sample_count": len(audited),
            "split_counts": split_counts,
            "unique_group_count": len(group_splits),
            "unique_image_sha256_count": len(digest_to_sample),
            "total_image_bytes": total_bytes,
            "formats": formats,
            "exact_duplicate_count": 0,
            "group_split_leakage": False,
            "labels_independently_verified": False,
            "near_duplicate_audit": "not_performed",
            "geographic_representativeness": "not_established",
        },
        "samples": audited,
        "limitations": [
            "This report does not accept the dataset or establish scientific label correctness.",
            "Rights approval is supplied by a human reviewer and is not legal advice or independently adjudicated here.",
            "Near-duplicate/perceptual duplicate detection is not performed.",
            "Group isolation is only as reliable as the supplied group_id values.",
            "Archive extraction safety and source archive checksum must be handled before this audit.",
        ],
    }
