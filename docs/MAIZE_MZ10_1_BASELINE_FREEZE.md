# MZ-10.1 — Maize Disease Card Baseline Freeze

**Date:** 2026-12-31  
**Repository:** `darkmoorltd-jpg/gaia-api`  
**Branch:** `main`  
**Snapshot file:** `data/maize/mz10_1_legacy_disease_cards_snapshot_2026-12-31.json`  
**Snapshot ID:** `MZ10-1-STAGING-2026-12-31`  
**Source:** Supabase staging project `ceyngigjjkdpejvqeuzq`, `public.kb_cards`  
**Status:** Frozen export created and verified on GitHub. Source database was read-only during this operation.

## 1. Selection and reconciliation

Selection predicate:

```sql
crop_key = 'maize'
AND category IN ('fungal', 'bacterial', 'viral')
```

- Total exported: **18 records**.
- Fungal: **13**.
- Bacterial: **3**.
- Viral: **2**.
- Duplicate `card_id` values in export: **0**.
- All 18 full database rows exported, including nulls, JSON fields, arrays, flags, timestamps and embedding field.
- All 18 legacy `content_hash` values were null.
- All 18 legacy `evidence_status` values were `unreviewed`.
- All 18 had `source_count = 0`.
- The baseline export did not update source rows or their hashes.

This is a snapshot of **legacy disease-category records**, not a claim that all 18 are scientifically confirmed diseases or diagnostically validated.

## 2. Hash contract

Each `snapshot_sha256` is calculated inside PostgreSQL as:

```sql
encode(digest(to_jsonb(k)::text, 'sha256'), 'hex')
```

The fingerprint covers the complete `to_jsonb(k)` row representation, not only the disease name or selected fields. It is separate from the nullable legacy `content_hash` field.

The JSON export is the authoritative frozen copy for this MZ-10.1 baseline. If a source row changes later, recompute the fingerprint and compare it to this manifest before any curation or write-back. Never overwrite this baseline; create a new dated snapshot for a new baseline.

## 3. Frozen record fingerprints

| Card ID | Category | SHA-256 |
|---|---|---|
| `maize:anthracnose_stalk` | fungal | `1e5f0e9232298b4859ca1b9c88f8138c59c30c1d9bb4da0febde7481d8ce1146` |
| `maize:bacterial_stalk_rot` | bacterial | `5e220f14e54f4db819a1fcb1171e54c4e55f83dee7130cb47ab7c298b273de61` |
| `maize:charcoal_rot` | fungal | `848b2bef80c1ffd5120e5c7c9da866b9c098cd5c2743250023b1ce764622a55a` |
| `maize:common_rust` | fungal | `dd7753cdeebc78049882849e5708dae823c213df23fe27573564d5ea5734193e` |
| `maize:common_smut` | fungal | `dc9563a73d09683d267a036493f5916304422263028b2162460a044e3a35e353` |
| `maize:ear_rot_aspergillus` | fungal | `9b5d9d91c3a7c27b1d9c6f747b94a0d49af27f1b9e567d2592e5624202c65bd9` |
| `maize:ear_rot_diplodia` | fungal | `e9b759fa0c17a8b8b5eb17be43a40f6493cfe29755f8c03b7566973d658625d0` |
| `maize:ear_rot_fusarium` | fungal | `14e03ff284eb4d32fd063e7bc7410081112c70b69e1f3ac29d921bd6ab9fd500` |
| `maize:ear_rot_gibberella` | fungal | `73d0afa7adbd72c56ccee11f9a4c6ba1d452f69f8af3971337fe9986310ffa78` |
| `maize:gls` | fungal | `b9f36b815cfdb48e90d5e6b638ee611a459f39d685f0be98457f6e7cb714d7d1` |
| `maize:goss_wilt` | bacterial | `20cfa48ac273f25d50f3ce8903baae84919474e61f2c33394b3fe07fb29b1513` |
| `maize:head_smut` | fungal | `563c134da77ad588093822ec616f36e1c84ba248a16cc06cb8c78c5d594c9447` |
| `maize:mln` | viral | `1b8165e01dbfc1a79d97ecc251910b97ce3811e12687d196e6ab9e9d339284c4` |
| `maize:msv` | viral | `252f95f1d129bbb6bd57cfc7d2cb023a003b8e90eef9abe1b268d0a481b8697d` |
| `maize:nclb` | fungal | `261b79c623a4cf2cd0f837f623749b0805778039827daebfd1fba75e2ef8e359` |
| `maize:sclb` | fungal | `9dcefd843efce8193ab94244ec1b3f0a4dcc41944b968fc3a9e4fc0c9f7af411` |
| `maize:southern_rust` | fungal | `53a278f750bdfc5159609f44863cdae88fb36cae599516f552f7bb655f9ddf36` |
| `maize:stewarts_wilt` | bacterial | `c93c54fcb5694e1d2c9f34b407fcef0600902ad1e27e69d425e475fa48804d92` |

## 4. Findings that must shape P0 claim curation

The frozen rows confirm these concrete defects or evidence gaps:

1. `maize:nclb` stores EPPO code `EXERO`, while MZ-10's cited EPPO record for *Exserohilum turcicum* uses `SETOTU`.
2. `maize:sclb` stores `Cochliobolus heterostrophus` and `BIPOHE`; accepted-name/synonym and identifier mapping require controlled reconciliation.
3. `maize:mln` has a null causal-agent field but a fixed `MCMV + WCMV PCR` string. This cannot stand as a universal syndrome test rule.
4. `maize:ear_rot_diplodia` identifies *Stenocarpella maydis* but its lab string says `Diplodia macrospora`; keep blocked pending organism-specific resolution.
5. `maize:bacterial_stalk_rot` uses broad legacy *Erwinia chrysanthemi* and an `ERWICR` identifier; do not silently replace the organism with *Dickeya zeae* without tracing isolate/source evidence.
6. The two viral cards have null causal-agent fields.
7. All 18 cards have zero linked sources and are `unreviewed`.

These are curation issues, not authorization to edit production or staging cards.

## 5. Governance submission status

**No source, claim, claim-source link, reviewer, or review event has been inserted.** The export deliberately records `governance_claims_submitted: false`.

The MZ-09 API route requires a verified Supabase bearer JWT carrying a server-controlled curator/admin role. The MZ-09 deployment plan requires a **separate staging API service**; Render service inventory currently shows only the existing `gaia-api` web service and no dedicated staging API service. The production API must not be repointed to staging or enabled for this purpose.

Therefore the five P0 packages are not yet submitted. They must be submitted through the authenticated staging API after that isolated service and authorized curator identity are available. Do not bypass the API by inserting directly into governance tables or granting the client a service-role key.

## 6. Security finding — staging RLS

The Supabase staging inspection returned a **critical RLS advisory**: `public.kb_crops`, `public.kb_cards`, and `public.kb_edges` have RLS disabled. These tables are exposed to the `anon` and `authenticated` roles wherever Data API grants permit. This must be remediated, but enabling RLS without a deliberate service-access policy can break L4 retrieval. No RLS change was made in MZ-10.1.

Do not run the following blindly; first define and test the intended backend/service-role and any required read-only access policies:

```sql
ALTER TABLE public.kb_crops ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.kb_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.kb_edges ENABLE ROW LEVEL SECURITY;
```

## 7. MZ-10.1 exit status

| Requirement | Status |
|---|---|
| Read-only staging inventory query | Complete |
| All 18 full records exported | Complete |
| Per-record SHA-256 fingerprints | Complete |
| Export file committed to `main` | Complete |
| Export fetched and parsed from `main` | Complete |
| Source rows mutated | No |
| Five P0 governance packages submitted | Blocked — isolated staging API and curator JWT/role not provisioned |
| Expert reviews | Not started; no verified reviewers registered |

**MZ-10.1 is complete.** Next is to stand up the isolated staging API and provision an authorized curator identity, then submit source records, five P0 claims, and exact source links through the MZ-09 API.
