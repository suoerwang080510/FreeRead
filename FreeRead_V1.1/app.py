from pathlib import Path
import os, sys, sqlite3, uuid, json, io, secrets, threading
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table
from pypdf import PdfReader
import engine

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DATA = Path(os.environ.get("FREEREAD_DATA", str(Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share"))/"FreeRead")))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA/"freeread.sqlite3"
TOKEN_FILE = DATA/"access-token.txt"
if not TOKEN_FILE.exists():
    TOKEN_FILE.write_text(secrets.token_urlsafe(32), encoding="ascii")
TOKEN = TOKEN_FILE.read_text(encoding="ascii").strip()
HOST = "127.0.0.1:8765"
app = FastAPI(title="FreeRead", docs_url=None, redoc_url=None, openapi_url=None)
# Only browser extensions may call the local API cross-origin. The service remains bound to 127.0.0.1.
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^(chrome-extension|moz-extension)://[a-zA-Z0-9-]+$", allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "X-FreeRead-Token"], max_age=600)
state = {"installing":False, "message":""}

@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)
    if request.headers.get("host") != HOST:
        return JSONResponse({"detail":"仅允许本机访问"}, status_code=403)
    if request.url.path.startswith("/api/") and not secrets.compare_digest(request.headers.get("x-freeread-token",""), TOKEN):
        return JSONResponse({"detail":"请在工作台重新获取连接码"}, status_code=401)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; connect-src 'self'"
    return response

def db():
    conn=sqlite3.connect(DB)
    conn.row_factory=sqlite3.Row
    return conn
with db() as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, title TEXT, created TEXT, pairs TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")

def get_terms():
    with db() as conn:
        row=conn.execute("SELECT value FROM settings WHERE key='terms'").fetchone()
    return json.loads(row[0]) if row else engine.DEFAULT_TERMS

class Translate(BaseModel):
    text: str = Field(min_length=1,max_length=16000)
    academic: bool = True
class Pair(BaseModel):
    source: str
    translation: str
    warning: str = ""
class Record(BaseModel):
    title: str = Field(default="未命名文章",max_length=300)
    pairs: list[Pair] = Field(max_length=5000)
class Export(Record):
    layout: str = "inline"

@app.get("/",response_class=HTMLResponse)
def home():
    return (ROOT/"frontend/index.html").read_text(encoding="utf-8").replace("__FREEREAD_TOKEN__",TOKEN)

@app.get("/api/engine")
def status():
    try:
        ready=engine.ready()
        return {"ready":ready and not state["installing"],**state}
    except Exception as e:
        return {"ready":False,**state,"message":state["message"] or "翻译依赖未安装："+str(e)}

@app.post("/api/install")
def install():
    if state["installing"]:
        return state
    state.update(installing=True,message="正在下载模型并初始化，首次需要联网。")
    def work():
        try:
            engine.install()
            state["message"]="模型初始化完成。可断网翻译。"
        except Exception as e:
            state["message"]="安装失败："+str(e)+"；请检查网络并重试。"
        finally:
            state["installing"]=False
    threading.Thread(target=work,daemon=True).start()
    return state

@app.get("/api/terms")
def terms(): return get_terms()
@app.put("/api/terms")
def terms_save(values: dict[str,str]):
    if len(values)>1000 or any(not k.strip() or len(k)>200 or len(v)>300 for k,v in values.items()):
        raise HTTPException(400,"术语数量或长度超限")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES ('terms',?)",(json.dumps(values,ensure_ascii=False),))
    return values

@app.post("/api/translate")
def translate(req:Translate):
    if not req.text.strip(): raise HTTPException(400,"请输入英文")
    if state["installing"]: raise HTTPException(409,"模型安装中")
    try:
        result,warnings=engine.translate_paragraph(req.text,get_terms(),req.academic)
        return {"source":req.text,"translation":result,"warning":"；".join(warnings)}
    except Exception as e:
        raise HTTPException(503,str(e)) from e

@app.post("/api/extract")
async def extract(file:UploadFile=File(...)):
    raw=await file.read(30*1024*1024+1)
    if len(raw)>30*1024*1024: raise HTTPException(413,"文件超过30MB")
    name=file.filename or "document"
    suffix=Path(name).suffix.lower()
    paras=[]
    warnings=[]
    try:
        if suffix==".txt":
            paras=engine.paragraphs(raw.decode("utf-8-sig"))
        elif suffix==".docx":
            doc=Document(io.BytesIO(raw))
            for el in doc.element.body:
                if el.tag==qn("w:p"):
                    p=Paragraph(el,doc)
                    if p.text.strip(): paras.append(p.text.strip())
                elif el.tag==qn("w:tbl"):
                    for row in Table(el,doc).rows:
                        paras.append(" | ".join(c.text for c in row.cells))
            warnings.append("正文和表格文本已提取；图片、页眉页脚、公式排版不保留。")
        elif suffix==".pdf":
            pdf=PdfReader(io.BytesIO(raw))
            for i,page in enumerate(pdf.pages,1):
                content=page.extract_text() or ""
                if not content.strip():
                    warnings.append(f"第{i}页没有可提取文字")
                    continue
                # Join wrapped lines within blocks, keep blank line separation.
                import re
                paras.extend(" ".join(x.split()) for x in re.split(r"\n\s*\n",content) if x.strip())
            warnings.append("PDF双栏、公式及图表可能出现提取顺序错误；请核对原文。")
        else: raise HTTPException(415,"支持 .docx、.pdf、UTF-8 .txt")
    except HTTPException: raise
    except Exception as e: raise HTTPException(400,"无法读取文件："+str(e))
    if not paras: raise HTTPException(422,"未提取到正文；扫描PDF需先OCR")
    return {"filename":name,"text":"\n\n".join(paras),"warning":"；".join(warnings)}

@app.post("/api/history")
def save(r:Record):
    if not r.pairs: raise HTTPException(400,"没有译文")
    rid=str(uuid.uuid4())
    with db() as c:
        c.execute("INSERT INTO records VALUES (?,?,?,?)",(rid,r.title,datetime.now().isoformat(timespec="seconds"),json.dumps([p.model_dump() for p in r.pairs],ensure_ascii=False)))
    return {"id":rid}
@app.get("/api/history")
def history():
    with db() as c: return [dict(r) for r in c.execute("SELECT id,title,created FROM records ORDER BY created DESC LIMIT 500")]
@app.get("/api/history/{rid}")
def history_item(rid:str):
    with db() as c: r=c.execute("SELECT * FROM records WHERE id=?",(rid,)).fetchone()
    if not r: raise HTTPException(404,"记录不存在")
    return {"id":r["id"],"title":r["title"],"pairs":json.loads(r["pairs"])}
@app.delete("/api/history/{rid}")
def delete(rid:str):
    with db() as c: c.execute("DELETE FROM records WHERE id=?",(rid,))
    return {"ok":True}
@app.post("/api/export")
def export(r:Export):
    doc=Document()
    doc.add_heading(r.title,0)
    if r.layout=="side":
        table=doc.add_table(rows=1,cols=2)
        table.style="Table Grid"
        table.rows[0].cells[0].text="English"
        table.rows[0].cells[1].text="中文"
        for p in r.pairs:
            cells=table.add_row().cells
            cells[0].text=p.source; cells[1].text=p.translation
    else:
        for p in r.pairs:
            if r.layout!="chinese": doc.add_paragraph(p.source)
            doc.add_paragraph(p.translation)
    buf=io.BytesIO();doc.save(buf);buf.seek(0)
    return StreamingResponse(buf,media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={"Content-Disposition":'attachment; filename="FreeRead.docx"'})
