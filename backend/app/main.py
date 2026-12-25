from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Depends
from fastapi.responses import Response, JSONResponse
from .contracts import Draft, ExtractRequest, Language, SpeakRequest, preview
from .sarvam import Sarvam, MissingKey, ProviderError

app = FastAPI(title="PaisaMitra", version="0.2.0", description="Local checkpoint — preview only, no persistence.")
MAX_AUDIO = 5 * 1024 * 1024

def provider():
    return Sarvam()

@app.exception_handler(ProviderError)
def provider_failure(request, exc):
    return JSONResponse(status_code=503 if isinstance(exc, MissingKey) else 502, content={"detail": str(exc)})

@app.get("/health")
def health(ai: Sarvam = Depends(provider)):
    return {"status": "ok", "checkpoint": 2, "sarvam_configured": bool(ai.key), "persistence": False}

@app.post("/api/v1/drafts/validate")
def validate(draft: Draft):
    return preview(draft)

@app.post("/api/v1/ai/extract")
def extract(req: ExtractRequest, ai: Sarvam = Depends(provider)):
    return preview(ai.extract(req))

@app.post("/api/v1/ai/transcribe")
def transcribe(audio: UploadFile = File(...), language: Language = Form(...), ai: Sarvam = Depends(provider)):
    try:
        if audio.content_type not in {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/webm", "audio/mp4", "audio/ogg"}:
            raise HTTPException(415, "Unsupported audio type")
        raw = audio.file.read(MAX_AUDIO + 1)
        if not raw:
            raise HTTPException(400, "Empty audio")
        if len(raw) > MAX_AUDIO:
            raise HTTPException(413, "Audio exceeds 5 MiB")
        return {"transcript": ai.transcribe(raw, audio.content_type, language), "saved": False}
    finally:
        audio.file.close()

@app.post("/api/v1/ai/speak")
def speak(req: SpeakRequest, ai: Sarvam = Depends(provider)):
    return Response(ai.speak(req), media_type="audio/wav", headers={"Cache-Control": "no-store"})
