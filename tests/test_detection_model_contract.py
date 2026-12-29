import hashlib
import pytest

from app.services.detection_model_contract import (
    DetectionModelContractError,
    admit_detection_model,
    validate_detector_output,
)


def fixture():
    artifact = b"fake-onnx-artifact-for-contract-test"
    manifest = {
        "schema_version": "gaia.detection-model.v1",
        "model_id": "gaia-agri-detector",
        "model_version": "0.1.0",
        "format": "onnx",
        "task": "object_detection",
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
        "input": {
            "width": 640,
            "height": 640,
            "layout": "NCHW",
            "color_space": "RGB",
            "dtype": "float32",
            "normalization": {"mean": [0, 0, 0], "std": [1, 1, 1]},
        },
        "classes": [
            {"class_id": 0, "name": "leaf", "domain": "plant_structure"},
            {"class_id": 1, "name": "insect", "domain": "insect"},
            {"class_id": 2, "name": "lesion_like_region", "domain": "plant_surface"},
        ],
    }
    return manifest, artifact


def test_admits_manifest_only_when_artifact_digest_matches():
    manifest, artifact = fixture()
    admitted = admit_detection_model(manifest, artifact)
    assert admitted["admission_status"] == "manifest_and_artifact_verified_runtime_not_verified"
    assert admitted["artifact_sha256"] == hashlib.sha256(artifact).hexdigest()
    assert admitted["diagnostic_scope"] == "visible_object_or_region_only"


def test_rejects_tampered_artifact():
    manifest, artifact = fixture()
    with pytest.raises(DetectionModelContractError, match="digest"):
        admit_detection_model(manifest, artifact + b"tamper")


@pytest.mark.parametrize("change", [
    {"format": "pt"},
    {"task": "disease_diagnosis"},
    {"schema_version": "wrong"},
])
def test_rejects_unsupported_manifest(change):
    manifest, artifact = fixture()
    manifest.update(change)
    with pytest.raises(DetectionModelContractError):
        admit_detection_model(manifest, artifact)


def test_rejects_duplicate_class_ids_and_unsupported_domains():
    manifest, artifact = fixture()
    manifest["classes"].append({"class_id": 0, "name": "leaf_two", "domain": "plant_structure"})
    with pytest.raises(DetectionModelContractError, match="unique"):
        admit_detection_model(manifest, artifact)
    manifest, artifact = fixture()
    manifest["classes"][0]["domain"] = "medical_diagnosis"
    with pytest.raises(DetectionModelContractError, match="domain"):
        admit_detection_model(manifest, artifact)


def test_maps_detection_to_declared_visual_class_and_keeps_tracking_unset():
    manifest, artifact = fixture()
    admitted = admit_detection_model(manifest, artifact)
    result = validate_detector_output(
        admitted,
        source_image_sha256="b" * 64,
        image_width=1920,
        image_height=1080,
        frame_index=3,
        timestamp_ms=6000,
        detections=[{"class_id": 2, "bbox_normalized_xyxy": [0.1, 0.2, 0.6, 0.7], "score": 0.91}],
    )
    detection = result["detections"][0]
    assert detection["label"] == "lesion_like_region"
    assert detection["confidence_semantics"] == "detector_score_only_not_diagnostic_probability"
    assert detection["tracking_status"] == "not_established"
    assert result["frame"]["timestamp_ms"] == 6000


def test_rejects_unknown_class_and_invalid_geometry():
    manifest, artifact = fixture()
    admitted = admit_detection_model(manifest, artifact)
    common = dict(
        admitted_model=admitted,
        source_image_sha256="b" * 64,
        image_width=640,
        image_height=480,
        frame_index=0,
        timestamp_ms=None,
    )
    with pytest.raises(DetectionModelContractError, match="undeclared"):
        validate_detector_output(**common, detections=[
            {"class_id": 99, "bbox_normalized_xyxy": [0, 0, 1, 1], "score": 0.9}
        ])
    with pytest.raises(DetectionModelContractError, match="outside"):
        validate_detector_output(**common, detections=[
            {"class_id": 0, "bbox_normalized_xyxy": [-0.1, 0, 1, 1], "score": 0.9}
        ])


def test_rejects_invalid_scores_and_unadmitted_model():
    manifest, artifact = fixture()
    admitted = admit_detection_model(manifest, artifact)
    args = dict(
        admitted_model=admitted,
        source_image_sha256="b" * 64,
        image_width=640,
        image_height=480,
        frame_index=0,
        timestamp_ms=None,
        detections=[{"class_id": 0, "bbox_normalized_xyxy": [0, 0, 1, 1], "score": 1.2}],
    )
    with pytest.raises(DetectionModelContractError, match="score"):
        validate_detector_output(**args)
    args["admitted_model"] = {**admitted, "admission_status": "runtime_verified"}
    with pytest.raises(DetectionModelContractError, match="admitted"):
        validate_detector_output(**args)
