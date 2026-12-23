"""Offline-first English -> Chinese translation engine for FreeRead V1.2."""
from __future__ import annotations
import hashlib, json, os, re, sys, threading
from pathlib import Path

LOCK = threading.RLock()
DEFAULT_TERMS = {
    "flood risk":"洪涝风险", "urban resilience":"城市韧性",
    "spatial mismatch":"空间错配", "extreme rainfall":"极端降雨",
    "exposure":"暴露度", "vulnerability":"脆弱性",
    "hazard":"危险性", "resilience":"韧性",
    "LightGBM":"LightGBM", "SHAP":"SHAP",
}

def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent

def bundled_model() -> Path:
    return app_root() / "assets" / "models"

_translator = None
_tokenizer = None
_prefix = ""

def ready() -> bool:
    return _translator is not None and _tokenizer is not None

def _verify_files(root):
    manifest = json.loads((root / "model-manifest.json").read_text(encoding="utf-8"))
    required = {"metadata.json", "README.md", "sentencepiece.model", "model/model.bin",
                "model/config.json", "model/shared_vocabulary.json"}
    if set(manifest["files"]) != required:
        raise RuntimeError("模型清单不完整，请重新安装完整版本")
    for name in required:
        with (root / name).open("rb") as f:
            actual = hashlib.file_digest(f, "sha256").hexdigest()
        if actual != manifest["files"][name]:
            raise RuntimeError("模型文件校验失败：" + name)

def install_local_model() -> str:
    """Load immutable bundled CT2/SPM assets; no network or pickle."""
    global _translator, _tokenizer, _prefix
    with LOCK:
        if ready():
            return _infer_loaded("This is an offline translation test.")
        root = bundled_model()
        if not (root / "model-manifest.json").is_file():
            raise RuntimeError("安装包缺少模型文件，请重新安装完整版本")
        _verify_files(root)
        import ctranslate2
        import sentencepiece
        metadata = json.loads((root/"metadata.json").read_text(encoding="utf-8"))
        if (metadata.get("from_code"), metadata.get("to_code")) != ("en", "zh"):
            raise RuntimeError("安装包模型语言不匹配")
        tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(root/"sentencepiece.model"))
        engine = ctranslate2.Translator(str(root/"model"), device="cpu", compute_type="auto",
                                       inter_threads=1, intra_threads=min(4, os.cpu_count() or 1))
        _tokenizer, _translator, _prefix = tokenizer, engine, metadata.get("target_prefix", "")
        try:
            translated = _infer_loaded("This is an offline translation test.")
            if not re.search(r"[\u3400-\u9fff]", translated):
                raise RuntimeError("模型未产生中文译文")
            return translated
        except Exception:
            _translator = _tokenizer = None
            raise

def _bounded_tokens(text, limit=100):
    tokens = _tokenizer.encode(text, out_type=str)
    if len(tokens) <= limit:
        if tokens:
            yield tokens
        return
    middle = len(text)//2
    cut = text.rfind(" ", 0, middle+1)
    if cut < middle//2 or cut <= 0:
        cut = middle
    if cut <= 0:
        raise RuntimeError("输入无法安全切分")
    yield from _bounded_tokens(text[:cut].strip(), limit)
    yield from _bounded_tokens(text[cut:].strip(), limit)

def _translate_token_segment(tokens, depth=0):
    """Translate one source-token segment; recursively split if decoding hits its cap."""
    if not tokens:
        return ""
    kwargs = dict(beam_size=4, replace_unknowns=True, max_input_length=0,
                  max_decoding_length=512, max_batch_size=1, batch_type="tokens",
                  length_penalty=0.2)
    if _prefix:
        kwargs["target_prefix"] = [[_prefix]]
    outputs = _translator.translate_batch([tokens], **kwargs)
    out_tokens = list(outputs[0].hypotheses[0])
    if _prefix and out_tokens and out_tokens[0] == _prefix:
        out_tokens = out_tokens[1:]

    # CTranslate2 stops at max_decoding_length. A capped result is not accepted
    # as a complete translation: split the corresponding source tokens and retry.
    if len(out_tokens) >= 500:
        if len(tokens) <= 8 or depth >= 8:
            raise RuntimeError("译文仍达到模型长度上限；该句过长或模型输出异常")
        mid = len(tokens) // 2
        # Prefer a SentencePiece word boundary near the midpoint.
        candidates = [i for i in range(max(1, mid-12), min(len(tokens)-1, mid+12))
                      if str(tokens[i]).startswith("▁")]
        cut = min(candidates, key=lambda i: abs(i-mid)) if candidates else mid
        left = _translate_token_segment(tokens[:cut], depth+1)
        right = _translate_token_segment(tokens[cut:], depth+1)
        return (left + " " + right).strip()

    decoded = _tokenizer.decode(out_tokens).replace("▁", " ").strip()
    if not decoded:
        raise RuntimeError("模型返回空译文，请缩短段落重试")
    return decoded


def _infer_loaded(text):
    # Use short token windows. If the model still reaches its output cap, the
    # matching source window is recursively split rather than failing the PDF task.
    pieces = []
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    for sentence in sentences:
        for source_tokens in _bounded_tokens(sentence, limit=100):
            pieces.append(_translate_token_segment(source_tokens))
    return " ".join(x for x in pieces if x).strip()

def infer(text: str) -> str:
    with LOCK:
        if not ready():
            install_local_model()
        return _infer_loaded(text)

def self_test():
    import socket
    from unittest.mock import patch
    from importlib.metadata import version
    def blocked(*args, **kwargs):
        raise AssertionError("Unexpected network connection during offline translation")
    with patch.object(socket.socket, "connect", blocked), patch.object(socket.socket, "connect_ex", blocked), patch.object(socket, "create_connection", blocked), patch.object(socket, "getaddrinfo", blocked):
        install_local_model()
        samples = ["This is an offline translation test.", "Urban flooding threatens public safety.",
                   "The study evaluates flood risk and urban resilience in Beijing."]
        results = []
        for source in samples:
            translated, warnings = translate_paragraph(source, DEFAULT_TERMS, academic=True)
            if not translated.strip() or not re.search(r"[\u3400-\u9fff]", translated) or translated == source:
                raise RuntimeError("Real English-to-Chinese verification failed: " + source)
            results.append({"source": source, "translation": translated, "warnings": warnings})
        return {"ok": True, "engine": "CTranslate2", "ctranslate2": version("ctranslate2"),
                "sentencepiece": version("sentencepiece"), "network_guard": "Python socket/DNS blocked",
                "samples": results}

def paragraphs(text: str):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text.replace("\r\n","\n")) if p.strip()]

def chunks(text: str, limit: int = 300):
    pending = ""
    for sentence in re.split(r"(?<=[.!?;])\s+", text):
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if pending:
                yield pending
                pending = ""
            yield sentence[:cut].strip()
            sentence = sentence[cut:].lstrip()
        if pending and len(pending) + len(sentence) + 1 > limit:
            yield pending
            pending = ""
        pending = (pending + " " + sentence).strip()
    if pending:
        yield pending

def translate_paragraph(text: str, terms=None, academic=True):
    terms = terms or {}
    protected, warnings, result = [], [], []
    keys = sorted((k for k in terms if k.strip()), key=len, reverse=True)
    patterns = [r"https?://[^\s]+", r"\b10\.\d{4,9}/[^\s]+",
                r"\[\d+(?:\s*[,–-]\s*\d+)*\]",
                r"(?<!\w)[+-]?\d+(?:[.,]\d+)*(?:\s?%|\s?°[CF])?(?!\w)"]
    if keys:
        patterns.insert(0, r"(?<!\w)(?:" + "|".join(re.escape(k) for k in keys) + r")(?!\w)")
    term_map = {k.casefold():v for k,v in terms.items()}
    for part in chunks(text):
        protected.clear()
        def mask(m):
            token = f"ZXQ{len(protected):04d}QXZ"
            protected.append((token, term_map.get(m.group().casefold(), m.group())))
            return token
        masked = re.sub("|".join(patterns), mask, part, flags=re.I) if academic else part
        translated = infer(masked)
        if academic and protected:
            if all(translated.count(k) == 1 for k,_ in protected):
                for k,v in protected:
                    translated = translated.replace(k,v)
            else:
                warnings.append("部分术语、数字或引文标记未能自动保留，请核对")
                translated = infer(part)
        result.append(translated)
    return " ".join(result), sorted(set(warnings))
