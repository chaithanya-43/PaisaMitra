# PaisaMitra V2 — Checkpoint 04
Team 404 NOT FOUND · 2026-12-27 planned milestone · 78% roadmap target (not measured or certified)

Indigo & Saffron interface. Local private test ledger, manual and voice entry, confirmation and append-only reversal. Includes explainable expense signals, recurring-cost patterns, receivable review, deterministic query cards, a sufficiently evidenced cash scenario, and a spoken briefing.

## Start on Windows
Extract a fresh copy (do not overwrite a working Git repository). In PowerShell from its root:
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional, use your own key privately in this terminal:
# $env:SARVAM_API_KEY = "your-local-key"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Second PowerShell terminal from the project root:
```powershell
cd frontend
npm ci
npm run dev
```
Open http://127.0.0.1:5173. Create a local test account or explore the clearly labeled sample workspace. Account data stays in the local SQLite file backend/data/paisa.sqlite3; no real data or credentials are included. Browser session tokens remain in memory and require sign-in after reload.

## Verify
In backend: `python -m unittest discover -s tests -v` (use venv Python). In frontend: `node --test src/ledger.test.js` and `npm run build`. The inherited `live_smoke.py --run` uses synthetic examples and consumes Sarvam credits; run only once a valid local API key is set. Test voice input in your own environment.

## Test workflow
Register test user → capture manual cash sale of ₹500 and expense ₹100 → verify draft cash movement ₹400 → confirm → activity/overview → reverse erroneous entry using a reason. Credit sale ₹500 to a named customer then customer payment ₹100 → balance ₹400; repayment is not new revenue. Sign out, sign in as another synthetic user and confirm isolation. For phase 04, enter repeated expenses with matching notes and enough distinct dates for pattern detection; a seven-day scenario appears only when records exist on at least 7 of the last 14 days.

## Safety and known limits
SQLite is a local prototype adaptation instead of the planned Supabase/PostgreSQL deployment. Proposed SQL retained from 02 is not the active schema. No public durable multi-user database deployment, production rate limiting, password recovery, external bank data, inventory/COGS, automatic transfers, or actual savings claims. No real financial/voice data. Private ledger routes disabled on public hosts by default. Do not enable the public persistence override until a secure durable environment is configured and reviewed. Paid AI endpoints retain the existing private demo access gate on public hosts. Browser visual and microphone interaction tests are not verified here. Live Sarvam calls are not run in this environment. Forecast is an explicitly qualified scenario, not guaranteed. Corrections are reversal + replacement; no silent edits. One business per account; balance checks are cumulative, not historical per-day balances.

## Contribution handoff
See docs/CONTRIBUTIONS.md and docs/MILESTONE.md. Use separate feature branches and real reviewed contributions. This ZIP is an assisted-development baseline; no future-dated commits, deployment or public repository changes were made.

## Scoring-aligned revision
Ten Indian-language choices plus English, deterministic native-language summaries, and a working in-memory public sample flow for manually reviewed transactions. See [scoring evidence checklist](docs/SCORING-CHECKLIST.md) and [demo plan](docs/DEMO-AND-POSTS.md). Use synthetic data only. The public workspace is ephemeral and does not require an API key. Live paid calls remain gated; sample mode never calls Sarvam.

New live features: Sarvam Translate (reviewable summary), Sarvam Prism (optional expense category suggestion) and Document AI (single PNG/JPEG mock receipt, ≤2 MiB). Use expense note with Prism; in Voice & text scan a receipt, review text, specify actual transaction type and payment mode, then extract. No automatic posting. Receipt is transmitted to Sarvam only on explicit click; provider retention terms apply. Live results are unverified; call budget counts endpoint requests rather than exact provider costs.

Run frontend tests using `node --test src/*.test.js`; run the opt-in live test command only when authorized to consume credits. Use [docs/SCORING-CHECKLIST.md](docs/SCORING-CHECKLIST.md) for unverified items.

### Extended live scoring test
With a privately configured API key and backend running, authorize a small live smoke run first:
```powershell
python live_score_check.py --language te-IN --run
```
Run from backend with venv Python. Add more `--language` choices or omit them to test all eleven (up to 33 core paid requests). Checkpoint 04 additionally checks translation and Prism, with optional `--receipt path-to-synthetic.png` for Document AI. Verify provider costs/credits beforehand, and manually assess native transcripts, speech and translations. The report verifies live endpoints, not all language accuracy. Do not submit mock logs as real evidence.
