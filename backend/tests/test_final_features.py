import json, unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from app.main import app,provider
from app.sarvam import Sarvam
from test_foundation import wav
DATE="2026-12-26"
EVENT={"kind":"cash_sale","amount_paise":50000,"date":DATE,"party":None,"note":""}
class FinalFeatures(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app); self.paths=[]
        def mock(req):
            self.paths.append(req.url.path)
            if req.url.path=="/v2/dictate":
                self.assertIn(b"or-IN",req.content)
                return httpx.Response(200,json={"text":"500 INR","transcript":"five hundred","degraded":None})
            if req.url.path=="/v2/chat/completions":
                self.assertEqual(json.loads(req.content)["model"],"gemma4")
                return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"events":[EVENT],"questions":[]})}}]})
            raise AssertionError(req.url.path)
        app.dependency_overrides[provider]=lambda:Sarvam("fake-test",httpx.MockTransport(mock))
    def tearDown(self):app.dependency_overrides.clear()
    def body(self,amount=50000):return {"text":"Cash sale 500 INR","language":"en-IN","reference_date":DATE,"draft":{"events":[{**EVENT,"amount_paise":amount}],"questions":[]}}
    def test_dictation_raw_review(self):
        r=self.client.post("/api/v1/ai/dictate",files={"audio":("r.wav",wav(),"audio/wav")},data={"language":"od-IN"})
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()["transcript"],"five hundred");self.assertFalse(r.json()["saved"])
    def test_dictate_duration(self):
        r=self.client.post("/api/v1/ai/dictate",files={"audio":("r.wav",wav(31),"audio/wav")},data={"language":"od-IN"})
        self.assertEqual(r.status_code,413);self.assertEqual(self.paths,[])
    def test_model_agreement_and_disagreement(self):
        for amount,agrees in [(50000,True),(60000,False)]:
            r=self.client.post("/api/v1/ai/second-opinion",json=self.body(amount));self.assertEqual(r.status_code,200);self.assertEqual(r.json()["agrees"],agrees);self.assertFalse(r.json()["saved"])
    def test_new_products_gated(self):
        with patch.dict("os.environ",{"PAISAMITRA_PUBLIC":"1","PAISAMITRA_DEMO_ACCESS":"a"*20}):
            self.assertEqual(self.client.post("/api/v1/ai/second-opinion",json=self.body()).status_code,403)
            self.assertEqual(self.client.post("/api/v1/ai/dictate",files={"audio":("r.wav",wav(),"audio/wav")},data={"language":"od-IN"}).status_code,403)
        self.assertEqual(self.paths,[])
