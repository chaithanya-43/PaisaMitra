import io
import os
import secrets
import threading
import wave
from pathlib import Path
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Depends, Header
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from .contracts import Draft, ExtractRequest, Language, SpeakRequest, preview
from .sarvam import Sarvam, MissingKey, ProviderError
from .ledger_store import router as ledger_router, persistent_enabled

app = FastAPI(title="PaisaMitra", version="0.3.0", description="Checkpoint 03 — local private ledger.")
app.include_router(ledger_router)
MAX_AUDIO = 5 * 1024 * 1024
_budget_lock = threading.Lock()
_calls = 0

def provider():
    return Sarvam()

def hosted():
    return os.getenv("PAISAMITRA_PUBLIC", "") == "1"

def ai_access(x_demo_access: str | None = Header(default=None)):
    # No anonymous paid calls on a public host, and a per-process hard cap.
    global _calls
    if not hosted():
        return
    code = os.getenv("PAISAMITRA_DEMO_ACCESS", "")
    if len(code) < 16 or not x_demo_access or not secrets.compare_digest(code.encode(), x_demo_access.encode()):
        raise HTTPException(403, "Live AI requires a private demo access code.")
    try:
        limit = max(0, min(1000, int(os.getenv("PAISAMITRA_AI_CALL_LIMIT", "30"))))
    except ValueError:
        limit = 0
    with _budget_lock:
        if _calls >= limit:
            raise HTTPException(429, "Demo AI call limit reached.")
        _calls += 1

@app.exception_handler(ProviderError)
def provider_failure(request, exc):
    return JSONResponse(status_code=503 if isinstance(exc, MissingKey) else 502, content={"detail": str(exc)})

@app.get("/health")
def health(ai: Sarvam = Depends(provider)):
    return {"status": "ok", "checkpoint": 3, "sarvam_configured": bool(ai.key),
            "persistence": persistent_enabled(), "access_required": hosted()}

@app.post("/api/v1/drafts/validate")
def validate(draft: Draft):
    return preview(draft)

@app.post("/api/v1/ai/extract", dependencies=[Depends(ai_access)])
def extract(req: ExtractRequest, ai: Sarvam = Depends(provider)):
    return preview(ai.extract(req))

@app.post("/api/v1/ai/transcribe", dependencies=[Depends(ai_access)])
def transcribe(audio: UploadFile = File(...), language: Language = Form(...), ai: Sarvam = Depends(provider)):
    try:
        if audio.content_type not in {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/webm", "audio/mp4", "audio/ogg"}:
            raise HTTPException(415, "Unsupported audio type")
        raw = audio.file.read(MAX_AUDIO + 1)
        if not raw:
            raise HTTPException(400, "Empty audio")
        if len(raw) > MAX_AUDIO:
            raise HTTPException(413, "Audio exceeds 5 MiB")
        if audio.content_type in {"audio/wav", "audio/x-wav"}:
            try:
                with wave.open(io.BytesIO(raw), "rb") as clip:
                    if clip.getnframes() / clip.getframerate() > 30:
                        raise HTTPException(413, "Audio exceeds 30 seconds")
                    if not clip.getnframes():
                        raise HTTPException(400, "Empty WAV")
            except (wave.Error, EOFError, ZeroDivisionError):
                raise HTTPException(400, "Invalid PCM WAV")
        return {"transcript": ai.transcribe(raw, audio.content_type, language), "saved": False}
    finally:
        audio.file.close()

@app.post("/api/v1/ai/speak", dependencies=[Depends(ai_access)])
def speak(req: SpeakRequest, ai: Sarvam = Depends(provider)):
    return Response(ai.speak(req), media_type="audio/wav", headers={"Cache-Control": "no-store"})

# Serve the actual React build on the same origin in production.
static = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (static / "index.html").is_file():
    app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
