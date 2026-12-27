# AnimalID Stage 10 — Diagnostic Test Evidence

**Date:** 2026-12-27  
**Scope:** African swine fever, foot-and-mouth disease, rabies  
**Status:** Nine source-linked test records staged; all pending expert review.

## Live staged inventory

| Disease | Records | Pending | Approved |
|---|---:|---:|---:|
| African swine fever | 3 | 3 | 0 |
| Foot-and-mouth disease | 3 | 3 | 0 |
| Rabies | 3 | 3 | 0 |
| **Total** | **9** | **9** | **0** |

No sensitivity or specificity values were inserted. The database columns remain NULL unless a disease- and assay-specific validation source supports a numerical estimate.

## Source chapters

- African swine fever: WOAH Terrestrial Manual Chapter 3.9.1, 2024 PDF: https://www.woah.org/fileadmin/Home/eng/Health_standards/tahm/3.09.01_ASF.pdf
- Foot-and-mouth disease: WOAH Terrestrial Manual Chapter 3.1.8, updates adopted May 2022: https://www.woah.org/fileadmin/Home/eng/Health_standards/tahm/3.01.08_FMD.pdf
- Rabies: WOAH Terrestrial Manual 2023, Chapter 3.1.19: https://www.woah.org/fileadmin/Home/eng/Health_standards/tahm/3.01.19_RABIES.pdf

## Staged methods

### African swine fever
1. ASFV real-time PCR — agent genome detection; EDTA blood and relevant tissues.
2. Virus isolation with haemadsorption — viable-virus isolation in porcine leukocyte/macrophage culture; a negative HAD result alone does not rule out ASF because non-haemadsorbing isolates exist.
3. Antibody ELISA — antibody detection for appropriate surveillance/convalescent contexts, not direct virus detection.

### Foot-and-mouth disease
1. Real-time RT-PCR — viral RNA detection from suitable lesion material and other WOAH-described specimens.
2. Antigen ELISA — viral antigen detection and serotype identification.
3. Non-structural protein antibody ELISA — immune-response detection used in infection surveillance; interpretation differs from structural-protein antibody assays used for post-vaccination status.

WOAH notes that FMD cannot be distinguished clinically from other vesicular diseases; suspected cases require urgent laboratory investigation.

### Rabies
1. Direct fluorescent antibody (DFA) test — antigen detection on composite CNS tissue; brain stem is a critical component.
2. Direct rapid immunohistochemistry test (dRIT) — antigen detection on CNS tissue.
3. Pan-lyssavirus RT-PCR — RNA detection using appropriately validated broad-spectrum assays.

Rabies serology is not a primary diagnostic test. WOAH requires appropriate biosafety and containment for suspect material.

## API

Added authenticated endpoint:

`GET /animalid/veterinary/diseases/{disease_key}/tests`

The endpoint:
- Returns only tests whose disease and test records are both expert-approved.
- Includes source provenance.
- Returns performance metrics only when they are actually recorded.
- Does not expose the pending test records to normal diagnostic clients.

## Security and review

The diagnostic test table remains RLS-protected and service-role-only. The nine records remain pending. No reviewer accounts were created, and no approvals were made.

## Engineering

- Migration: `supabase/migrations/20261227093500_gaia_animalid_stage10_diagnostic_test_evidence.sql`
- API: `app/routers/veterinary_intelligence.py`
- Tests: `tests/test_veterinary_diagnostic_tests.py`
- CI includes adapter and diagnostic endpoint tests.

Source chapters are references for the described methods, not blanket validation of every commercial kit or local laboratory implementation. Numerical sensitivity/specificity, kit brand claims, cut-offs and local sample-handling SOPs require separate assay validation and qualified laboratory review.
