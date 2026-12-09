import os,sys,hashlib,zipfile,shutil
from pathlib import Path
src=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
expected={"source.glb":"6b0cc3ed76f96f2104233ede6bd08a15b265b1ee56bae8b7e7414fe503aac090","reference.png":"315fd3333339d620fa9a6946bfcef1747ee79747424adab7bb5b674ff5eeb26f"}
with zipfile.ZipFile(src) as z:
    for name,digest in expected.items():
        info=z.getinfo(name);assert info.file_size<1_200_000_000
        p=out/name
        with z.open(info) as r,p.open("wb") as w:shutil.copyfileobj(r,w,8*1024*1024)
        with p.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==digest,name
print("Exact source/reference validated. No source substitution.")
