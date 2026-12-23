from pathlib import Path
from contextlib import contextmanager
import os, sys, sqlite3, uuid, json, secrets, threading, io
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table
from pypdf import PdfReader
import engine
from task_manager import TaskManager
from pdf_processor import extract_task_chunks, sha256

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DATA = Path(os.environ.get("FREEREAD_DATA", str(Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share"))/"FreeRead_V1.2.2")))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA/"freeread.sqlite3"
TOKEN_FILE = DATA/"access-token.txt"
if not TOKEN_FILE.exists():
    TOKEN_FILE.write_text(secrets.token_urlsafe(32), encoding="ascii")
TOKEN = TOKEN_FILE.read_text(encoding="ascii").strip()
HOST = "127.0.0.1:8765"
app = FastAPI(title="FreeRead V1.2.2", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^(chrome-extension|moz-extension)://[a-zA-Z0-9-]+$", allow_methods=["GET","POST","PUT","DELETE","OPTIONS"], allow_headers=["Content-Type","X-FreeRead-Token"], max_age=600)
state = {"installing":False, "message":""}
STATE_LOCK = threading.Lock()
shutdown_callback = None

@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method != "OPTIONS" and request.headers.get("host") != HOST:
        return JSONResponse({"detail":"仅允许本机访问"}, status_code=403)
    if request.url.path.startswith("/api/") and request.method != "OPTIONS":
        if not secrets.compare_digest(request.headers.get("x-freeread-token",""), TOKEN):
            return JSONResponse({"detail":"请在工作台重新获取连接码"}, status_code=401)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response

@contextmanager
def db():
    # sqlite3.Connection's context manager commits/rolls back but does NOT close.
    # Explicitly close every connection so Windows can release the database file.
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()
with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY,title TEXT,created TEXT,pairs TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT)")

def get_terms():
    with db() as c: row=c.execute("SELECT value FROM settings WHERE key='terms'").fetchone()
    return json.loads(row[0]) if row else engine.DEFAULT_TERMS

task_manager = TaskManager(DB, engine.translate_paragraph, get_terms)

@app.on_event("startup")
def start_task_worker():
    task_manager.start()

@app.on_event("shutdown")
def stop_task_worker():
    task_manager.close()

class Translate(BaseModel):
    text:str=Field(min_length=1,max_length=16000)
    academic:bool=True
class Pair(BaseModel):
    source:str
    translation:str
    warning:str=""
class Record(BaseModel):
    title:str=Field(default="未命名文章",max_length=300)
    pairs:list[Pair]=Field(max_length=5000)
class Export(Record):
    layout:str="inline"

@app.get("/health")
def health(): return {"app":"FreeRead","version":"1.2.2"}

@app.get("/", response_class=HTMLResponse)
def home():
    return (ROOT/"frontend/index.html").read_text(encoding="utf-8").replace("__FREEREAD_TOKEN__",TOKEN)

@app.get("/api/engine")
def status():
    ok=engine.ready()
    return {"ready":ok and not state["installing"], **state,
            "message":state["message"] or ("本地模型已就绪" if ok else "尚未加载安装包内的模型")}

@app.post("/api/install")
def install():
    with STATE_LOCK:
        if state["installing"]: return state
        if engine.ready(): return state
        state.update(installing=True,message="正在加载安装包内模型，不会联网下载。")
    def work():
        try:
            engine.install_local_model()
            state["message"]="本地模型已就绪，可以断网翻译。"
        except Exception as e:
            state["message"]="本地模型加载失败："+str(e)
        finally:
            with STATE_LOCK:
                state["installing"]=False
    threading.Thread(target=work,daemon=True).start()
    return state

@app.get("/api/terms")
def terms(): return get_terms()
@app.put("/api/terms")
def terms_save(values:dict[str,str]):
    if len(values)>1000 or any(not k.strip() or len(k)>200 or len(v)>300 for k,v in values.items()):
        raise HTTPException(400,"术语数量或长度超限")
    with db() as c: c.execute("INSERT OR REPLACE INTO settings VALUES ('terms',?)",(json.dumps(values,ensure_ascii=False),))
    return values

@app.post("/api/translate")
def translate(req:Translate):
    if not req.text.strip(): raise HTTPException(400,"请输入英文")
    if state["installing"]: raise HTTPException(409,"模型初始化中")
    try:
        result,warnings=engine.translate_paragraph(req.text,get_terms(),req.academic)
        return {"source":req.text,"translation":result,"warning":"；".join(warnings)}
    except Exception as e: raise HTTPException(503,str(e)) from e

@app.post("/api/extract")
async def extract(file:UploadFile=File(...)):
    raw=await file.read(30*1024*1024+1)
    if len(raw)>30*1024*1024: raise HTTPException(413,"文件超过30MB")
    name=file.filename or "document"; suffix=Path(name).suffix.lower(); paras=[]; warnings=[]
    try:
        if suffix==".txt": paras=engine.paragraphs(raw.decode("utf-8-sig"))
        elif suffix==".docx":
            doc=Document(io.BytesIO(raw))
            for el in doc.element.body:
                if el.tag==qn("w:p"):
                    p=Paragraph(el,doc)
                    if p.text.strip(): paras.append(p.text.strip())
                elif el.tag==qn("w:tbl"):
                    for row in Table(el,doc).rows: paras.append(" | ".join(c.text for c in row.cells))
            warnings.append("已提取正文和表格；图片、页眉页脚及复杂公式排版不保留。")
        elif suffix==".pdf":
            pdf=PdfReader(io.BytesIO(raw))
            for i,page in enumerate(pdf.pages,1):
                text=page.extract_text() or ""
                if text.strip(): paras.extend(" ".join(x.split()) for x in text.split("\n\n") if x.strip())
                else: warnings.append(f"第{i}页没有可提取文字")
            warnings.append("PDF双栏、公式及图表可能出现提取顺序错误；请核对原文。")
        else: raise HTTPException(415,"支持 .docx、.pdf、UTF-8 .txt")
    except HTTPException: raise
    except Exception as e: raise HTTPException(400,"无法读取文件："+str(e))
    if not paras: raise HTTPException(422,"未提取到正文；扫描PDF需先OCR")
    return {"filename":name,"text":"\n\n".join(paras),"warning":"；".join(warnings)}


@app.post("/api/tasks")
async def create_translation_task(
    file: UploadFile = File(...),
    page_start: int | None = None,
    page_end: int | None = None,
    academic: bool = Form(True)
):
    """Create a persistent PDF/DOCX/TXT translation task and queue it locally."""
    raw = await file.read(30 * 1024 * 1024 + 1)
    if len(raw) > 30 * 1024 * 1024:
        raise HTTPException(413, "文件超过30MB")
    filename = file.filename or "document"
    try:
        chunks, warnings, page_count, start, end = extract_task_chunks(
            filename, raw, page_start, page_end
        )
        mode = "full" if start is None or (start == 1 and end == page_count) else "range"
        task_id = task_manager.create(
            title=Path(filename).stem or "未命名文章",
            filename=filename,
            file_sha256=sha256(raw),
            mode=mode,
            page_start=start,
            page_end=end,
            academic=academic,
            chunks=chunks,
        )
        return {
            "id": task_id, "status": "queued", "filename": filename,
            "total_chunks": len(chunks), "page_count": page_count,
            "page_start": start, "page_end": end,
            "warnings": warnings
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(400, "文件解析失败：" + str(exc)) from exc

@app.get("/api/tasks")
def list_translation_tasks():
    return task_manager.list()

@app.get("/api/tasks/{task_id}")
def get_translation_task(task_id: str):
    try:
        return task_manager.get(task_id)
    except KeyError:
        raise HTTPException(404, "翻译任务不存在")

@app.post("/api/tasks/{task_id}/pause")
def pause_translation_task(task_id: str):
    try:
        return {"id": task_id, "status": task_manager.pause(task_id)}
    except KeyError:
        raise HTTPException(404, "翻译任务不存在")

@app.post("/api/tasks/{task_id}/resume")
def resume_translation_task(task_id: str):
    try:
        return {"id": task_id, "status": task_manager.resume(task_id)}
    except KeyError:
        raise HTTPException(404, "翻译任务不存在")

@app.post("/api/tasks/{task_id}/retry")
def retry_translation_task(task_id: str):
    try:
        return {"id": task_id, "status": task_manager.retry_failed(task_id)}
    except KeyError:
        raise HTTPException(404, "翻译任务不存在")

@app.delete("/api/tasks/{task_id}")
def delete_translation_task(task_id: str):
    try:
        task_manager.delete(task_id)
        return {"ok": True}
    except KeyError:
        raise HTTPException(404, "翻译任务不存在")

@app.post("/api/tasks/{task_id}/export")
def export_translation_task(task_id: str, layout: str = "side"):
    try:
        task = task_manager.get(task_id)
    except KeyError:
        raise HTTPException(404, "翻译任务不存在")
    pairs = [
        {"source": ("[第{}页]\n".format(row["page_no"]) if row["page_no"] else "") + row["source"],
         "translation": row["translation"], "warning": row["warning"]}
        for row in task["chunks"] if row["status"] == "completed"
    ]
    if not pairs:
        raise HTTPException(409, "当前任务尚无可导出的译文")
    doc = Document()
    doc.add_heading(task["title"], 0)
    doc.add_paragraph(
        f"来源文件：{task['filename']}；任务状态：{task['status']}；"
        f"已完成 {task['completed_chunks']}/{task['total_chunks']} 段。"
    )
    if layout == "side":
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "English"
        table.rows[0].cells[1].text = "中文"
        for item in pairs:
            cells = table.add_row().cells
            cells[0].text = item["source"]
            cells[1].text = item["translation"]
    else:
        for item in pairs:
            if layout != "chinese":
                doc.add_paragraph(item["source"])
            doc.add_paragraph(item["translation"])
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="FreeRead_Task.docx"'}
    )

@app.post("/api/history")
def save(r:Record):
    rid=str(uuid.uuid4())
    with db() as c: c.execute("INSERT INTO records VALUES (?,?,?,?)",(rid,r.title,datetime.now().isoformat(timespec="seconds"),json.dumps([p.model_dump() for p in r.pairs],ensure_ascii=False)))
    return {"id":rid}
@app.get("/api/history")
def history():
    with db() as c: return [dict(x) for x in c.execute("SELECT id,title,created FROM records ORDER BY created DESC LIMIT 500")]
@app.get("/api/history/{rid}")
def history_item(rid:str):
    with db() as c: x=c.execute("SELECT * FROM records WHERE id=?",(rid,)).fetchone()
    if not x: raise HTTPException(404,"记录不存在")
    return {"id":x["id"],"title":x["title"],"pairs":json.loads(x["pairs"])}
@app.delete("/api/history/{rid}")
def delete(rid:str):
    with db() as c: c.execute("DELETE FROM records WHERE id=?",(rid,))
    return {"ok":True}
@app.post("/api/export")
def export(r:Export):
    doc=Document(); doc.add_heading(r.title,0)
    if r.layout=="side":
        table=doc.add_table(rows=1,cols=2); table.style="Table Grid"
        table.rows[0].cells[0].text="English"; table.rows[0].cells[1].text="中文"
        for p in r.pairs:
            cells=table.add_row().cells; cells[0].text=p.source; cells[1].text=p.translation
    else:
        for p in r.pairs:
            if r.layout!="chinese": doc.add_paragraph(p.source)
            doc.add_paragraph(p.translation)
    buf=io.BytesIO(); doc.save(buf); buf.seek(0)
    return StreamingResponse(buf,media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={"Content-Disposition":'attachment; filename="FreeRead.docx"'})

@app.post("/api/quit")
def quit_app():
    # Only authenticated local user requests can stop this process.
    if state["installing"]:
        raise HTTPException(409, "模型加载中，请稍后退出")
    if shutdown_callback is None:
        raise HTTPException(503, "当前启动方式不支持退出按钮")
    threading.Timer(0.6, shutdown_callback).start()
    return {"ok":True}
