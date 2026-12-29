import io

import pytest
from PIL import Image

from app.services.agricultural_dataset_acquisition import (
    DatasetAcquisitionError,
    verify_staged_dataset,
)


def png_bytes(color):
    stream = io.BytesIO()
    Image.new("RGB", (16, 12), color).save(stream, format="PNG")
    return stream.getvalue()


def staging(samples):
    return {
        "schema_version": "gaia.dataset-acquisition-staging.v1",
        "dataset_id": "test-dataset",
        "version": "1.0",
        "release_id": "publisher-release-1",
        "source_url": "https://publisher.example/dataset",
        "rights_review": {
            "status": "approved_for_internal_evaluation",
            "reviewer": "qualified-reviewer",
            "reviewed_at": "2026-12-29",
            "permitted_use": "internal research evaluation only",
            "license_id": "CC-BY-4.0",
            "evidence_url": "https://publisher.example/license",
        },
        "samples": samples,
    }


def samples():
    return [
        {"sample_id": "a", "path": "a.png", "split": "train", "group_id": "farm-a"},
        {"sample_id": "b", "path": "b.png", "split": "validation", "group_id": "farm-b"},
        {"sample_id": "c", "path": "c.png", "split": "test", "group_id": "farm-c"},
    ]


def test_hashes_and_decodes_images_and_reports_non_acceptance(tmp_path):
    for name, color in [("a.png", "red"), ("b.png", "green"), ("c.png", "blue")]:
        (tmp_path / name).write_bytes(png_bytes(color))
    report = verify_staged_dataset(tmp_path, staging(samples()))
    assert report["audit"]["status"] == "integrity_checks_passed_not_dataset_accepted"
    assert report["audit"]["sample_count"] == 3
    assert report["audit"]["unique_image_sha256_count"] == 3
    assert all(len(item["sha256"]) == 64 for item in report["samples"])
    assert report["audit"]["labels_independently_verified"] is False


def test_refuses_without_explicit_rights_review(tmp_path):
    data = staging(samples())
    data["rights_review"]["status"] = "pending"
    with pytest.raises(DatasetAcquisitionError, match="Rights review"):
        verify_staged_dataset(tmp_path, data)


def test_rejects_exact_duplicate_bytes_even_if_different_paths(tmp_path):
    payload = png_bytes("red")
    for name in ("a.png", "b.png", "c.png"):
        (tmp_path / name).write_bytes(payload if name != "c.png" else png_bytes("blue"))
    with pytest.raises(DatasetAcquisitionError, match="Exact duplicate"):
        verify_staged_dataset(tmp_path, staging(samples()))


def test_rejects_group_leakage_across_splits(tmp_path):
    for name, color in [("a.png", "red"), ("b.png", "green"), ("c.png", "blue")]:
        (tmp_path / name).write_bytes(png_bytes(color))
    data = staging(samples())
    data["samples"][1]["group_id"] = "farm-a"
    with pytest.raises(DatasetAcquisitionError, match="Group leakage"):
        verify_staged_dataset(tmp_path, data)


def test_rejects_path_traversal_and_corrupt_image(tmp_path):
    for name, color in [("a.png", "red"), ("b.png", "green"), ("c.png", "blue")]:
        (tmp_path / name).write_bytes(png_bytes(color))
    data = staging(samples())
    data["samples"][0]["path"] = "../outside.png"
    with pytest.raises(DatasetAcquisitionError, match="cannot traverse"):
        verify_staged_dataset(tmp_path, data)
    data = staging(samples())
    (tmp_path / "b.png").write_bytes(b"not an image")
    with pytest.raises(DatasetAcquisitionError, match="corrupt"):
        verify_staged_dataset(tmp_path, data)
