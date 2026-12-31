# MZ-19.3 — Yam taxonomy and evidence mapping

**Status:** implementation draft; registry is not independently expert-approved; migration is authored but not applied.

## Objective

Preserve farmer-declared yam names while resolving them to versioned agricultural taxonomic concepts. This layer is a nomenclature aid, not a botanical identification model and not a diagnostic authority.

## Critical taxonomic conflict: Guinea yam

The label `Dioscorea rotundata` must not be silently treated as an uncontroversial accepted species name across taxonomic authorities.

- Kew Plants of the World Online treats `Dioscorea rotundata` as a synonym of `Dioscorea cayenensis subsp. rotundata`.
- EPPO Global Database lists `Dioscorea rotundata` as its preferred name and notes it as a main cultivated yam in West Africa.
- NCBI Taxonomy uses `Dioscorea cayenensis subsp. rotundata` as the current name and lists `D. rotundata` as the basionym/synonym.

GAIA therefore preserves one stable agricultural concept ID for the farmer-declared rotundata/white Guinea-yam group and stores the accepted name separately by backbone. It does not create two biological taxa merely because nomenclatural authorities use different combinations.

The `Dioscorea cayenensis` declaration remains a separate yellow Guinea-yam concept. The two groups must not be collapsed without a curator-approved taxonomic treatment.

## Current registry concepts

| Farmer declaration | Stable concept ID | Treatment |
|---|---|---|
| `Dioscorea rotundata` | `yam.guinea_yam.rotundata_group` | Kew: `D. cayenensis subsp. rotundata`; EPPO: `D. rotundata` |
| `Dioscorea cayenensis` | `yam.guinea_yam.cayenensis_group` | Kew accepted species; subspecies-level distinction retained |
| `Dioscorea alata` | `yam.water_yam.alata` | Accepted species in Kew POWO |
| `Dioscorea dumetorum` | `yam.bitter_yam.dumetorum` | Accepted species in Kew POWO |
| `Dioscorea bulbifera` | `yam.aerial_yam.bulbifera` | Accepted species in Kew POWO |
| `unknown` | `yam.unresolved.dioscorea` | Genus-level unresolved declaration |

This is an initial Nigerian farmer-facing registry, not a complete catalogue of Dioscorea. CGIAR Genebanks describes hundreds of Dioscorea species and multiple important edible species, including additional species not yet represented in this interface. A farmer must not be forced into one of the five listed taxa: unknown/other remains available, and expansion requires documented Nigerian relevance and authoritative taxonomic references.

## Runtime behavior

- Existing API field `yam_species` remains the original farmer declaration for backward compatibility.
- The API resolves that exact declaration through `app/services/yam_taxonomy.py`.
- A stable `yam_taxon_concept_id` is persisted separately.
- Case creation returns the concept metadata and the accepted names by backbone.
- The registry is versioned and source-linked.
- Unknown/unmapped labels fail closed rather than being fuzzy-matched.
- No species is inferred from leaf, vine, tuber or symptom photographs.
- No disease claim is promoted or filtered into a species-specific diagnosis by this milestone.

## Morphology and evidence boundaries

A future morphology reference must use multiple plant organs and growth stages, and must document cultivar/landrace variation, hybrids and environmental plasticity. A single leaf or tuber image is not sufficient for species determination. Expert botanical confirmation and voucher-linked images are required before visual taxon identification is considered.

Disease-host mappings must be separate from taxonomic aliases. Each mapping requires a primary or authoritative source, geography, isolate/assay evidence where relevant, host taxon treatment, confidence/status, and independent review. A crop name appearing in a source does not automatically establish a validated host range.

## Source registry

- Kew POWO — `Dioscorea rotundata` synonym treatment: https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:318525-1
- EPPO — `Dioscorea rotundata` preferred-name treatment: https://gd.eppo.int/taxon/DIURO
- NCBI Taxonomy — `Dioscorea cayenensis subsp. rotundata`: https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id=55577
- Kew POWO — `Dioscorea cayenensis`: https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:317788-1
- Kew POWO — `Dioscorea cayenensis subsp. rotundata`: https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:77189902-1
- Kew POWO — `Dioscorea alata`: https://powo.science.kew.org/taxon/317625-1
- Kew POWO — `Dioscorea dumetorum`: https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:317919-1
- Kew POWO — `Dioscorea bulbifera`: https://powo.science.kew.org/taxon/323908-2
- CGIAR Genebanks — Yam genetic resources and species overview: https://genebanks.cgiar.org/resources/crops/yam/

## Validation and release gates

Automated tests cover exact farmer-label resolution, all current registration options, the competing Kew/EPPO treatments for `D. rotundata`, unknown/unmapped behavior, source-reference integrity and registry status.

The registry remains draft until an independent yam taxonomist reviews the concepts and sources. The migration must only be applied after staging security is fixed. No production migration, disease-library expansion, species-image model or diagnostic-authority change is part of MZ-19.3.
