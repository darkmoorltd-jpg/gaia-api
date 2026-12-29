# GAIA V3.4.2 — Agricultural Dataset Discovery Pipeline

**Status:** Initial research register committed; no dataset accepted and no model artifact verified.  
**Research date:** 2026-12-29.

## Purpose

Create an auditable shortlist for five visual detection/segmentation needs: plant organs, visible lesion-like regions, insect bodies, weeds, and visible pest damage. Discovery is not dataset acceptance. A public page, search result, dataset card, or model demo is not proof of rights, label quality, or deployment suitability.

## Initial candidate register

The machine-readable register is `data/research_candidates/agricultural_dataset_candidates.v1.json`.

| Candidate | Primary use | Evidence reported | Key blocker |
|---|---|---:|---|
| PlantSeg | Visible lesion-like regions | 11,458 images; disease-area masks; 115 disease categories | License evidence conflicts across records; non-commercial terms reported; image-level rights audit |
| IP102 | Insect bodies | 75,222 images; 102 classes; 18,976 box-annotated images | Academic-use statement; commercial permission required |
| LeAF Pest Detection | Insect bodies | 35,982 images; 3,580 classes; YOLO boxes | Portal license link and per-image iNaturalist rights not adjudicated |
| CottonWeedDet12 | Weeds | 5,648 images; 12 classes; 9,370 boxes | U.S. cotton domain; verify exact release license |
| ImageWeeds (field_peas) | Weeds | Portal displays 70 sample images and 5 weed taxa | Small displayed sample; full-release counts/splits need audit |
| Weed Crop Detection | Crop/weed | 1,120 images; 17,693 boxes; 13 categories | Mirror shows one train split; recover original split and rights |
| PlantDoc | Plant/disease visual challenge set | 2,585 images; 29 classes; derivative reports 8,600 boxes | Web-sourced images; original image rights and box semantics need verification |
| Senckenberg plant-organ herbarium scans | Plant organs | Six organ classes; masks and polygon annotations | Herbarium domain mismatch and license unverified |

The numbers above are publisher/portal-reported discovery metadata, not independently recounted totals. Recompute all counts after obtaining the exact release. Do not merge datasets until class ontology, duplicate identity, capture context, and rights are harmonized.

## Coverage gaps

- **Visible pest damage:** no qualified candidate yet. An insect bounding box does not label damage; a lesion mask does not prove pest causation.
- **Nigeria/West Africa:** no candidate yet establishes representative, expert-reviewed coverage across Nigerian crops, regions, seasons, phones, and farm conditions.
- **Plant organs:** herbarium scans are not a substitute for live-plant field video.
- **Model artifacts:** none verified. No ONNX weight file has an independently checked license, exact release identity, file signature, byte size, or recomputed SHA-256. Detector selection is blocked.

## Mandatory admission work for each dataset

1. Obtain exact publisher release and complete license text. Review image-level third-party rights, commercial use, redistribution, attribution, derivatives, and geographic restrictions.
2. Download only from the canonical publisher or explicitly approved host. Record exact release, URL, retrieval time, byte size, file hash, and archive inventory.
3. Recompute image count, class counts, annotation counts, dimensions, corruption rate, and annotation-format validity from bytes.
4. Inspect representative samples manually. Verify that boxes/masks mean the intended visual target and are not merely class labels or leaf-level boxes.
5. Detect exact and perceptual duplicates; group by original plant, farm, capture session, source URL and collector before splitting.
6. Audit label quality with independent annotators and qualified adjudication. Record ambiguity, occlusion, unobservable examples and inter-annotator agreement.
7. Document crop, cultivar where available, country, region, season, growth stage, device, capture distance and lighting. Mark missing metadata explicitly.
8. Create a frozen train/validation/test manifest. Keep farm/session/source groups isolated. Reserve geographic and seasonal holdouts when data allows.
9. Only after all gates pass, create a GAIA dataset manifest and submit it for human acceptance.

## Model artifact discovery

Model discovery remains a separate register and gate. A model candidate must have:
- canonical repository and immutable release/commit;
- exact ONNX artifact URL and SHA-256 recomputed from downloaded bytes;
- explicit model license and dependency/runtime licenses;
- input/output tensor contract, preprocessing, class map and task;
- supported hardware/runtime and reproducible inference adapter;
- provenance and permission for commercial use.

No model is admitted because it appears in a paper, repository, benchmark chart, or DeepSeek response. Do not download arbitrary model URLs: use a host allowlist, HTTPS-only transport, redirect validation, byte caps, content-type and file-signature checks, and malware/archive safety controls.

## DeepSeek's permitted role

DeepSeek can help extract metadata from supplied trusted sources and propose annotations. It cannot:
- invent source URLs or license terms;
- certify commercial permission;
- accept a dataset;
- mark labels as ground truth;
- admit or select a detector;
- replace independent expert annotation or artifact hashing.

The discovery validator deliberately rejects license clearance, dataset acceptance, and model verification claims.

## Immediate next actions

1. Resolve PlantSeg's authoritative release/license discrepancy and IP102 commercial permissions.
2. Obtain the LeAF and Weed-AI release license files and inspect per-image rights.
3. Download a small, legally cleared sample from each high-priority source; calculate hashes and inspect annotations.
4. Find a Nigeria/West Africa field-capture partner to build a consented expert-labelled holdout set, especially for cassava, maize, rice and cocoa.
5. Start a separate ONNX model-artifact shortlist only after the dataset ontology and target runtime are fixed.

## References

- PlantSeg Zenodo record: https://zenodo.org/records/14935094
- PlantSeg Scientific Data paper: https://www.nature.com/articles/s41597-025-06513-4
- IP102 author project page: https://mmcheng.net/ip102/
- IP102 source repository: https://github.com/xpwu95/IP102
- LeAF Pest Detection portal: https://data.aifarms.org/view/leaf_pest_detection
- Weed-AI CottonWeedDet12: https://weed-ai.sydney.edu.au/datasets/2c14915b-0827-4b65-9908-d2a6df0d48f3
- Weed-AI ImageWeeds field_peas: https://weed-ai.sydney.edu.au/datasets/1807b958-5002-4133-aba3-7a757a690a44
- Project AgML Weed Crop Detection: https://huggingface.co/datasets/Project-AgML/weed_crop_detection
- Original PlantDoc repository: https://github.com/pratikkayal/PlantDoc-Dataset
- Senckenberg plant-organ dataset: https://dataportal.senckenberg.de/dataset/plant-organ-segmentation-images-and-annotations-on-digitized-herbarium-scans

**Important:** this is a discovery register, not a procurement, licensing, acceptance, benchmark, or model-selection decision.
