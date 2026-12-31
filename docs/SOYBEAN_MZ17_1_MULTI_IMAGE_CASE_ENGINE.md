# MZ-17.1 — Soybean (*Glycine max*) multi-image diagnostic integration

Status: implementation and draft evidence integration; not expert validated and not diagnostic-release eligible.

## Scope
- 15 soybean-only capture views across whole plant, seedling, leaves, stem, washed roots, nodules, pods, seeds and field pattern.
- View-specific image quality requirements and organ-scoped required-view rules.
- Six quarantined evidence packets: Asian soybean rust, bacterial pustule, frogeye leaf spot, *Phytophthora sojae* seedling/root/stem rot, soybean mosaic/virus-disease complex, and pod-sucking bug feeding injury.
- Eight draft nutrient discovery leads (N, P, K, S, Fe, Zn, Mg, B).
- Five draft abiotic discovery leads (drought, waterlogging, compaction, herbicide injury, heat).
- Crop-specific mobile capture instructions, growth stages and retake mapping.
- Staging-only database migration adds the soybean view tags to the existing allowed-tag constraint.

## Scientific guardrails
- Rust and bacterial pustule can look similar. Phone images do not confirm either organism.
- Frogeye-like lesions do not confirm *Cercospora sojina* or seed infection.
- Phytophthora is an oomycete, not a true fungus. Root and basal-stem symptoms are nonspecific; laboratory confirmation is required.
- Mosaic is a syndrome. Mixed virus infections occur; do not infer virus identity from images.
- Pod damage does not establish insect species or economic threshold.
- Soybean nodules are captured as agronomic context. Nodule colour or appearance alone does not prove effective biological nitrogen fixation or adequate crop N status.
- Nutrient and abiotic leads require soil/tissue tests and field history as appropriate.
- No claim is marked expert-reviewed or validated. No disease ranking, probability or definitive diagnosis is authorised.

## Evidence sources
- IITA, *Guide to soybean production in northern Nigeria*: https://biblio.iita.org/documents/U20BkOmoiguiSoybeanNothomDev.pdf
- NAERLS, *Pest and Disease Management — TGx 1951-3F*: https://nfhl.naerls.gov.ng/pdf.php?artlang=en&cat=122&id=53
- National Farmers' Helpline soybean disorder summaries: https://www.nfhl.naerls.gov.ng/index.php?action=overview
- NACGRAB, National Catalogue of Crop Varieties Released in Nigeria (April 2026): https://nacgrab.gov.ng/wp-content/uploads/2026/08/Varieties-Released-Catalogue-updated-April-2026.pdf
- Kansas State University, *Identifying Nutrient Deficiency Symptoms in Soybeans*: https://www.agronomy.k-state.edu/eupdates/2026/issue-1110-july-2/nutrient-deficiencies-soybeans-2026.html

Source scope and geography are recorded in the claim packet. International symptom references do not establish Nigerian local occurrence or incidence.

## Release gates
1. Backend and mobile CI must pass.
2. Apply migration to staging only and verify the constraint.
3. Restore staging secrets and restrict its network access before live synthetic tests.
4. Verify multi-view uploads, private object persistence, saved result retrieval and fail-closed provisional output.
5. Obtain independent plant-pathology review and laboratory-backed local evidence before any diagnostic release.
6. Production DB remains untouched by this milestone.
