import unittest
from unittest.mock import patch
import json
import httpx
from fastapi.testclient import TestClient
from app.main import app, provider
from app.sarvam import Sarvam
JOB="019ff577-91b7-7dde-b128-c5f418d06881"
PNG=b"\x89PNG\r\n\x1a\n"+"synthetic".encode()

class ScoringFeatures(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.paths=[]
        def mock(req):
            self.paths.append(req.url.path)
            if req.url.path=="/translate":
                self.assertEqual(json.loads(req.content)["target_language_code"],"ta-IN")
                return httpx.Response(200,json={"translated_text":"விற்பனை 500 ரூபாய்"})
            if req.url.path=="/v2/systemone":
                self.assertEqual(json.loads(req.content)["model"],"sarvam-prism")
                return httpx.Response(200,json={"answers":{"category":{"choice":"utilities","probabilities":{"utilities":.95}}}})
            if req.url.path=="/doc-ai/v1/job/parse":
                self.assertIn(b"receipt.png",req.content)
                return httpx.Response(201,json={"job_id":JOB,"status":"pending"})
            if req.url.path.endswith("/status"):
                return httpx.Response(200,json={"status":"completed"})
            if req.url.path.endswith("/results"):
                return httpx.Response(200,json={"documents":[{"pages":[{"blocks":[{"reading_order":2,"text":"Total 100 INR"},{"reading_order":1,"text":"Electricity"}]}]}]})
            raise AssertionError(req.url.path)
        app.dependency_overrides[provider]=lambda:Sarvam("fake-test-only",httpx.MockTransport(mock))
    def tearDown(self):
        app.dependency_overrides.clear()
    def test_translation(self):
        r=self.client.post("/api/v1/ai/translate",json={"text":"Sales 500 rupees","language":"ta-IN"})
        self.assertEqual(r.status_code,200); self.assertFalse(r.json()["saved"])
    def test_prism(self):
        r=self.client.post("/api/v1/ai/classify",json={"text":"Electricity bill"})
        self.assertEqual(r.json(),{"category":"utilities","probability":.95,"review_required":True})
    def test_receipt_order_and_no_save(self):
        r=self.client.post("/api/v1/ai/receipt",files={"image":("receipt.png",PNG,"image/png")},data={"language":"en-IN"})
        self.assertEqual(r.status_code,200); self.assertEqual(r.json(),{"text":"Electricity\nTotal 100 INR","saved":False})
        self.assertEqual(len(self.paths),3)
    def test_receipt_invalid(self):
        r=self.client.post("/api/v1/ai/receipt",files={"image":("x.png",b"invalid","image/png")},data={"language":"en-IN"})
        self.assertEqual(r.status_code,400); self.assertEqual(self.paths,[])
    def test_public_gate(self):
        with patch.dict("os.environ",{"PAISAMITRA_PUBLIC":"1","PAISAMITRA_DEMO_ACCESS":"a"*20}):
            for route,body in [("translate",{"text":"Sales 500","language":"ta-IN"}),("classify",{"text":"Rent"})]:
                self.assertEqual(self.client.post("/api/v1/ai/"+route,json=body).status_code,403)
            self.assertEqual(self.client.post("/api/v1/ai/receipt",files={"image":("r.png",PNG,"image/png")},data={"language":"en-IN"}).status_code,403)
        self.assertEqual(self.paths,[])
    def test_bad_classification(self):
        app.dependency_overrides[provider]=lambda:Sarvam("mock",httpx.MockTransport(lambda _:httpx.Response(200,json={"answers":{"category":{"choice":"utilities","probabilities":{"utilities":2}}}})))
        self.assertEqual(self.client.post("/api/v1/ai/classify",json={"text":"Rent"}).status_code,502)
    def test_failed_receipt(self):
        def mock(req):
            return httpx.Response(200,json={"job_id":JOB} if req.method=="POST" else {"status":"partially_completed"})
        app.dependency_overrides[provider]=lambda:Sarvam("mock",httpx.MockTransport(mock))
        self.assertEqual(self.client.post("/api/v1/ai/receipt",files={"image":("r.png",PNG,"image/png")},data={"language":"en-IN"}).status_code,502)
