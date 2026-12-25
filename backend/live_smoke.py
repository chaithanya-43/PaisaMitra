"""Explicit opt-in live API test. Uses synthetic examples; consumes Sarvam credits."""
import argparse
import time
import json
from datetime import date
from pathlib import Path
import httpx

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base-url",default="http://127.0.0.1:8000")
    p.add_argument("--output",default="live-test-results.json")
    p.add_argument("--run",action="store_true",help="Confirm actual billable API calls")
    args=p.parse_args()
    if not args.run: p.error("Use --run only when you authorize live API calls")
    import os
    code=os.getenv("PAISAMITRA_DEMO_ACCESS","")
    headers={"X-Demo-Access":code} if code else {}
    records=[]
    with httpx.Client(base_url=args.base_url,timeout=45,headers=headers) as c:
        health=c.get("/health");health.raise_for_status()
        if not health.json().get("sarvam_configured"):p.error("Start backend with SARVAM_API_KEY")
        def test(name,fn):
            started=time.monotonic()
            try:fn();status="PASS";reason=""
            except Exception as e:status="FAIL";reason=type(e).__name__
            records.append({"test":name,"status":status,"elapsed_ms":round((time.monotonic()-started)*1000),"error_type":reason})
            print(name,status)
        phrase={"en-IN":"Sold goods for 500 rupees in cash and spent 100 rupees on electricity.",
                "te-IN":"ఈరోజు 500 రూపాయలకు నగదు అమ్మకం చేశాను, 100 రూపాయలు కరెంట్ బిల్లుకు ఖర్చు చేశాను.",
                "hi-IN":"आज 500 रुपये की नकद बिक्री हुई और बिजली पर 100 रुपये खर्च किए।"}
        for language,text in phrase.items():
            def check(language=language,text=text):
                r=c.post("/api/v1/ai/extract",json={"text":text,"language":language,"reference_date":date.today().isoformat()})
                r.raise_for_status();j=r.json()
                assert j["status"]=="preview_only" and not j["saved"]
                assert j["totals"]["sales_paise"]==50000 and j["totals"]["expenses_paise"]==10000 and j["totals"]["cash_change_paise"]==40000
            test("105B "+language,check)
        audio={}
        def speech():
            r=c.post("/api/v1/ai/speak",json={"text":"Today I sold goods for five hundred rupees in cash.","language":"en-IN"})
            r.raise_for_status()
            assert r.headers["content-type"].startswith("audio/wav") and r.content[:4]==b"RIFF"
            audio["wav"]=r.content
        test("Bulbul WAV",speech)
        def transcription():
            if not audio:raise RuntimeError("TTS failed")
            r=c.post("/api/v1/ai/transcribe",files={"audio":("synthetic.wav",audio["wav"],"audio/wav")},data={"language":"en-IN"})
            r.raise_for_status()
            transcript=r.json()["transcript"].lower()
            assert "sold" in transcript and ("500" in transcript or "five hundred" in transcript)
        test("Saaras synthetic speech transcription",transcription)
    Path(args.output).write_text(json.dumps({"mode":"real-provider","tests":records},indent=2))
    return 0 if all(r["status"]=="PASS" for r in records) else 1
if __name__=="__main__":raise SystemExit(main())
