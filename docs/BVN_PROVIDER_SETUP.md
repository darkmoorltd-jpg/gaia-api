# BVN verification provider configuration

GAIA's farmer registration endpoint fails closed unless server-side BVN verification is active. The mobile client cannot set a verified flag.

## Required Render environment variables

Set these on the Render service `gaia-api`:

- `DOJAH_APP_ID` — Dojah App ID.
- `DOJAH_SECRET_KEY` — Dojah secret key. Store only in Render secrets; never in the app or GitHub.
- `DOJAH_BASE_URL` — use `https://sandbox.dojah.io` for integration tests. Use `https://api.dojah.io` only after sandbox tests and legal approval.
- `DOJAH_PROCESSING_APPROVED` — keep `false` or unset until Darkmoor has completed provider due diligence, signed the appropriate data-processing terms, assessed international transfers, approved the DPIA/risk assessment and updated the farmer notice. Set `true` only after those gates are complete.

The route uses Dojah's BVN validation endpoint `GET /api/v1/kyc/bvn`, passing the BVN, first name, last name and date of birth. It accepts the result only when the provider marks the BVN, both name fields and date of birth as matched, with a minimum 90 name confidence score when supplied. It stores only a short-lived proof tied to the agent and BVN; it does not store the provider's raw response or returned identity image.

## Test before production

1. Create a Dojah sandbox app and use sandbox credentials with `DOJAH_BASE_URL=https://sandbox.dojah.io`.
2. Use Dojah's documented sandbox BVN test data only. Never test with a real farmer's BVN in sandbox.
3. Confirm a successful field match, a wrong first name, a wrong last name, a wrong date of birth, unknown BVN, invalid credentials, provider timeout, rate limit and insufficient wallet balance.
4. Confirm every non-match blocks registration and no proof row is created.
5. Confirm a successful proof expires after 15 minutes and cannot be reused by another agent.
6. Only after legal, contractual, security and operational approval should the production base URL and live credentials be configured.

## Important

A provider's API success is not, by itself, proof that Darkmoor has a lawful basis or adequate safeguards for processing. Do not enable production processing until the processor agreement, data-flow/transfer assessment, retention rules, access controls, incident handling and farmer-facing notice have been reviewed and approved.