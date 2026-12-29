import io
import os
import secrets
import threading
import wave
from pathlib import Path
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Depends, Header
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from .contracts import StrictModel, Draft, ExtractRequest, Language, SpeakRequest, preview
from .sarvam import Sarvam, MissingKey, ProviderError
from .ledger_store import router as ledger_router, persistent_enabled
from .insights import router as insights_router

app = FastAPI(title="PaisaMitra", version="1.0.0", description="Final release candidate — guided voice-first bookkeeping.")
app.include_router(ledger_router)
app.include_router(insights_router)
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

@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "microphone=(self), camera=(self), geolocation=()")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response

@app.exception_handler(ProviderError)
def provider_failure(request, exc):
    return JSONResponse(status_code=503 if isinstance(exc, MissingKey) else 502, content={"detail": str(exc)})

@app.get("/health")
def health(ai: Sarvam = Depends(provider)):
    return {"status": "ok", "checkpoint": 6, "sarvam_configured": bool(ai.key),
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

class TranslationRequest(StrictModel):
    text: str = Field(min_length=1,max_length=2000)
    language: Language

class ClassificationRequest(StrictModel):
    text: str = Field(min_length=1,max_length=300)

@app.post("/api/v1/ai/translate", dependencies=[Depends(ai_access)])
def translate(req: TranslationRequest, ai: Sarvam = Depends(provider)):
    return {"translation":ai.translate(req.text,req.language),"saved":False}

@app.post("/api/v1/ai/classify", dependencies=[Depends(ai_access)])
def classify(req: ClassificationRequest, ai: Sarvam = Depends(provider)):
    return ai.classify(req.text)

@app.post("/api/v1/ai/receipt", dependencies=[Depends(ai_access)])
def receipt(image: UploadFile = File(...), language: Language = Form(...), ai: Sarvam = Depends(provider)):
    try:
        mime=image.content_type
        if mime not in {"image/png","image/jpeg"}:
            raise HTTPException(415,"Use a single PNG or JPEG receipt")
        raw=image.file.read(2*1024*1024+1)
        if len(raw)>2*1024*1024: raise HTTPException(413,"Receipt exceeds 2 MiB")
        if not (raw.startswith(b"\x89PNG\r\n\x1a\n") if mime=="image/png" else raw.startswith(b"\xff\xd8\xff")):
            raise HTTPException(400,"Invalid image signature")
        return {"text":ai.receipt(raw,mime,language),"saved":False}
    finally:
        image.file.close()

@app.post("/api/v1/ai/dictate", dependencies=[Depends(ai_access)])
def dictate(audio: UploadFile = File(...), language: Language = Form(...), ai: Sarvam = Depends(provider)):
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
                    if not clip.getnframes():
                        raise HTTPException(400, "Empty audio")
                    if clip.getnframes() / clip.getframerate() > 30:
                        raise HTTPException(413, "Audio exceeds 30 seconds")
            except (wave.Error, EOFError, ZeroDivisionError):
                raise HTTPException(400, "Invalid WAV")
        return ai.dictate(raw, audio.content_type, language)
    finally:
        audio.file.close()

class SecondOpinion(ExtractRequest):
    draft: Draft

@app.post("/api/v1/ai/second-opinion", dependencies=[Depends(ai_access)])
def second_opinion(req: SecondOpinion, ai: Sarvam = Depends(provider)):
    other = ai.second_opinion(ExtractRequest(
        text=req.text, language=req.language, reference_date=req.reference_date
    ))

    def normalized(draft):
        return sorted(
            (event.kind.value, event.amount_paise, event.date.isoformat(), (event.party or "").strip().casefold())
            for event in draft.events
        )

    return {
        "agrees": not req.draft.questions and not other.questions and normalized(req.draft) == normalized(other),
        "saved": False,
        "model": "gemma4",
        "review_required": True,
    }

# Serve the actual React build on the same origin in production.
static = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (static / "index.html").is_file():
    app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
