# GAIA V3.4.3 — Dataset Acquisition and Integrity Verification

**Implementation status:** local staging auditor and test coverage added. No external dataset bytes have been downloaded into this repository, no dataset has been accepted, and no model artifact has been admitted.

## What this gate does

`app/services/agricultural_dataset_acquisition.py` audits an already acquired and safely extracted local image directory. It requires a staging manifest that identifies the exact publisher release and includes an explicit human rights review for the intended internal-evaluation use.

The verifier:
- requires HTTPS source and license-evidence URLs;
- requires reviewer identity, review date, license identifier and permitted use;
- accepts JPEG, PNG and WebP only;
- enforces per-image size limits and a sample-count cap;
- rejects absolute paths, traversal, symlinks, missing files and files escaping the dataset root;
- verifies and fully decodes image bytes;
- computes SHA-256 from the actual image bytes;
- rejects exact duplicate images;
- rejects group IDs crossing train/validation/test splits;
- requires non-empty train, validation and test splits;
- emits a machine-readable audit report with explicit limitations.

Run:

```bash
python scripts/verify_agricultural_dataset_acquisition.py \
  --root /path/to/extracted/dataset \
  --manifest /path/to/staging-manifest.json \
  --output /path/to/acquisition-report.json
```

The tool does not fetch remote URLs, extract archives, approve rights, validate annotation semantics, detect perceptual duplicates, establish geographic representativeness, or accept a dataset. The group split check is only as good as the source group IDs supplied in the staging manifest.

## Staging manifest contract

Minimum shape:

```json
{
  "schema_version": "gaia.dataset-acquisition-staging.v1",
  "dataset_id": "publisher-dataset-id",
  "version": "exact-release-version",
  "release_id": "immutable-publisher-release-id",
  "source_url": "https://publisher.example/release",
  "rights_review": {
    "status": "approved_for_internal_evaluation",
    "reviewer": "named-human-reviewer",
    "reviewed_at": "2026-12-29",
    "permitted_use": "internal research evaluation only",
    "license_id": "SPDX-or-publisher-license-identifier",
    "evidence_url": "https://publisher.example/license"
  },
  "samples": [
    {
      "sample_id": "stable-source-id",
      "path": "images/image_0001.jpg",
      "split": "train",
      "group_id": "farm-or-capture-session-id"
    }
  ]
}
```

Do not set rights approval based on a search result or an AI summary. A human reviewer must read the applicable license and assess source-image rights and intended use. For commercial product development, obtain explicit permission where the license or source rights do not clearly allow it.

## Corrections to V3.4.2 discovery assumptions

Primary-source pages now clarify material restrictions:
- **LeAF Pest Detection** explicitly states CC BY-NC 4.0, 35,982 images, 3,580 classes and YOLO boxes. It is not cleared for commercial GAIA use under that license without a separate permission basis.
- **CottonWeedDet12** Zenodo record is a 28.6 GB release; a third-party catalog identifies CC BY-NC 4.0, while the Weed-AI portal links CC BY 4.0. This discrepancy must be resolved against the actual publisher release/license and source-image rights. Treat it as not cleared.
- **IP102** upstream README states free for academic use and asks other users to contact the author. Commercial permission remains unresolved.
- **PlantSeg** Zenodo record has a 1.7 GB ZIP and an explicit Rights/License field; the exact license value and per-image reuse terms must be captured from the release record and article metadata before use.

This reinforces why dataset acquisition must be gated on a human rights review, not a candidate registry string. No candidate should be marked commercially cleared based on this correction note.

## Security and operational boundaries

- Do not download or extract arbitrary archives in the API request path.
- Use a controlled acquisition environment with outbound host allowlists, TLS validation, redirect restrictions, archive path traversal protection, decompression limits and malware scanning.
- Keep raw third-party datasets outside Git and outside public application storage unless their terms explicitly allow redistribution.
- Preserve source archive SHA-256, file inventory, retrieval timestamp and publisher release ID in the acquisition record.
- Preserve image-level source IDs, attribution, license and provenance when available.
- Do not merge source datasets before ontology mapping, rights review, duplicate analysis and group-safe split design.
- A successful byte-integrity audit is not label validation or dataset acceptance.

## Research references

- PlantSeg Zenodo release: https://zenodo.org/records/14935094
- PlantSeg Scientific Data paper: https://www.nature.com/articles/s41597-025-06513-4
- IP102 upstream repository and usage statement: https://github.com/xpwu95/IP102
- LeAF dataset and license: https://data.aifarms.org/download/leaf_pest_detection
- LeAF metadata: https://data.aifarms.org/croissant/leaf_pest_detection
- CottonWeedDet12 Zenodo release: https://zenodo.org/records/7535814
- Weed-AI dataset page: https://weed-ai.sydney.edu.au/datasets/2c14915b-0827-4b65-9908-d2a6df0d48f3
