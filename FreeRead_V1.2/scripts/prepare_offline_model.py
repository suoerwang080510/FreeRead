"""Build-time only: download official Argos en->zh model archive and verify it."""
import hashlib, json, shutil
from pathlib import Path
from argostranslate import package, translate

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"assets"/"models"
OUT.mkdir(parents=True,exist_ok=True)
print("Refreshing Argos package index on build runner...")
package.update_package_index()
items=[p for p in package.get_available_packages() if p.from_code=="en" and p.to_code=="zh"]
if not items: raise SystemExit("No official en->zh Argos package found")
def ver(p): return tuple(int(x) if x.isdigit() else 0 for x in p.package_version.split("."))
selected=sorted(items,key=ver,reverse=True)[0]
download=Path(selected.download())
if not download.is_file() or download.stat().st_size<10_000_000: raise SystemExit("Model download appears incomplete")
name=f"translate-en_zh-{selected.package_version}.argosmodel"
target=OUT/name
shutil.copy2(download,target)
sha=hashlib.sha256(target.read_bytes()).hexdigest()
package.install_from_path(str(target))
sample=translate.translate("This is a build-time model verification.", "en","zh")
if not sample.strip(): raise SystemExit("Model smoke test failed")
(OUT/"model-manifest.json").write_text(json.dumps({
 "engine":"Argos Translate","from":"en","to":"zh","version":selected.package_version,
 "archive":name,"sha256":sha,"build_test":"passed"
},ensure_ascii=False,indent=2),encoding="utf-8")
print("Prepared model:",target,"SHA256:",sha,"TEST:",sample)
