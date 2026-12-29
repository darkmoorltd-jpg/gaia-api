# GAIA V3.5.2.1 — Plant Reference-Label and Dataset Preparation

## Objective
Create a reproducible, fail-closed intake pipeline that binds independent botanical/crop reference labels to exact image bytes and recorded hosted plant-identification provider outputs. This is preparation infrastructure, not a dataset and not an accuracy result.

## Label contract
Each label binds:
- unique sample ID and lowercase SHA-256 of the exact image bytes;
- task: plant identification, crop identification, or contextual weed identification;
- one or more normalized accepted scientific names and a stable reference ID;
- review status, named reviewer IDs, roles, declared qualifications and review timestamps;
- an HTTPS taxonomy-authority record and access date;
- grouping keys covering source, farm, individual plant and capture session where available.

Multi-expert consensus requires at least two distinct reviewer IDs. Weed labels require field/crop management context because weed status is not an intrinsic species property.

The validator checks declarations and structure only. It does not authenticate reviewers, assess qualifications, validate taxonomy authority records, or independently establish biological truth. A reviewer must not use the provider prediction as the reference label.

## Provider-run binding
A provider run must match both sample ID and exact image SHA-256. It records provider, model version, timestamp, response status and ranked candidate taxa. Scores must be normalized to [0,1]; percentage scores such as 83.71 must be converted to 0.8371 by a separately documented ingestion step. The pipeline does not guess units.

Exactly one provider run is required per labelled sample. Errors and abstentions are retained as empty candidate lists, not silently dropped. Provider output is never used to create reference labels.

## Split integrity
Split assignment is explicit and supplied by a dataset curator. The pipeline does not randomly split data. Every declared grouping key must remain within one split; source/farm/plant/session groups crossing train, validation or test cause rejection. The caller must supply meaningful group IDs; the pipeline cannot detect omitted or dishonest grouping metadata.

## Output
The prepared records can be passed to the existing offline plant-identification evaluator. Output retains image hashes, reviewer declarations, taxonomy reference, provider provenance and split. Summary explicitly states reviewer authentication was not performed and dataset acceptance was not performed.

## Security and privacy
Keep source images and manifests in controlled private storage. Do not commit raw farmer images, personal information, signed URLs, credentials or provider secrets. Use pseudonymous reviewer IDs in benchmark records where possible; retain identity/qualification evidence in a separately access-controlled audit system.

## Not delivered by this milestone
- No archive downloader or extractor.
- No license adjudication or legal clearance.
- No image bytes or expert labels acquired.
- No taxonomy API integration or synonym resolution.
- No reviewer identity verification or adjudication UI.
- No provider API calls.
- No confidence intervals or performance claim.
- No proof of Nigerian/West African representativeness.

## Exit criteria
1. Real image assets staged under approved rights and exact SHA-256 recorded.
2. Independent expert labels completed with review evidence.
3. Group-safe split assignments independently reviewed.
4. Recorded provider responses joined to exact image hashes.
5. Prepared records pass validation and are evaluated on a locked test split.
6. Results include denominators, abstentions, class/task breakdowns and uncertainty intervals.
