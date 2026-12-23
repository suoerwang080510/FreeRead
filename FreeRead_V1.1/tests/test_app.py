import os,sys,tempfile,io,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
temp=tempfile.TemporaryDirectory()
os.environ["FREEREAD_DATA"]=temp.name
from fastapi.testclient import TestClient
from docx import Document
from pypdf import PdfWriter
import app,engine
from unittest.mock import patch
client=TestClient(app.app,base_url="http://127.0.0.1:8765")
H={"X-FreeRead-Token":app.TOKEN}
class TestApp(unittest.TestCase):
    def test_auth(self):
        self.assertEqual(client.get("/api/history").status_code,401)
        self.assertEqual(client.get("/",headers={"Host":"evil.test"}).status_code,403)
        self.assertIn(app.TOKEN,client.get("/").text)
    def test_extension_cors_preflight(self):
        r=client.options("/api/translate",headers={
            "Origin":"chrome-extension://abcdefghijklmnop",
            "Access-Control-Request-Method":"POST",
            "Access-Control-Request-Headers":"content-type,x-freeread-token"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers.get("access-control-allow-origin"),"chrome-extension://abcdefghijklmnop")

    def test_pipeline(self):
        with patch.object(engine,"infer",lambda t:"译 "+t):
            r=client.post("/api/translate",headers=H,json={"text":"Flood risk rose by 12% [1]."})
        self.assertEqual(r.status_code,200,r.text)
        p=r.json();self.assertIn("洪涝风险",p["translation"]);self.assertIn("12%",p["translation"]);self.assertIn("[1]",p["translation"])
        r=client.post("/api/history",headers=H,json={"title":"sample","pairs":[p]});self.assertEqual(r.status_code,200,r.text)
        rid=r.json()["id"];self.assertEqual(client.get("/api/history/"+rid,headers=H).json()["pairs"],[p])
        for layout in ["side","inline","chinese"]:
            r=client.post("/api/export",headers=H,json={"title":"sample","pairs":[p],"layout":layout})
            self.assertEqual(r.status_code,200);doc=Document(io.BytesIO(r.content))
            if layout=="side":self.assertEqual(doc.tables[0].rows[1].cells[1].text,p["translation"])
            else:self.assertEqual(doc.paragraphs[-1].text,p["translation"])
        self.assertEqual(client.delete("/api/history/"+rid,headers=H).status_code,200)
    def test_files(self):
        for name,buf in [("sample.txt",b"English\n\nSecond paragraph")]:
            r=client.post("/api/extract",headers=H,files={"file":(name,buf)});self.assertEqual(r.status_code,200);self.assertIn("Second paragraph",r.json()["text"])
        d=Document();d.add_paragraph("Before");t=d.add_table(rows=1,cols=1);t.cell(0,0).text="Table";d.add_paragraph("After");buf=io.BytesIO();d.save(buf)
        r=client.post("/api/extract",headers=H,files={"file":("sample.docx",buf.getvalue())});self.assertEqual(r.json()["text"],"Before\n\nTable\n\nAfter")
        writer=PdfWriter();writer.add_blank_page(width=100,height=100);b=io.BytesIO();writer.write(b)
        r=client.post("/api/extract",headers=H,files={"file":("blank.pdf",b.getvalue())});self.assertEqual(r.status_code,422)
    def test_warnings(self):
        _,w=engine.translate_paragraph("Flood risk 12%",engine.DEFAULT_TERMS,fn=lambda s:"中文");self.assertTrue(w)
    def test_term_settings(self):
        self.assertEqual(client.put("/api/terms",headers=H,json={"test":"测试"}).status_code,200)
        self.assertEqual(client.get("/api/terms",headers=H).json(),{"test":"测试"})
        client.put("/api/terms",headers=H,json=engine.DEFAULT_TERMS)
if __name__=="__main__":unittest.main(verbosity=2)
