"""Opt-in extended live checks. Synthetic text only; no secret or raw audio in report."""
import argparse, json, os, time
from datetime import date
from pathlib import Path
import httpx
PHRASES={
"te-IN":"500 రూపాయలకు నగదు అమ్మకం చేశాను. 100 రూపాయలు విద్యుత్ కోసం ఖర్చు చేశాను.",
"hi-IN":"500 रुपये की नकद बिक्री की। बिजली पर 100 रुपये खर्च किए।",
"ta-IN":"500 ரூபாய்க்கு ரொக்க விற்பனை செய்தேன். மின்சாரத்திற்கு 100 ரூபாய் செலவு செய்தேன்.",
"kn-IN":"500 ರೂಪಾಯಿಗೆ ನಗದು ಮಾರಾಟ ಮಾಡಿದೆ. ವಿದ್ಯುತ್‌ಗಾಗಿ 100 ರೂಪಾಯಿ ಖರ್ಚು ಮಾಡಿದೆ.",
"ml-IN":"500 രൂപയ്ക്ക് പണമായി വിൽപ്പന നടത്തി. വൈദ്യുതിക്ക് 100 രൂപ ചെലവാക്കി.",
"bn-IN":"500 রুপি নগদ বিক্রি করেছি। বিদ্যুতে 100 রুপি খরচ করেছি।",
"mr-IN":"500 रुपयांची रोख विक्री केली. विजेसाठी 100 रुपये खर्च केले.",
"gu-IN":"500 રૂપિયાનું રોકડ વેચાણ કર્યું. વીજળી માટે 100 રૂપિયા ખર્ચ્યા.",
"od-IN":"500 ଟଙ୍କାର ନଗଦ ବିକ୍ରି କଲି। ବିଦ୍ୟୁତ ପାଇଁ 100 ଟଙ୍କା ଖର୍ଚ୍ଚ କଲି।",
"pa-IN":"500 ਰੁਪਏ ਦੀ ਨਕਦ ਵਿਕਰੀ ਕੀਤੀ। ਬਿਜਲੀ ਲਈ 100 ਰੁਪਏ ਖਰਚ ਕੀਤੇ।",
"en-IN":"Sold goods for 500 rupees in cash and spent 100 rupees on electricity."}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base-url",default="http://127.0.0.1:8000")
    p.add_argument("--language",choices=PHRASES,action="append",help="Repeat for each desired language; default all 11")
    p.add_argument("--extra",action="store_true",help="Test Dictate and Token Factory once on the first selected language (two extra calls)")
    p.add_argument("--receipt",type=Path,help="Optional synthetic PNG or JPEG receipt (checkpoint 04)")
    p.add_argument("--run",action="store_true",help="Authorize billable calls (three per language, plus optional extra products)")
    p.add_argument("--output",type=Path,default=Path("live-test-results.json"))
    args=p.parse_args()
    if not args.run:p.error("Explicit --run is required")
    results=[]
    code=os.getenv("PAISAMITRA_DEMO_ACCESS","")
    with httpx.Client(base_url=args.base_url,headers={"X-Demo-Access":code} if code else {},timeout=120) as c:
        health=c.get("/health"); health.raise_for_status(); h=health.json()
        if not h["sarvam_configured"]:p.error("Run backend with SARVAM_API_KEY set privately")
        def check(name,fn):
            start=time.monotonic()
            try:fn();status="PASS";reason=""
            except Exception as e:status="FAIL";reason=type(e).__name__
            results.append({"test":name,"status":status,"reason":reason,"elapsed_ms":round((time.monotonic()-start)*1000)})
            print(name,status,reason,flush=True)
        for idx,lang in enumerate(args.language or PHRASES):
            phrase=PHRASES[lang];audio={}
            def extract():
                r=c.post("/api/v1/ai/extract",json={"text":phrase,"language":lang,"reference_date":date.today().isoformat()});r.raise_for_status();j=r.json();audio["draft"]=j["draft"]
                assert j["status"]=="preview_only" and not j["saved"]
                assert all(j["totals"][key]==value for key,value in {"sales_paise":50000,"expenses_paise":10000,"cash_change_paise":40000}.items())
            def speak():
                r=c.post("/api/v1/ai/speak",json={"text":phrase,"language":lang});r.raise_for_status();assert r.content[:4]==b"RIFF";audio["wav"]=r.content
            def stt():
                assert "wav" in audio
                r=c.post("/api/v1/ai/transcribe",files={"audio":("sample.wav",audio["wav"],"audio/wav")},data={"language":lang});r.raise_for_status();assert r.json()["transcript"].strip()
                # Response presence only; native speaker must verify verbatim transcript & audio independently.
            check("105B totals "+lang,extract);check("Bulbul audio "+lang,speak);check("Saaras nonempty transcript "+lang,stt)
            if args.extra and idx==0:
                def dictate():
                    r=c.post("/api/v1/ai/dictate",files={"audio":("sample.wav",audio["wav"],"audio/wav")},data={"language":lang});r.raise_for_status();assert r.json()["text"].strip()
                def second():
                    r=c.post("/api/v1/ai/second-opinion",json={"text":phrase,"language":lang,"reference_date":date.today().isoformat(),"draft":audio["draft"]});r.raise_for_status();assert r.json()["agrees"] is True
                check("Dictate "+lang,dictate);check("Token Factory agreement "+lang,second)
        if h["checkpoint"]>=4:
            def trans():
                r=c.post("/api/v1/ai/translate",json={"text":"Recorded cash sales 500 rupees.","language":"te-IN"});r.raise_for_status();assert r.json()["translation"].strip()
            def prism():
                r=c.post("/api/v1/ai/classify",json={"text":"Monthly electricity bill"});r.raise_for_status();assert r.json()["category"]=="utilities"
            check("Translate nonempty output",trans);check("Prism utilities",prism)
            if args.receipt:
                def receipt():
                    mime="image/png" if args.receipt.suffix.lower()==".png" else "image/jpeg"
                    r=c.post("/api/v1/ai/receipt",files={"image":("sample"+args.receipt.suffix,args.receipt.read_bytes(),mime)},data={"language":"en-IN"});r.raise_for_status();assert r.json()["text"].strip() and not r.json()["saved"]
                check("Document AI OCR nonempty",receipt)
    args.output.write_text(json.dumps({"mode":"real-provider","human_language_review":"required","checks":results},indent=2))
    return int(any(r["status"]!="PASS" for r in results))
if __name__=="__main__":raise SystemExit(main())
