# GAIA Agricultural Detector Evaluation Protocol

**Status:** Evaluation gate specification — not evidence of model performance  
**Applies to:** Crop/plant structure, visible lesion-like regions, insect bodies, weeds and other explicitly declared visual classes.

## 1. Purpose and scope

This protocol governs whether a detector may be used to produce visible-object or visible-region annotations in GAIA Video Agronomist. Object detection and segmentation do not establish disease identity, causal organism, severity, prevalence, treatment need, or crop loss.

A model must be evaluated separately for each declared class and supported operating domain. Passing for maize leaf detection does not imply passing for cassava, rice, livestock, aquaculture, or disease diagnosis.

## 2. Dataset admission

Every dataset release must include a versioned `gaia.agri-dataset.v1` manifest with:
- Dataset identity, version, explicit license and source provenance.
- Collection method and capture context, including country, device/source and date.
- Stable class IDs and names.
- Exact image SHA-256 for every sample.
- Train, validation and test assignment.
- Label status and annotator role; expert-verified labels require qualification metadata.
- Annotation geometry and declared class IDs.

Identical image bytes must not appear across splits. Dataset owners should additionally run perceptual-duplicate checks, near-duplicate clustering and plant/farm/session grouping to prevent leakage from burst captures or repeated images. Hash-based separation alone cannot detect resized, cropped or recompressed duplicates.

Split strategy must be documented. The final test set should be grouped by farm/collector/session and, where possible, include geographic and seasonal holdouts. Never tune thresholds or select checkpoints against the final test set.

## 3. Annotation quality

Create an annotation handbook with positive, negative, ambiguous and unobservable examples. Define lesion-like region separately from disease class. Use at least two independent annotators for a representative subset, adjudicate disagreements with a qualified domain expert, and report inter-annotator agreement.

Record occlusion, blur, glare, growth stage, crop, cultivar where known, capture distance, lighting and relevant environmental context. Do not silently discard hard negatives or poor-quality field images; report exclusions and retain a quality-stratified challenge set.

## 4. Required metrics

Report per-class and macro metrics, not only a pooled headline:
- Detection: AP at IoU 0.50 and 0.50:0.95, precision, recall and F1 at the selected operating threshold.
- Segmentation: mask AP at IoU 0.50 and 0.50:0.95, plus mask precision/recall.
- Calibration: reliability diagram, Brier score or an appropriate confidence calibration metric; detector score is not diagnostic probability.
- Operational: latency distribution, peak memory, model artifact size, throughput, failure rate and performance on target devices/runtime.
- Robustness: results stratified by crop, class, region, growth stage, device, lighting, blur, occlusion and capture distance.

Report confidence intervals using an appropriate grouped bootstrap. Publish sample counts and positive-instance counts for every reported subgroup. A subgroup with insufficient examples must be marked unevaluated, not passed.

## 5. Proposed release gates

These are initial engineering thresholds and must be approved against the intended risk and use case before the test set is opened. They are not claims about an existing model.

For each class proposed for field use:
- Test AP50 >= 0.75 and AP50:95 >= 0.45.
- Precision >= 0.85 at the selected threshold for farmer-facing annotations.
- Recall >= 0.70, unless a documented risk analysis justifies another operating point.
- No critical supported subgroup may fall more than 15 percentage points below the overall class precision without an explicit restriction or mitigation.
- No material data leakage, unresolved licensing issue, or critical annotation-quality defect.
- Runtime, memory and latency must meet the selected deployment target on representative hardware.

A model that misses these gates remains research-only or must have its supported scope narrowed. Thresholds are not a substitute for agronomist review and should be revisited after field evaluation.

## 6. Separation of detector and diagnostic claims

The detector may return labels such as `leaf`, `insect`, `weed` or `lesion_like_region`. It must not emit disease diagnosis or severity unless a separate, validated diagnostic system supplies that conclusion using host identity, symptoms, context, authoritative knowledge and uncertainty checks.

A visible lesion-like region is not proof of an infectious lesion. An insect detection is not proof that the insect is a pest. Non-detection is not proof of absence. Repeated detections do not establish prevalence or progression without a validated sampling design and tracking.

## 7. Provenance and release

Every evaluated release must bind:
- Model artifact SHA-256 and model version.
- Dataset IDs, versions, licenses and manifest digests.
- Training code revision and configuration digest.
- Preprocessing and postprocessing versions.
- Evaluation code revision and immutable test report.
- Class map, thresholds and supported operating domain.
- Known limitations, exclusions and rollback version.

Any change to weights, class map, preprocessing, thresholds or postprocessing requires a new release identity and the appropriate regression evaluation.

## 8. Field monitoring

Run a monitored pilot with explicit consent and purpose limitation. Track false positives, false negatives, abstentions, capture quality and subgroup performance. Keep raw farmer evidence access-controlled; build training corpora only through governed consent, provenance, de-identification and expert label workflows.

A drift alert is a signal for investigation, not automatic retraining. Do not silently update a production model from unreviewed farmer submissions.

## 9. Current gate status

The current GAIA detector contract validates declared ONNX metadata and output geometry. No actual agricultural model artifact, independently labelled evaluation dataset, benchmark report or field performance result is established by this protocol. Model admission is not model validation.
