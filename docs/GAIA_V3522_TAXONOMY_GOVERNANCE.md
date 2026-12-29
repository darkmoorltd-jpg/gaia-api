# GAIA V3.5.2.2 — Expert Adjudication and Taxonomy Governance

## Purpose
This milestone adds deterministic validation for authority-backed name-resolution records and explicit expert-adjudication events. It addresses a limitation in V3.5.2.1: exact-string matching cannot equate a synonym with an accepted name and reviewer disagreement was not represented as a versioned decision.

## Taxonomy resolution record
Each record preserves the submitted name, relationship (accepted name, synonym, unresolved), accepted name where applicable, authority and authority version, taxon identifier, HTTPS record URL, access date and SHA-256 of the captured evidence artifact.

Unresolved names remain unresolved. They are not silently coerced to the closest match. The normalizer reports unresolved inputs separately and only emits accepted names for resolved records.

**Important:** this module validates the structure and integrity of supplied evidence metadata. It does not call Catalogue of Life, GBIF, Plants of the World Online, World Flora Online or any other authority; it does not verify that an authority record exists or that the authority's treatment is correct. No source precedence or licensing decision is made here. Those require a separately approved authority policy and live source/terms review.

## Adjudication
An adjudication event records the case, sequential label version, decision, rationale, two or more distinct reviewer IDs, a separate adjudicator ID, timestamp and optional replacement taxa. Events are hash-linked in order. Tampering, broken links and version gaps are rejected.

This is tamper-evident serialization, not a secure audit service. The module does not authenticate identities, enforce access control, guarantee append-only persistence, provide trusted timestamps, or prevent a privileged operator from replacing an entire chain. Production use requires authenticated identities, append-only database permissions, immutable backups, access logs and independent audit.

## Deliberate boundaries
- Model predictions must never become botanical ground truth.
- A taxonomic synonym does not establish crop identity, cultivar, local name, weed status or field-management context.
- Authority names can disagree and taxonomies change; preserve authority/version/date and original submitted names.
- Reviewer declarations are not proof of qualification or independence.
- A valid hash proves consistency of the supplied bytes, not truth or source authenticity.

## Exit criteria
1. Select and document authoritative taxonomic sources and precedence rules after verifying identity, API terms, licensing, identifier stability and update policy.
2. Capture source responses or durable evidence artifacts and compute their hashes.
3. Implement authenticated reviewer identities, conflict-of-interest controls and independent adjudicator permissions.
4. Persist event chains in append-only storage with backup and audit controls.
5. Run synonym/accepted-name tests against a curator-approved, versioned reference set.
6. Re-run benchmark metrics using the governed accepted-name mapping and report unresolved-name rates separately.
