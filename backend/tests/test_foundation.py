import unittest
import base64
import json
import io
import wave
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from app.main import app, provider, MAX_AUDIO
from app.sarvam import Sarvam

DATE = "2026-12-25"
def wav(seconds=1):
    buf=io.BytesIO()
    with wave.open(buf,"wb") as f:
        f.setparams((1,2,16000,0,"NONE","not compressed"))
        f.writeframes(b"\x00\x00" * 16000 * seconds)
    return buf.getvalue()
def event(kind, amount=100, party=None):
    return {"kind": kind, "amount_paise": amount, "date": DATE, "party": party}

class Foundation(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[provider] = lambda: Sarvam(key="")
        self.client = TestClient(app)
    def tearDown(self):
        app.dependency_overrides.clear()
    def post(self, events, questions=None):
        return self.client.post("/api/v1/drafts/validate", json={"events": events, "questions": questions or []})
    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["persistence"], False)
    def test_accounting_all_kinds(self):
        r = self.post([event("cash_sale",1000),event("credit_sale",2000,"A"),
          event("cash_purchase",300),event("credit_purchase",400,"B"),event("expense",50),
          event("customer_payment",500,"A"),event("supplier_payment",100,"B")])
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["totals"], {"sales_paise":3000,"purchases_paise":700,"expenses_paise":50,
          "cash_change_paise":1050,"receivables_change_paise":1500,"payables_change_paise":300})
        self.assertFalse(r.json()["saved"])
    def test_invalid_amount(self):
        for value in [0,-1,1.25,"100",True,100_000_000_001]:
            with self.subTest(value=value):
                self.assertEqual(self.post([event("cash_sale",value)]).status_code,422)
    def test_party_required(self):
        for kind in ["credit_sale","credit_purchase","customer_payment","supplier_payment"]:
            self.assertEqual(self.post([event(kind)]).status_code,422)
    def test_missing_key(self):
        r=self.client.post("/api/v1/ai/extract",json={"text":"test","reference_date":DATE})
        self.assertEqual(r.status_code,503)
    def test_clarification(self):
        self.assertEqual(self.post([],["Cash or credit?"]).json()["status"],"needs_clarification")
    def test_ambiguous_partial_draft(self):
        self.assertEqual(self.post([event("cash_sale")],["Another amount?"]).json()["status"],"needs_clarification")
    def test_extra_fields_rejected(self):
        self.assertEqual(self.post([{**event("cash_sale"),"business_id":"other"}]).status_code,422)
    def test_empty_draft(self):
        self.assertEqual(self.post([]).status_code,422)
    def test_invalid_date_and_kind(self):
        self.assertEqual(self.post([{**event("cash_sale"),"date":"yesterday"}]).status_code,422)
        self.assertEqual(self.post([event("unknown")]).status_code,422)
    def test_upload_validation(self):
        for raw,mime,code in [(b"x","text/plain",415),(b"","audio/wav",400),(b"x"*(MAX_AUDIO+1),"audio/wav",413)]:
            self.assertEqual(self.client.post("/api/v1/ai/transcribe",files={"audio":("clip",raw,mime)},data={"language":"te-IN"}).status_code,code)
    def test_mocked_provider(self):
        def mock(req):
            self.assertEqual(req.headers["api-subscription-key"],"fake-test-only")
            if req.url.path=="/v2/chat/completions":
                self.assertEqual(json.loads(req.content)["model"],"sarvam-105b")
                return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"events":[event("cash_sale",25000)],"questions":[]})}}]})
            if req.url.path=="/speech-to-text":
                self.assertIn(b"saaras:v4",req.content)
                return httpx.Response(200,json={"transcript":"test transcript"})
            if req.url.path=="/text-to-speech":
                self.assertEqual(json.loads(req.content)["language_code"],"te-IN")
                return httpx.Response(200,json={"audios":[base64.b64encode(b"RIFFxxxxWAVEfake").decode()]})
            raise AssertionError(req.url)
        app.dependency_overrides[provider]=lambda:Sarvam("fake-test-only",httpx.MockTransport(mock))
        self.assertEqual(self.client.post("/api/v1/ai/extract",json={"text":"test","reference_date":DATE}).json()["totals"]["sales_paise"],25000)
        self.assertEqual(self.client.post("/api/v1/ai/transcribe",files={"audio":("clip.wav",wav(),"audio/wav")},data={"language":"te-IN"}).json()["transcript"],"test transcript")
        self.assertEqual(self.client.post("/api/v1/ai/speak",json={"text":"test"}).headers["content-type"],"audio/wav")
    def test_provider_error_sanitized(self):
        app.dependency_overrides[provider]=lambda:Sarvam("fake",httpx.MockTransport(lambda _:httpx.Response(401,text="secret")))
        self.assertEqual(self.client.post("/api/v1/ai/extract",json={"text":"test","reference_date":DATE}).json(),{"detail":"Sarvam request failed or returned invalid data"})
    def test_invalid_model_output(self):
        app.dependency_overrides[provider]=lambda:Sarvam("fake",httpx.MockTransport(lambda _:httpx.Response(200,json={"choices":[{"message":{"content":"not JSON"}}]})))
        self.assertEqual(self.client.post("/api/v1/ai/extract",json={"text":"test","reference_date":DATE}).status_code,502)

    def test_wav_duration_and_header(self):
        for raw,code in [(b"garbage",400),(wav(31),413)]:
            r=self.client.post("/api/v1/ai/transcribe",files={"audio":("clip.wav",raw,"audio/wav")},data={"language":"te-IN"})
            self.assertEqual(r.status_code,code)
    def test_hosted_blocks_anonymous_ai(self):
        with patch.dict("os.environ",{"PAISAMITRA_PUBLIC":"1","PAISAMITRA_DEMO_ACCESS":"a"*20}):
            r=self.client.post("/api/v1/ai/extract",json={"text":"test","reference_date":DATE})
            self.assertEqual(r.status_code,403)
            self.assertEqual(self.post([event("cash_sale")]).status_code,200)
    def test_hosted_budget_zero(self):
        with patch.dict("os.environ",{"PAISAMITRA_PUBLIC":"1","PAISAMITRA_DEMO_ACCESS":"a"*20,"PAISAMITRA_AI_CALL_LIMIT":"0"}):
            r=self.client.post("/api/v1/ai/extract",headers={"X-Demo-Access":"a"*20},json={"text":"test","reference_date":DATE})
            self.assertEqual(r.status_code,429)

if __name__ == "__main__":
    unittest.main()
