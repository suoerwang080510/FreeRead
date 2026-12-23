"""Local machine translation, no cloud translation endpoint."""
import re
import threading
from pathlib import Path

LOCK = threading.RLock()
DEFAULT_TERMS = {
    "flood risk": "洪涝风险", "urban resilience": "城市韧性",
    "spatial mismatch": "空间错配", "extreme rainfall": "极端降雨",
    "exposure": "暴露度", "vulnerability": "脆弱性",
    "hazard": "危险性", "resilience": "韧性",
    "LightGBM": "LightGBM", "SHAP": "SHAP",
}

def ready():
    from argostranslate import package
    return any(p.from_code == "en" and p.to_code == "zh" for p in package.get_installed_packages())

def install():
    with LOCK:
        from argostranslate import package, translate
        if not ready():
            package.update_package_index()
            candidate = next((p for p in package.get_available_packages()
                              if p.from_code == "en" and p.to_code == "zh"), None)
            if candidate is None:
                raise RuntimeError("官方索引中未找到英译中模型")
            package.install_from_path(candidate.download())
        if hasattr(translate.get_installed_languages, "cache_clear"):
            translate.get_installed_languages.cache_clear()
        # First call may download sentence splitting assets.
        result = translate.translate("This is a local translation test.", "en", "zh")
        if not result.strip():
            raise RuntimeError("模型初始化未返回译文")

def infer(text):
    from argostranslate import translate
    with LOCK:
        if not ready():
            raise RuntimeError("请先安装并初始化英译中模型")
        return translate.translate(text, "en", "zh")

def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text.replace("\r\n","\n")) if p.strip()]

def chunks(text, limit=600):
    # Prefer sentence and word boundaries over slicing words in half.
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
        if pending and len(pending)+len(sentence)+1 > limit:
            yield pending
            pending = ""
        pending = (pending+" "+sentence).strip()
    if pending:
        yield pending

def translate_paragraph(text, terms=None, academic=True, fn=None):
    fn = fn or infer
    terms = terms or {}
    # Deliberately preserve exact source; protection is best-effort and verified.
    protected = []
    warnings = []
    alternatives = sorted((k for k in terms if k.strip()), key=len, reverse=True)
    patterns = [r"https?://[^\s]+", r"\b10\.\d{4,9}/[^\s]+",
                r"\[\d+(?:\s*[,–-]\s*\d+)*\]",
                r"(?<!\w)[+-]?\d+(?:[.,]\d+)*(?:\s?%|\s?°[CF])?(?!\w)"]
    if alternatives:
        patterns.insert(0, r"(?<!\w)(?:"+"|".join(re.escape(t) for t in alternatives)+r")(?!\w)")
    terms_lower = {k.casefold():v for k,v in terms.items()}
    def replace(m):
        key = f"ZXQ{len(protected):04d}QXZ"
        protected.append((key, terms_lower.get(m.group().casefold(), m.group())))
        return key
    result = []
    for part in chunks(text):
        protected.clear()
        masked = re.sub("|".join(patterns), replace, part, flags=re.I) if academic else part
        translated = fn(masked)
        if academic and protected:
            # Do not silently drop the numbers/terms if the model changes markers.
            for key, value in protected:
                if translated.count(key) != 1:
                    warnings.append("部分术语、数字或引文标记未能自动保留，请核对")
                    break
            else:
                for key, value in protected:
                    translated = translated.replace(key, value)
                result.append(translated)
                continue
            translated = fn(part)
        result.append(translated)
    return " ".join(result), sorted(set(warnings))
