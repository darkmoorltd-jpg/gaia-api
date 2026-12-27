# AnimalID Stage 11 — Management, Biosecurity and Public-Health Guidance

**Date:** 2026-12-27  
**Scope:** African swine fever, foot-and-mouth disease, rabies  
**Status:** Nine guidance records staged; all pending veterinary review.

## Staged inventory

| Disease | Guidance themes | Records |
|---|---|---:|
| African swine fever | Farm biosecurity, movement-control precautions, reporting | 3 |
| Foot-and-mouth disease | Establishment biosecurity, movement-control precautions, vaccination governance | 3 |
| Rabies | Dog vaccination programme, reporting/surveillance, human exposure response | 3 |
| **Total** | | **9** |

All entries have `review_status=pending`, `requires_veterinarian=true`, and source provenance. Jurisdiction is unset because these are general international standards, not verified Nigeria-specific legal directions.

## Evidence and safeguards

- ASF guidance reflects WOAH disease information and Terrestrial Code Chapter 15.1. WOAH describes farm biosecurity, cleansing/disinfection, zoning, movement controls, surveillance and epidemiological investigation as control measures. Suspected cases require competent-authority involvement.
- FMD guidance reflects WOAH disease information and Terrestrial Code Chapter 8.8. Suspected vesicular disease is urgent; clinical signs alone do not establish FMD. Movement control, protection zones, surveillance, biosecurity and vaccination strategy are Veterinary Authority decisions.
- Rabies guidance reflects WOAH disease information and Terrestrial Code provisions. WOAH describes dog vaccination coverage of at least 70% in at-risk areas as a programme target, not an individual guarantee. The exposure response calls for immediate thorough wound washing for at least 15 minutes and urgent medical assessment.

## Explicit exclusions

- No drug treatment, dosage, vaccine product, dose, route, schedule or withdrawal period has been prescribed.
- No Nigeria-specific reporting contact, statutory deadline, quarantine power or compensation rule has been asserted.
- No human rabies post-exposure prophylaxis regimen is generated. GAIA must direct exposed people to urgent clinical care and must not calculate or delay PEP.
- Stamping-out, carcass disposal, quarantine, zoning and movement permissions remain official Veterinary Authority decisions.

## API

Added authenticated endpoint:

`GET /animalid/veterinary/diseases/{disease_key}/guidance`

Only expert-approved disease and guidance records are returned, with source provenance. Pending records remain available only to the credential-gated review workflow.

## Review and security

The guidance table remains protected by RLS and service-role-only access. No reviewer accounts were created and no records were approved. The guidance records cannot influence farmer-facing management recommendations until qualified reviewers approve them.
