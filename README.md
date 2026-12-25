# PaisaMitra — Checkpoint 02
Team: **404 NOT FOUND** | Sarvam Year-End Hackathon | Save More Money

Voice-first bookkeeping for Indian micro-businesses. This checkpoint is an engineering foundation, not production financial software.

## Run locally (Windows PowerShell)
From the extracted root:
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional: set your API key in this terminal ONLY; do not commit it.
# $env:SARVAM_API_KEY = "your-local-key"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
A second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open http://127.0.0.1:5173. Open http://127.0.0.1:8000/docs for API testing. On Linux/macOS use python3 and .venv/bin/python instead.
Use synthetic sample business data only. The server has no authentication or production rate limiting yet; never bind it to a public interface. No local ledger persistence, no raw audio intentionally stored by the application. Audio uploads can be temporarily spooled by the web framework; the upload is closed after processing. Sarvam receives voice/text when configured; review its terms and privacy before processing real data.

## Test
From backend: run `python -m unittest discover -s tests -v`. From frontend: `npm run build` after installing packages.
API tests use an injected mock transport and never spend credits. Live Sarvam calls are not tested yet.
See docs/CHECKPOINT-02.md for evidence, contracts, and handoff. Proposed SQL is not yet deployed.

## Checkpoint 02.1 completion
The frontend now includes microphone recording (up to 29 seconds, converted to PCM WAV), transcript review, draft correction, sample transactions, and Bulbul audio playback of deterministic draft totals. No transactions are persisted. Run all local automated checks:
```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd ../frontend
node --test src/ledger.test.js
npm run build
```

## Real provider tests
With the backend running and a local Sarvam key set, in another terminal:
```powershell
cd backend
.\.venv\Scripts\python.exe live_smoke.py --run
```
Five checks use synthetic text and synthesized audio, spend credits, and output only status and latency in live-test-results.json. No automatic retry; results must be inspected before claiming products used. The Saaras check uses synthetic speech, not a real microphone test. For human voice, record short Telugu/English/Hindi clips using the UI; verify transcription, extracted events and spoken totals manually. If a provider fails, check model availability, key/credits, and official docs. Never paste a key into a chat, repository, or frontend.

## Hosted deployment
The Dockerfile serves FastAPI and the built React app on one origin. render.yaml is a suggested configuration, not proof of deployment. Create a private GitHub repository deployment (or grant the host access), choose the Docker web service, confirm the current free plan is available, configure SARVAM_API_KEY and a random PAISAMITRA_DEMO_ACCESS code (minimum 16 characters) in the hosting secret dashboard. Keep PAISAMITRA_PUBLIC=1. The app permits public manual previews but requires the private demo code for AI endpoints. The default 30-call in-process cap resets on server restart; it is not a credit guarantee. Use provider quotas and disable live AI if needed. Never deploy this preview for real business data; database/auth/production abuse prevention are Checkpoint 03.
To build a static sample-only preview: use VITE_STATIC_DEMO=1 at build time. It runs manual accounting in the browser and explicitly disables real AI.
