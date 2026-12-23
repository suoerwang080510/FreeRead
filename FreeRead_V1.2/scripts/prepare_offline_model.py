"""Build-time only. Pin the official archive; never extract legacy Stanza/pickle."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, time, zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
URL = "https://argos-net.com/v1/translate-en_zh-1_9.argosmodel"
# SHA256 calculated from the official URL archive inspected on 2026-12-23;
# not an upstream signed checksum. Reject any future replacement.
SHA256 = "433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab"
PREFIX = "translate-en_zh-1_9/"
FILES = ("metadata.json", "README.md", "sentencepiece.model", "model/model.bin",
         "model/config.json", "model/shared_vocabulary.json")
OUT = ROOT / "assets" / "models"

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def download(path):
    for attempt in range(3):
        try:
            curl = shutil.which("curl.exe" if os.name == "nt" else "curl")
            if not curl:
                raise RuntimeError("curl is required on the build machine")
            subprocess.run([curl, "--fail", "--location", "--silent", "--show-error",
                            "--proto", "=https", "--proto-redir", "=https",
                            "--connect-timeout", "20", "--max-time", "180",
                            "--max-filesize", "80000000", "--output", str(path), URL],
                           check=True, timeout=195)
            if path.stat().st_size > 80_000_000:
                raise RuntimeError("Archive exceeds expected size")
            if digest(path) != SHA256:
                raise RuntimeError("Model SHA-256 mismatch")
            return
        except Exception as exc:
            print(f"Download attempt {attempt+1}: {exc}", flush=True)
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))

def prepare(archive):
    if digest(archive) != SHA256:
        raise RuntimeError("Model SHA-256 mismatch; refusing to load")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT.parent) as temp:
        dest = Path(temp) / "verified"
        dest.mkdir()
        with zipfile.ZipFile(archive) as z:
            for name in FILES:
                item = z.getinfo(PREFIX + name)
                if item.file_size > 100_000_000 or item.is_dir():
                    raise RuntimeError(f"Invalid archive member: {name}")
                target = dest / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
        metadata = json.loads((dest/"metadata.json").read_text(encoding="utf-8"))
        if (metadata.get("from_code"), metadata.get("to_code"), metadata.get("package_version")) != ("en", "zh", "1.9"):
            raise RuntimeError("Wrong model identity")
        notice = (dest/"README.md").read_text(encoding="utf-8")
        if "CC-BY 4.0" not in notice:
            raise RuntimeError("Missing expected upstream attribution")
        (dest/"model-manifest.json").write_text(json.dumps({
            "source": URL, "archive_sha256": SHA256, "version": "1.9",
            "files": {name: digest(dest/name) for name in FILES}
        }, indent=2), encoding="utf-8")
        if OUT.exists():
            shutil.rmtree(OUT)
        shutil.move(str(dest), OUT)
    print("Verified and staged CTranslate2 model; legacy .pt files excluded.", flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, help="Use existing exact archive for repeatable developer tests")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = args.archive or Path(tmp)/"model.argosmodel"
        if not args.archive:
            download(path)
        prepare(path)
    import engine
    print(json.dumps(engine.self_test(), ensure_ascii=True, indent=2))

if __name__ == "__main__":
    main()
