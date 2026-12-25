# Checkpoint 02 — Foundation
## Implemented
- Local FastAPI service and typed, bounded request contracts.
- Seven ledger event types, strict integer paise, no double counting settlements as sales/purchases.
- Draft review only; questions block future confirmation. No persistence/confirmation endpoint yet.
- Three Sarvam adapters: Saaras speech recognition, Sarvam 105B extraction, Bulbul speech output. All keys server-side.
- React source for manual and multilingual text/audio draft review; API status shown honestly.
- Proposed PostgreSQL/Supabase SQL: owner-only read RLS, composite business/party references, per-business batch uniqueness. Writes denied to client roles. Not applied or integration tested.
## API
| Route | Request | Response |
|---|---|---|
| GET /health | none | configuration status (not provider connectivity) |
| POST /api/v1/drafts/validate | events[] + questions[] | draft, calculated totals, status, saved:false |
| POST /api/v1/ai/extract | text, language, reference_date | same output; provider key required |
| POST /api/v1/ai/transcribe | multipart audio, language | transcript, saved:false |
| POST /api/v1/ai/speak | text, language | WAV bytes |
Languages: te-IN, hi-IN, en-IN. A single event requires kind, positive integer amount_paise, ISO date, optional party and note. Party mandatory for credit or settlement. Browser file upload only; live mic and speech playback UI later. Provider requests use 30-second timeout; no retries to avoid duplicate cost.
## Accounting rules
Cash sale increases cash and sales; credit sale increases sales and receivables; customer settlement increases cash and reduces receivables without creating revenue. Cash purchase reduces cash and records purchases; credit purchase raises payables; supplier settlement reduces cash and payables without creating purchases. Expense reduces cash. Totals indicate draft changes, not actual balances or profit. Inventory/COGS and outstanding balance validation are future work.
## Next gates
1. Chaithanya: backend, database migration on test project, auth and transactional confirmation with idempotency; never bypass owner check. Reversal must match original party/kind/amount and sign, disallow reversal of reversal, ensure ledger append-only via DB and service policy. Add cross-business RLS tests and outstanding balance validation.
2. Shalini: UI flow, language and recording/playback, customer-facing review and correction, test UX. Agree on API contract above before branching.
3. Both: test actual Sarvam calls with synthetic data using a locally configured key; log model, latency, credit consumption if available, and verified outcomes (not raw financial or audio data). Confirm supported formats/30-second max, cap duration in UI/backend; validate model output accuracy with at least 20 mixed-language examples. No fake results.
4. Complete P0 before expansion: authenticated business profile, durable confirmation/correction, history, udhaar balances, dashboard, query assistant, spoken summary, isolation. Later: savings/leak findings and optional receipt parsing. No fake profit or savings claims.
5. Integrate through feature branches / pull requests to develop; maintain private repository until reviewed and explicitly approved for public release.
## Hackathon submission evidence (screenshot, 25 Dec 2026)
- Existing social post: received for review; points not confirmed. Screen states review takes about 3 hours, paused 00:00–08:00 IST.
- Project update fields: team 404 NOT FOUND, participant identifier as registered, **public GitHub repo required**; live/demo video links optional on shown form. Verify account/team details before submit.
- Select Sarvam 105B, Saaras, Bulbul only after live usage is verified. Do not claim Token Factory or other services merely for points; confirm any separate eligibility with organizer.
- Tag @SarvamAI and @SarvamForDevs, use #SarvamYearEndHackathon in genuine build posts. Post real checkpoint evidence, not duplicate/scaffold-only claims.
- One-time +10 points for genuine detailed product feedback submitted with registered email. Capture reproducible observations from live use; do not fabricate bugs.
- Public-release gate: remove secrets and actual business information, verify commit history, license/README and test results, get owner's approval, then make repo public and submit update. Until then do not submit private repo as if public.
## Provider docs
- https://docs.sarvam.ai/api-reference/authentication
- https://docs.sarvam.ai/api/token-factory/chat-completions
- https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api
- https://docs.sarvam.ai/api-reference/speech-to-text/transcribe

## Test evidence
- Backend: 14 unittest cases passed locally (mock provider, no credentials).
- Frontend: npm installation and Vite production build succeeded.
- Database schema and live provider requests: not tested; intentionally blocked from production use.
- End-to-end browser smoke: blocked because the environment lacks a working Chromium executable. Both local servers responded, but interaction and visual layout remain unverified.

## Checkpoint 02.1 completion update
- Microphone recording, short PCM WAV conversion, transcript review, editable draft and recalculation, deterministic summaries in English/Telugu/Hindi, actual Bulbul audio playback UI.
- Public-host option: same-origin frontend, private AI access code, process call cap, Docker/Render configuration. Not a production service. Manual public demo can run without a provider key.
- 17 backend tests passed; 6 JS unit tests; frontend build tested. Live provider tests are opt-in and not verified here. Browser interaction remains unverified until a working browser is available. Non-WAV duration is enforced by provider, not independently checked server-side.
- No public GitHub repository release or hackathon form submission performed.
