# MZ-13.2 Rice multi-image case-engine integration

Rice uses 13 namespaced `rice_*` view tags, preventing maize/rice capture-tag crossover.

Profiles: whole plant (whole plant + upper leaf); leaf (upper/lower leaf + upper surface, with underside/transmitted-light optional specialized views); sheath (lower sheath at waterline + flag-leaf sheath); stem (lower sheath + split stem); root (whole plant + washed root); panicle (full + close-up); grain (panicle close-up + grain close-up).

Every tag has explicit short-edge resolution, sharpness and glare thresholds. Glare enforcement continues to obey the existing feature flag. Image quality does not validate crop identity or diagnose disease.

The MZ-13.1 disease packets load as quarantined, view-scoped visual-observation leads. Eight nutrient and eight abiotic leads appear in structured differentials; these are unreviewed and have no fabricated source citations. L5 may report observations only, never rank, diagnose, assign probabilities, or prescribe treatment.

All rice cases remain provisional. Draft leads force the diagnostic release gate closed. No KB seeding or production DB writes occur. Migration 202612310007 expands the capture view constraint only.

Regression tests cover crop-tag isolation, rice organ-specific required views, disease leads by view, and nutrient/abiotic differential coverage.
