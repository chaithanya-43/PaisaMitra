# PaisaMitra final release audit and upgrade report

Date: 2026-12-29
Branch: `release/final-release-scoring-accessibility`
Baseline verified: `6247026` (merge of PR #8, includes Checkpoint 4 `01ea7ba` / PR #7).

## 1. Codebase audit

### Architecture
- **Frontend**: React 19 + Vite 7 single-page app in `frontend/src`.
  - `Guide.jsx` + `Guide.jsx`-linked `guideCopy.js` / `guideLogic.js`: one-action-per-screen guided flow in 10 Indian languages + English, large keypad, voice capture, browser speech fallback.
  - `main.jsx`: advanced workspace (overview, capture, history, Udhaar, intelligence, profile) with Telugu/English UI copy in `i18n.js`.
  - `Capture.jsx`: manual entry, typed or voice + Sarvam extract, receipt OCR, translation, Prism category suggestion, edit-and-recalculate, explicit confirmation.
  - `Insights.jsx`: daily story, Ask PaisaMitra, profit leaks, category analytics, 7-day trends, receivables, 7-day cash scenario, savings goals.
  - `demo.js`: in-memory sample workspace (`VITE_STATIC_DEMO=1` build for Vercel) with local preview/analytics.
  - `ledger.js`, `recording.js`: exact integer-paise math, PCM WAV conversion, validation.
- **Backend**: FastAPI app (`backend/app`).
  - `contracts.py`: strict Pydantic models, 11 languages, 7 event kinds, integer paise, party rules, deterministic totals.
  - `ledger_store.py`: SQLite local ledger, scrypt password hashing, bearer sessions, owner-scoped queries, batch idempotency, append-only reversal, non-negative party balances, party directory, dashboard, login rate limit, profile update.
  - `insights.py`: deterministic analytics (`analyse`), intent query endpoint, bilingual Ask PaisaMitra (Telugu/English deterministic matcher + optional AI intent fallback), savings goals and suggestions.
  - `sarvam.py`: server-side adapters for Sarvam 105B extract, Saaras transcribe, Bulbul speech, Translate, Prism classify, Document AI receipt, Dictate, Token Factory (Gemma) second opinion, plus AI question intent classification. No client secrets.
  - `main.py`: API routes, upload validation, timing-safe public demo access gate with call cap, provider error mapping (503 missing key / 502 provider failure), same-origin React build serving.
- **Database**: SQLite schema in `backend/app/ledger_store.py` (accounts, sessions, entries, batches, parties, savings_goals). Proposed PostgreSQL/Supabase schema in `sql/001_schema.sql` is not executed.
- **Auth**: local username/password (`scrypt`), 24-hour bearer sessions stored hashed, owner-scoped ledger, session stored in browser `sessionStorage`. No password recovery, email verification or OAuth.
- **Deployment**: `Dockerfile` builds the frontend then serves it from the FastAPI backend. `render.yaml` for Render. `frontend/vercel.json` for Vercel static demo (framework vite, build `VITE_STATIC_DEMO=1 npm run build`, output `dist`); Vercel Root Directory must be set to `frontend` in project settings.

### Existing feature inventory
- Guided multilingual workflow (11 languages), voice input, audio guidance, keypad, confirmation.
- Manual capture, voice/audio + text capture, receipt OCR, translation, category suggestion, second-model verification.
- Private local ledger: register/login/logout, profile update, dashboard, weekly strip, history search/filter, reversal with reason and reverse-and-replace, customer/supplier directory, outstanding balances, CSV-free UI (no export feature found despite older README mention).
- Intelligence: expense spikes, recurring costs, weekly trends/surges, category breakdowns (all-time and monthly), recoverables/payables, conditional 7-day cash scenario, daily story (English/Telugu), Ask PaisaMitra, savings goals + suggestions.
- Sample workspace with deterministic local analytics and overpayment/future-date guards.
- Automated tests (backend unittest, frontend node:test), CI workflow, live opt-in smoke scripts.

### Missing features / gaps found in audit
- No bank feed, inventory/COGS, automated transfers, password recovery, durable production auth, or production PostgreSQL integration (documented limits).
- Advanced workspace UI copy and Ask PaisaMitra answers are Telugu/English only; guided flow covers all 11 languages. Translation quality has not been reviewed by native speakers.
- Advanced workspace has no CSV/export feature.
- No browser/visual/E2E test run in this environment; no live Sarvam calls verified.
- Public hosted mode keeps private ledger disabled by default (803 on ledger endpoints unless `PAISAMITRA_PERSISTENCE_APPROVED=1`), and live AI requires `PAISAMITRA_DEMO_ACCESS`.

### Bugs and risks found and fixed in this release
1. **Capture default date bug**: `useState(prefill?.date || today)` stored the `today` function instead of a date, breaking manual transaction submission in the advanced workspace. Fixed to `today()`.
2. **Double confirm guard**: added a ref guard in advanced Capture confirm (in addition to server batch idempotency).
3. **Ask AI fallback gate**: on a public host the optional AI intent fallback now requires the private demo access code; deterministic answers still work without it.
4. **Security headers / API caching**: added `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`; API responses now send `Cache-Control: no-store`.
5. **Accidental tracked file**: removed `tatus --short` (committed shell diff output, no secrets).
6. **Goals input validation**: savings target now uses the exact paise parser; title/save errors surface the backend detail.
7. **Demo analytics parity**: sample-mode insights now include profit leaks, category breakdowns, 7-day trends, daily story, payables and operating surplus matching the backend shape.
8. **Accessibility**: document `lang` follows the selected language; charts have `role="img"`; party, goal and Ask inputs have labels.

### Accessibility findings
- Present: `:focus-visible` outlines in both stylesheets, 56px listen button, large keypad, `aria-pressed` toggles, `aria-live="polite"` draft region, `role="status"` working state, `role="alert"` errors, heading focus on guided step change, reduced-motion CSS in the guided flow, viewport meta, native-language labels for guided actions.
- Added in this release: dynamic `<html lang>`, chart roles, labels on previously placeholder-only inputs.
- Remaining: advanced workspace still relies on English labels for several actions in Telugu mode; no automated axe/DOM audit; contrast and screen-reader behavior were not manually verified on a device; home/overview layout on very narrow screens not visually checked.

### Security findings
- Present: server-side API keys only, strict pydantic validation (`extra=forbid`), relationship ownership checks (tested cross-user), scrypt hashes, timing-safe login compare and demo access compare, login rate limiting, token hashing, upload size/type/signature/WAV duration validation, sanitized provider errors, no CORS wildcard, no secrets in repo or env files (`.env` ignored, `.env.example` empty values).
- Added: security response headers, `no-store` on API responses, public AI fallback gating.
- Remaining: in-memory login rate limiting resets on restart and is per-username only; session tokens live in `sessionStorage`; SQLite is single-node; no CSP header (avoided to keep Vite dev/HMR working); no password recovery; reverse proxy TLS/HTTPS not configured in repo.

## 2. Prioritized upgrade report (implemented)

| Priority | Upgrade | Status |
|---|---|---|
| P0 | Fix manual capture date default bug | Done |
| P0 | Confirm double-submit guard + keep server idempotency | Done |
| P0 | Gate optional AI fallback on public host | Done |
| P1 | Security headers and API `no-store` caching | Done |
| P1 | Remove accidental tracked diff file | Done |
| P1 | Goal validation via exact paise parser and real error messages | Done |
| P1 | Sample-mode analytics parity with backend | Done |
| P1 | Accessibility: `html lang` sync, chart roles, input labels, demo insights panels | Done |
| P2 | Backend tests for boundaries, edit-by-reversal, Udhaar/payables, trends, AI gate, goals, headers | Done |
| P2 | Frontend tests for analytics parity, sample guards, language/i18n, a11y-critical markup | Done |
| P2 | Docs: audit report, scoring matrix, real test output | Done |

## 3. Verification results (run on 2026-12-29)

| Check | Command | Result |
|---|---|---|
| Backend tests | `py -3.12 -m unittest discover -s tests -v` in `backend` | **63 passed, 0 failed** (full log in `docs/backend-test-results.txt`) |
| Frontend tests | `node --test src/*.test.js` in `frontend` | **26 passed, 0 failed** |
| Production build | `npm run build` in `frontend` | Passed |
| Static demo build | `VITE_STATIC_DEMO=1 npm run build` in `frontend` | Passed |
| Backend runtime smoke | `uvicorn app.main:app` on 127.0.0.1:8011 | `/health` 200, `/` served built app 200, security headers present |
| Dev server | `vite --host 127.0.0.1 --port 5175` | Index 200 |
| Lint / typecheck | not configured in project | Not run |
| Browser visual / E2E | no working Chromium in environment | Not run (see `docs/browser-test-status.txt`) |
| Live Sarvam calls | opt-in scripts only, no key used | Not run |

## 4. Deployment status
- Vercel config confirmed: `frontend/vercel.json` sets framework `vite`, build `VITE_STATIC_DEMO=1 npm run build`, output `dist`. Root Directory must be `frontend` in the Vercel project. This release did **not** deploy or overwrite production.
- Backend Docker/Render config confirmed unchanged (`PAISAMITRA_PUBLIC=1`, AI call limit 30, secrets synced from host settings). No API keys are present in frontend code.
- Production backend serves the built React app on the same origin.

## 5. Files changed in this release
- `backend/app/main.py` — security headers middleware, no-store on `/api/`.
- `backend/app/insights.py` — public AI fallback gate for Ask PaisaMitra.
- `backend/tests/test_release_upgrades.py` — new backend tests (13 cases).
- `frontend/src/Capture.jsx` — date default fix, double-confirm guard, language sync.
- `frontend/src/Insights.jsx` — exact goal target validation, error detail/retry, aria-labels, extra demo panels.
- `frontend/src/demo.js` — sample analytics parity (`profit_leaks`, trends, categories, daily story, payables, surge type, `expense_spike` type).
- `frontend/src/main.jsx` — `<html lang>` sync, chart `role="img"`, party form labels.
- `frontend/src/release.test.js` — new frontend tests (7 cases).
- `frontend/src/a11y.test.js` — new accessibility regression tests (5 cases).
- `docs/FINAL-RELEASE-AUDIT.md`, `docs/SCORING-MATRIX.md`, `docs/backend-test-results.txt`, `docs/frontend-test-results.txt`, `README.md`.
- Removed: `tatus --short`.

## 6. Remaining known issues
- No live Sarvam verification, no browser/visual/device testing in this environment, no native-speaker translation review.
- Advanced workspace and Ask answers are not localized beyond Telugu/English.
- No CSV export; no password recovery; SQLite local disk only; in-memory rate limit and AI call counter.
- Proposed PostgreSQL schema in `sql/001_schema.sql` is not applied.
- No production deployment performed by this agent; Vercel project root and secrets must be confirmed in the hosting dashboard.
