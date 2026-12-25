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
