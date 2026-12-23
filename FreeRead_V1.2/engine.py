"""Offline-first English -> Chinese translation engine for FreeRead V1.2."""
from __future__ import annotations
import os, re, sys, threading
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

def ready() -> bool:
    try:
        from argostranslate import package
        return any(p.from_code == "en" and p.to_code == "zh"
                   for p in package.get_installed_packages())
    except Exception:
        return False

def install_local_model() -> str:
    """Install only from the model archive bundled with the application. Never access network."""
    from argostranslate import package, translate
    model_dir = bundled_model()
    archives = sorted(model_dir.glob("*.argosmodel"))
    if not archives:
        raise RuntimeError("安装包中没有英译中模型文件。请重新下载安装完整版本。")
    with LOCK:
        if not ready():
            package.install_from_path(str(archives[0]))
        if hasattr(translate.get_installed_languages, "cache_clear"):
            translate.get_installed_languages.cache_clear()
        result = translate.translate("This is an offline translation test.", "en", "zh")
        if not result or not result.strip():
            raise RuntimeError("本地模型初始化测试失败。")
        return result

def infer(text: str) -> str:
    from argostranslate import translate
    with LOCK:
        if not ready():
            raise RuntimeError("本地英译中模型尚未就绪，请点击“检查并初始化本地模型”。")
        return translate.translate(text, "en", "zh")

def paragraphs(text: str):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text.replace("\r\n","\n")) if p.strip()]

def chunks(text: str, limit: int = 600):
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
