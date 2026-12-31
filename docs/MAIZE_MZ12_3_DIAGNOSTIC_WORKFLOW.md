# MZ-12.3 — GAIA Diagnostic Workflow Engineering

**Status:** Implemented on `main`. The dedicated backend diagnostic-case suite passes on the current main head, and mobile validation (capture-matrix tests, TypeScript, Expo Android export) passes on the mobile implementation commit. The Android debug APK build is still running. Live mobile-to-staging E2E remains blocked because the staging Render API is suspended pending secure credentials and access controls.  
**Scope:** Capture workflow, quality matrix, structured differentials, source traceability, and laboratory escalation.  
**Release posture:** Provisional triage only. Definitive diagnosis remains disabled.

## 1. Multi-view capture matrix

The API and mobile app now define matching capture profiles for 16 views.

| Organ | View | Minimum short edge | Sharpness threshold | Glare ratio target |
|---|---|---:|---:|---:|
| Ear | `ear_husk_intact` | 400 px | 35 | 12% |
| Ear | `ear_husk_opened` | 400 px | 40 | 10% |
| Ear | `ear_kernel_closeup` | 400 px | 45 | 8% |
| Ear | `ear_base` | 350 px | 35 | 12% |
| Ear | `ear_tip` | 350 px | 40 | 10% |
| Tassel | `tassel_full` | 400 px | 35 | 12% |
| Tassel | `tassel_closeup` | 400 px | 45 | 8% |
| Leaf | `upper_blade` | 350 px | 35 | 12% |
| Leaf | `underside_shade` | 350 px | 40 | 10% |
| Leaf | `lower_leaf` | 350 px | 35 | 12% |
| Leaf | `upper_whorl` | 350 px | 40 | 10% |
| Whole plant | `whole_plant` | 400 px | 25 | 15% |
| Stalk | `lower_stalk_external` | 350 px | 35 | 12% |
| Stalk | `stalk_split` | 400 px | 45 | 8% |
| Root | `root_crown` | 350 px | 35 | 12% |
| Root | `root_washed` | 400 px | 40 | 10% |

### Minimum required views per target organ

- Ear: intact husk, opened husk, kernel close-up. Base and tip are optional follow-up views.
- Tassel: full tassel and close-up.
- Leaf: upper surface, underside, older/lower leaf, newest whorl, and whole-plant context. The age-comparison views help distinguish symptoms that begin on older versus newer growth.
- Stalk: external lower stalk and split stalk.
- Root: crown and washed root.

The mobile screen now has an explicit capture-view picker and displays the view instructions and quality thresholds. Nutrient-deficiency capture suggestions prioritize older/lower leaves and newest whorl, while retaining both leaf surfaces and whole-plant context. The leaf matrix includes optional older/lower-leaf and newest-whorl views so nutrient candidates can compare mobile versus less-mobile nutrient symptom positions. The server validates the selected view tag against the same organ map.

### Quality gate

The server checks resolution, edge-based sharpness, exposure, contrast, and glare ratio. The glare ceiling is a heuristic target, not a validated threshold. **Glare rejection is feature-flagged off by default** with `CAPTURE_GLARE_GATE_ENABLED=false`; enable it only in a controlled staging evaluation after calibration. Existing quality metrics do not prove the correct organ is framed, identify lesions, or detect all blur/glare conditions.

## 2. Structured differentials

The case result now separates:
- infectious disease candidates;
- nutrient-deficiency candidates;
- abiotic-stress candidates;
- other biotic candidates.

Each candidate carries its evidence status, retrieval score semantics, visual discriminator payload, source references, missing field context, and an explicit `candidate_only_not_a_diagnosis` interpretation.

### Maize non-infectious discovery leads

Staging currently contains **no maize-specific nutrient-deficiency or abiotic KB cards**. It has 7 nutrient-deficiency and 12 abiotic cards, but those belong to cassava, groundnut, oil palm, tomato, and wheat. They are not reused as maize evidence.

For maize cases, the API therefore adds 8 nutrient and 6 abiotic *discovery leads* with scoped visual features to check, drawn from the MZ-11 proposal and source-backed references including NAERLS/SAMMAZ, SDSU Extension, IITA, CGIAR and FAO. These leads are included in per-view observation extraction only when their required organ view is present. They are tagged:
- `evidence_status=draft`;
- `discovery_status=not_seeded_not_expert_reviewed`;
- `visual_assessment_allowed=true` for provisional observation extraction only; they are not diagnostic authorities.

The visual features are treated as candidate signs to inspect, not proof of deficiency or stress. View routing is explicit: older-leaf nutrient patterns are inspected on `lower_leaf`; newer-growth nutrient patterns on `upper_whorl`; drought/heat on whole-plant and leaf views; root-zone stress on root and whole-plant views; herbicide injury on leaf and whole-plant views. Sources carry scope limitations; local field measurements and lab confirmation remain necessary. The leads are not seeded as validated KB cards and do not contain fertilizer prescriptions.

### Farmer/field context

A case can persist:
- field symptom pattern;
- soil test and pH;
- plant tissue test;
- recent weather history;
- irrigation, flooding and drainage history;
- fertilizer/manure history;
- herbicide and spray history.

The API reports missing context for nutrient and abiotic candidates. Maize leaf cases require all five leaf/context views before analysis so the engine can compare older and newer growth. Field-reported context is not treated as verified laboratory evidence.

## 3. Laboratory and field escalation

Structured escalation rules now recommend, where relevant:
- fungal: microscopy, isolation, or validated molecular assay;
- bacterial: isolation and species/pathovar-specific confirmation;
- viral: crop/region-appropriate ELISA or RT-PCR;
- nutrient deficiency: representative soil and plant-tissue analysis;
- abiotic stress: soil pH/EC, drainage/compaction, water quality, weather and spray-history investigation;
- potentially toxigenic ear moulds: relevant mycotoxin assay; visual appearance cannot quantify toxin concentration.

These are escalation recommendations, not test orders. GAIA must not recommend fertilizer or pesticide application solely from image ranking.

## 4. Source traceability

L4 now fetches source-level provenance from `kb_card_sources` and attaches it to retrieved candidates. This preserves source IDs, title, publisher, authors, date, URL/DOI, evidence level, supported claims, and notes where source rows exist.

The MZ-11.2 source registry was imported into staging as **40 card-source links**, spanning **18 maize disease cards** and **32 unique source URLs**. MZ-12.3 additionally attaches explicit source metadata to the code-only maize nutrient/abiotic discovery leads. Each link records the linked draft claim ID, source scope/locator, and an explicit note that the packet remains draft-unreviewed. All 18 cards remain `evidence_status=unreviewed`; all 18 still have null `content_hash`. No card or claim was promoted, and production was not changed. Cards without linked sources still return an empty source list; the app must display that absence rather than invent citations.

## 5. Tests

Added backend tests cover:
- all 14 capture views have matching organ mappings and thresholds;
- organ-specific required-view matrix;
- glare rejection when explicitly enabled;
- nutrient/abiotic context gaps and lab escalation;
- multi-view candidate and observation aggregation;
- source provenance retention;
- HTTP case creation, image upload, retrieval, and analysis using mocked database/storage boundaries.

The HTTP integration test exercises the server route contract and storage round-trip through an in-memory test double. It is **not** a live Supabase/Render or physical-device end-to-end test.

## 6. Staging and security

- Staging Supabase project: `ceyngigjjkdpejvqeuzq`.
- `field_context jsonb` migration applied to staging.
- Private `gaia-diagnostic-evidence` bucket verified; JPEG/PNG/WebP, 15 MB limit.
- Diagnostic case tables have RLS enabled and no client policies; service-role-only access is intentional.
- Production database was not migrated.
- Diagnostic case engine remains disabled by default and allowlisted to staging project ref.
- The staging Render service (`gaia-api-evidence-staging`, `https://gaia-api-evidence-staging.onrender.com`) remains suspended. Its current Render environment key list does not include `SUPABASE_SERVICE_KEY` or `DEEPSEEK_API_KEY`, and its IP allowlist is still `0.0.0.0/0`; it must not be resumed until required secrets are entered through Render's dashboard and the staging access/rate-limit policy is reviewed. No live mobile-to-staging request has been made.

The Supabase security advisor also reports pre-existing issues outside this change: RLS disabled on `kb_cards`, `kb_edges`, and `kb_crops`; RLS-enabled/no-policy informational findings include governance tables. Do not change these policies without a separate access-model review.

## 7. Remaining release gates

1. Dedicated diagnostic-case GitHub Actions workflow and final backend CI.
2. Final mobile validation and Android APK build.
3. Secure staging API service with staging-only credentials and restricted access. The mobile diagnostic API client now reads `EXPO_PUBLIC_GAIA_API_BASE_URL` (default remains the production API); set this to `https://gaia-api-evidence-staging.onrender.com` in a staging build only after that service is secured and resumed. Do not point a production build at staging or enable the case engine on production.
4. Live staging upload/download/analysis test with a consenting test account and non-sensitive sample images (not yet performed).
5. Verify source rows are loaded and accurately bound to the MZ-11.2 claims.
6. Expert review of maize nutrient/abiotic content and diagnostic capture thresholds.
7. Multi-view benchmark with independent adjudication, holdout split, and class-specific sensitivity/specificity/calibration analysis.

Until these gates pass, MZ-12.3 produces structured provisional evidence and escalation guidance only. It does not establish a confirmed diagnosis.
