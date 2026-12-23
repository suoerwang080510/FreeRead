"""Collect installed distribution metadata and license files for manual review."""
from importlib import metadata
from pathlib import Path
import shutil, sys
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
lines=[]
for d in sorted(metadata.distributions(),key=lambda x:(x.metadata.get("Name") or "").lower()):
    name=d.metadata.get("Name","unknown")
    dest=out/name;dest.mkdir(exist_ok=True)
    lines.append(f"{name}=={d.version}\t{d.metadata.get('License-Expression') or d.metadata.get('License') or 'REVIEW REQUIRED'}")
    for i,f in enumerate(d.files or []):
        if any(x in f.name.upper() for x in ("LICENSE","COPYING","NOTICE")):
            src=Path(d.locate_file(f))
            if src.is_file():
                shutil.copyfile(src,dest/(str(i)+"_"+src.name))
(out/"inventory.txt").write_text("\n".join(lines),encoding="utf8")
