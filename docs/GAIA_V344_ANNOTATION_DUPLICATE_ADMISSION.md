# GAIA V3.4.4 — Annotation Validation, Duplicate Intelligence and Dataset Admission

## Scope

V3.4.4 adds deterministic annotation structure checks, canonical class mapping, perceptual duplicate candidate generation and a fail-closed dataset admission decision contract. It does not download datasets, establish copyright permission, certify scientific labels or train/select a detector.

## Annotation formats

### COCO
`parse_coco_annotations(payload, taxonomy)` validates unique image/category/annotation IDs, image dimensions, category mapping, image references, bounding boxes and polygon segmentation coordinates. COCO XYWH boxes and polygon points are normalized against the declared image dimensions.

### YOLO detection
`parse_yolo_annotations(text, image_width, image_height, taxonomy)` validates the five-field detection row `class x_center y_center width height`, where geometry is normalized to [0,1]. Class IDs must be explicitly mapped to GAIA's canonical taxonomy.

### Canonical taxonomy
A source class ID is not a GAIA class merely because its integer matches. Supply an explicit mapping from source IDs to stable canonical class slugs. Keep source taxonomy/version and mapping review in the dataset provenance record. Do not merge semantically different concepts (e.g. insect body, feeding damage, lesion-like region) into one class.

## Duplicate intelligence

V3.4.3 exact SHA-256 duplicates remain hard integrity failures. V3.4.4 adds 64-bit difference hash (dHash) candidates. Similarity is not identity: crops, lighting changes, repeated frames and visually similar leaves can produce false positives. Candidate pairs remain `pending_human_adjudication`; no pair is automatically removed or declared duplicate.

The initial threshold defaults to Hamming distance <= 4 and must be calibrated on a manually adjudicated sample. For large datasets, the current pairwise function is O(n²); production-scale use should replace it with indexed/perceptual-hash buckets or approximate-nearest-neighbour retrieval and retain exact candidate provenance.

## Dataset admission

`build_dataset_admission_report` blocks acceptance unless all gates pass:
1. Rights reviewer approves the exact intended use.
2. Annotation structure checks pass.
3. Qualified expert review approves label quality.
4. Every near-duplicate candidate is adjudicated.
5. Group-safe split review is approved.

This is an admission contract, not a magic quality certificate. Review objects must be backed by durable evidence, reviewer identity, timestamps, scope and audit records in a production integration. Current function validates required status/identity fields only; it does not authenticate reviewers or persist an audit trail.

## Explicit limitations

- Structural validity does not prove the box/mask points at the right object.
- The COCO parser validates polygon coordinate structure but does not rasterize masks or verify mask-to-box consistency.
- The YOLO parser supports detection boxes, not YOLO segmentation polygon rows.
- dHash is a candidate generator, not a semantic duplicate detector.
- Current near-duplicate comparison is pairwise O(n²), suitable only for bounded staging sets.
- No dataset has been admitted by this code merely by being committed.
- No independently reviewed annotation set, real duplicate adjudication, or geographic representativeness result is claimed.

## Tests

Run:

```bash
python -m pytest tests/test_agricultural_dataset_admission.py tests/test_agricultural_dataset_manifest.py tests/test_agricultural_dataset_acquisition.py -q
```

V3.4.4 output is a structured pre-admission assessment. Actual admission requires completed human reviews against the exact dataset release and declared use.
