# PaisaMitra — Final hackathon release
**Team 404 NOT FOUND · Sarvam AI Year-End Hackathon**

Voice-first bookkeeping for Indian small businesses. Turn spoken, typed or receipt-based transaction details into a reviewable draft. One action per screen, native-language action labels, a large keypad, audio guidance, explicit confirmation, and an optional advanced workspace. No AI output is posted to the ledger without confirmation.

## Start on Windows (PowerShell)
Extract into a new directory. From the project root:
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional: set a fresh Sarvam API key only in this terminal.
# $env:SARVAM_API_KEY = "YOUR_NEW_KEY"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open a second terminal from the project root:
```powershell
cd frontend
npm ci
npm run dev
```
Open http://127.0.0.1:5173. Choose a language, try synthetic sample money or create a private local test account. If port 8000 or node_modules is locked, stop the old project server, close other terminals running it and retry. Never commit the API key. Rotate any previously exposed key.

## What to try
1. Choose Telugu or English, listen (where a compatible voice is installed), start sample mode.
2. Record money → cash sale → ₹500 → skip note → review → save → my money. The sample totals update.
3. Credit sale → enter a customer → review; then record a customer payment. Repayment is not new revenue.
4. Speak or upload a short recording → Saaras or Dictate → check transcript → extract through 105B → optionally verify via Token Factory → check amounts → save.
5. Open More tools for the existing ledger, expense classification, editable receipt OCR, translated summaries, history, reversal, export, and insights. Advanced insights include explainable expense patterns, ledger questions, and a savings coach; all figures are based on recorded entries and remain review prompts, not financial advice. The private local account supports persistent SQLite; sample mode is temporary.
6. Listen to the summary using a configured Bulbul backend or an installed browser voice. No automatic fallback to a wrong language.

## Public demo
Vercel: import the existing public GitHub repository (not clone a new repo), select the intended production branch, set Root Directory to `frontend`, and use the included `vercel.json`. Deploy. The static Vite version uses sample/manual workflows without credentials, not real Sarvam voice calls. Verify the URL from a phone/incognito session before submitting. For real AI use the Docker/Render backend with `PAISAMITRA_PUBLIC=1`, limited calls and a strong private `PAISAMITRA_DEMO_ACCESS` secret; set `SARVAM_API_KEY` as a server-side secret. Do not expose local ledger persistence publicly. Hosting is not performed by this ZIP.

## Tests
Backend: `python -m unittest discover -s tests -v` (venv Python). Frontend: `node --test src/*.test.js` and `npm run build`. CI workflow included.
For separately authorized live tests, with backend running and a new key:
```powershell
.\.venv\Scripts\python.exe live_score_check.py --language te-IN --extra --run
```
Optional synthetic receipt: `--receipt path-to-sample.png`. Live calls spend credits. Run languages selectively and validate transcript/audio/translation with native speakers. Reports are not proof of language accuracy without human review. Never publish raw private audio or credentials.

## Safety and limitations
Prototype, not financial advice or a bank balance display. Amounts use integer paise; user-reviewed transactions, append-only reversal and deterministic calculations. Private account uses SQLite/local disk and in-memory browser authentication; no secure durable production deployment, password recovery, external bank integration, inventory/COGS or automated transfers. Public sample data is synthetic and ephemeral. Public live AI access needs a private gate. Provider data handling applies; do not send real documents or audio during public judging. Browser audio depends on device support; microphone needs HTTPS or localhost. Native action labels cover the guided workflow; some technical/authentication/advanced labels are English, and translations require native review. No field usability study has been performed.

## Hackathon evidence
See [scoring checklist](docs/SCORING-CHECKLIST.md), [demo and posts](docs/FINAL-DEMO.md), [contribution guidance](docs/CONTRIBUTIONS.md), and test outputs under docs. Eight meaningful Sarvam adapters are implemented; live provider success, organizer acceptance, real deployment, demo video, social posts and feedback are not claimed. Remaining three products require legitimate separate platform setup. No future-dated commits or deployment were made. Final submission remains separate from progress posts.

## Verification status
Final release validation (2026-12-29): 63 backend automated tests and 26 frontend automated tests passed; both Vite production builds compiled; the FastAPI server returned 200 for /health and the built app; the Vite dev server returned 200. Browser visual/E2E testing was not run (no working Chromium), and live Sarvam calls were not run. See [final release audit](docs/FINAL-RELEASE-AUDIT.md), [scoring matrix](docs/SCORING-MATRIX.md), and the test logs under docs. No claim of 100% coverage, certified accessibility or guaranteed hackathon points.
