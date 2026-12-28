# UAIA Gate 3.5.9 — Runtime Knowledge Snapshot Attestation

## Runtime source identified

The WeedID inference route retrieves its authoritative reasoning context through the Supabase RPC:

`weedid_rag_context`

The returned list is passed directly to the WeedID reasoning function as `rag_bundle`. This is the runtime knowledge payload relevant to this route. It is not equivalent to the repository's `scripts/l4_manifests.json`, which is a seed/manifest artifact and is not the per-inference context.

## Implementation

- `get_rag_bundle_with_status` distinguishes a successful RPC response from a failed request. An empty successful list is distinguishable from a retrieval failure.
- `attest_knowledge_snapshot` canonicalizes the exact returned list with GAIA's canonical JSON serializer and calculates SHA-256.
- The attestation records the RPC source, query context, record count, and digest.
- Retrieval failure, invalid payload, or serialization failure produces `unverifiable` and no digest.
- The attestation is included in the WeedID response before the Ed25519 inference receipt is issued. Therefore the receipt's result digest binds the knowledge provenance metadata.
- Trusted ingestion validates the digest format and persists the signed attestation in `gaia_specialist_observations.provider_metadata.knowledge_provenance`. The existing atomic ingestion RPC already persists `provider_metadata`; no schema migration is required.

## Exact meaning of verified

A verified status means the API successfully received a JSON list from the named RPC and hashed the exact canonical payload supplied to the reasoning function in that inference.

It does **not** establish:
- that the entire underlying knowledge database was included;
- that the RPC returned every scientifically relevant record;
- that the knowledge records are scientifically correct or authoritative;
- that the database contents remain unchanged after the inference;
- that CropID or other specialist knowledge sources have this integration.

The digest is a per-inference retrieved-context fingerprint, not a global knowledge-base release fingerprint.

## Tests

- Exact runtime records produce a deterministic SHA-256 digest.
- Changed records produce a different digest.
- Failed retrieval is unverifiable and has no digest.
- Successful empty retrieval is distinguishable and hashable.
- Signed knowledge provenance is persisted at trusted ingestion.
- Malformed digest claims are downgraded to unverifiable.

## Remaining work

CropID's actual runtime knowledge path must be traced and instrumented separately. The four-layer pipeline manifest must then consume this attested knowledge snapshot, actual evidence bytes, effective inference configuration, and independently verified model identity. Do not promote a partial manifest to verified.
