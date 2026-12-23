import io, os, re, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import engine

# Isolate persistent database from any user's data.
DATA = tempfile.TemporaryDirectory()
os.environ["FREEREAD_DATA"] = DATA.name
from app import app, TOKEN
from fastapi.testclient import TestClient
from docx import Document

class HelpersTest(unittest.TestCase):
    def test_paragraphs(self):
        self.assertEqual(engine.paragraphs("a\n\nb"), ["a","b"])
    def test_chunks(self):
        values=list(engine.chunks("one two three four",7))
        self.assertTrue(all(len(x)<=7 for x in values))
        self.assertEqual(" ".join(values),"one two three four")
    def test_terminology_exact_placeholder(self):
        with patch.object(engine,"infer",side_effect=lambda text:text):
            result,warnings=engine.translate_paragraph("flood risk is 20%.", {"flood risk":"洪涝风险"})
        self.assertEqual(result,"洪涝风险 is 20%.")
        self.assertEqual(warnings,[])
    def test_terminology_fallback(self):
        with patch.object(engine,"infer",return_value="译文"):
            result,warnings=engine.translate_paragraph("flood risk 20%", {"flood risk":"洪涝风险"})
        self.assertEqual(result,"译文")
        self.assertTrue(warnings)
    def test_output_length_cap_recursively_splits_source_tokens(self):
        class FakeTokenizer:
            def decode(self, tokens):
                return "中文译文"
        class Hypothesis:
            def __init__(self, tokens): self.hypotheses = [tokens]
        class FakeTranslator:
            def __init__(self): self.calls = 0
            def translate_batch(self, batch, **kwargs):
                self.calls += 1
                source_tokens = batch[0]
                # Simulate the model hitting its decoder cap for long source input.
                output = ["x"] * 512 if len(source_tokens) > 60 else ["zh"]
                return [Hypothesis(output)]
        fake = FakeTranslator()
        with patch.object(engine, "_translator", fake), patch.object(engine, "_tokenizer", FakeTokenizer()), patch.object(engine, "_prefix", ""):
            result = engine._translate_token_segment(["▁word"] * 120)
        self.assertIn("中文译文", result)
        self.assertGreater(fake.calls, 1)

    def test_missing_model_not_ready(self):
        with patch.object(engine,"bundled_model",return_value=Path(DATA.name)/"not-found"), patch.object(engine,"_translator",None), patch.object(engine,"_tokenizer",None):
            with self.assertRaises(RuntimeError):
                engine.install_local_model()
    def test_api_and_documents(self):
        headers={"host":"127.0.0.1:8765","X-FreeRead-Token":TOKEN}
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/engine",headers={"host":"127.0.0.1:8765"}).status_code,401)
            self.assertEqual(client.get("/",headers={"host":"bad.example"}).status_code,403)
            b=io.BytesIO()
            d=Document();d.add_paragraph("Flood risk.");d.save(b)
            response=client.post("/api/extract",headers=headers,files={"file":("paper.docx",b.getvalue())})
            self.assertEqual(response.json()["text"],"Flood risk.")
            response=client.post("/api/export",headers=headers,json={"title":"Test","layout":"side","pairs":[{"source":"Flood risk.","translation":"洪涝风险。"}]})
            self.assertEqual(response.status_code,200)
            self.assertEqual(Document(io.BytesIO(response.content)).tables[0].cell(1,1).text,"洪涝风险。")
    @unittest.skipUnless((engine.bundled_model()/"model-manifest.json").exists(),"Prepared model missing")
    def test_real_translation(self):
        self.assertTrue(engine.self_test()["ok"])
if __name__=="__main__": unittest.main()
