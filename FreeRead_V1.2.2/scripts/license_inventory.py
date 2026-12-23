"""Keep upstream attribution and pip license metadata with distributable."""
from importlib.metadata import distributions
from pathlib import Path
import json, shutil
root=Path(__file__).resolve().parents[1]/"dist"/"FreeRead"/"third_party"
root.mkdir(parents=True,exist_ok=True)
inventory=[]
for d in sorted(distributions(), key=lambda x:x.metadata["Name"].lower()):
    name=d.metadata["Name"]
    entry={"name":name,"version":d.version,"license":d.metadata.get("License-Expression") or d.metadata.get("License") or "See upstream"}
    inventory.append(entry)
    folder=root/name
    files=[f for f in (d.files or []) if any(x in f.name.lower() for x in ("license","licence","copying","notice","authors")) and ".dist-info" in str(f)]
    for i,f in enumerate(files):
        src=Path(d.locate_file(f))
        if src.is_file():
            folder.mkdir(exist_ok=True)
            shutil.copy2(src,folder/f"{i}-{src.name}")
(root/"dependencies.json").write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding="utf-8")
