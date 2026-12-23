"""Document extraction helpers for resumable translation tasks."""
from __future__ import annotations
import hashlib, io, re
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table
from pypdf import PdfReader

MAX_UPLOAD_BYTES = 30 * 1024 * 1024
MAX_CHUNK_CHARS = 1200

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _clean_paragraphs(text: str):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Keep paragraph boundaries; collapse soft line wraps inside a paragraph.
    blocks = re.split(r"\n\s*\n", text)
    for block in blocks:
        value = re.sub(r"[ \t]*\n[ \t]*", " ", block)
        value = re.sub(r"[ \t]{2,}", " ", value).strip()
        if value:
            yield value

def _split_long(text: str, limit: int = MAX_CHUNK_CHARS):
    # Prefer sentence boundaries, then whitespace. Preserve every source character
    # apart from boundary whitespace, which is not semantically significant.
    remaining = text.strip()
    while len(remaining) > limit:
        window = remaining[:limit + 1]
        cut = max(window.rfind(x) for x in (". ", "? ", "! ", "; ", ": "))
        if cut < int(limit * 0.45):
            cut = window.rfind(" ")
        if cut < int(limit * 0.45):
            cut = limit
        else:
            cut += 1
        part = remaining[:cut].strip()
        if part:
            yield part
        remaining = remaining[cut:].strip()
    if remaining:
        yield remaining

def extract_task_chunks(filename: str, data: bytes, page_start: int | None = None,
                        page_end: int | None = None):
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("文件超过30MB")
    suffix = Path(filename).suffix.lower()
    result = []
    warnings = []
    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        count = len(reader.pages)
        start = page_start or 1
        end = page_end or count
        if start < 1 or end < start or end > count:
            raise ValueError(f"页码范围无效：PDF共{count}页，请输入1—{count}之间的起止页码")
        for page_no in range(start, end + 1):
            raw = reader.pages[page_no - 1].extract_text() or ""
            paragraphs = list(_clean_paragraphs(raw))
            if not paragraphs and raw.strip():
                paragraphs = [raw.strip()]
            if not paragraphs:
                warnings.append(f"第{page_no}页没有可提取文字（可能是扫描页）")
            for paragraph in paragraphs:
                result.extend((page_no, part) for part in _split_long(paragraph))
        if not result:
            raise ValueError("所选 PDF 页面没有可提取文字；扫描件需要先进行 OCR")
        warnings.append("PDF 双栏、公式、图表及页眉页脚的提取顺序可能与原版不同，请核对。")
        return result, warnings, count, start, end
    if page_start is not None or page_end is not None:
        raise ValueError("页码范围仅适用于 PDF 文件")
    if suffix == ".txt":
        text = data.decode("utf-8-sig")
        paragraphs = list(_clean_paragraphs(text))
    elif suffix == ".docx":
        doc = Document(io.BytesIO(data))
        paragraphs = []
        for element in doc.element.body:
            if element.tag == qn("w:p"):
                p = Paragraph(element, doc)
                if p.text.strip():
                    paragraphs.append(p.text.strip())
            elif element.tag == qn("w:tbl"):
                for row in Table(element, doc).rows:
                    value = " | ".join(cell.text.strip() for cell in row.cells).strip()
                    if value:
                        paragraphs.append(value)
        warnings.append("Word 已提取正文和表格；图片、页眉页脚及复杂公式不保留。")
    else:
        raise ValueError("支持 PDF、DOCX 和 UTF-8 TXT 文件")
    for paragraph in paragraphs:
        result.extend((None, part) for part in _split_long(paragraph))
    if not result:
        raise ValueError("未提取到正文")
    return result, warnings, None, None, None
