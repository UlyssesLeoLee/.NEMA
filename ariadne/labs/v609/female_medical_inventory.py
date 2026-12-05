"""V609: female medical FE reference ingestion. Independent source, not a new Ariadne sculpture."""
import collections, hashlib, json, pathlib, re, sys, zipfile
p=pathlib.Path(sys.argv[1]); out=pathlib.Path("evidence");out.mkdir(exist_ok=True)
raw=p.read_bytes();assert hashlib.md5(raw).hexdigest()=="6aac5fe98d5ef577b404c9b888add451"
with zipfile.ZipFile(p) as z:
    names=z.namelist()
    mains=[n for n in names if re.search(r'/50F-standing/[^/]+\.key$',n,re.I)]
    mains=[n for n in mains if 'vivaplus' in pathlib.PurePosixPath(n).name.lower()]
    assert len(mains)==1, mains
    main=mains[0]; base=pathlib.PurePosixPath(main).parent
    # Inspect all relevant standing female and common files, without applying include transforms.
    modelroot=str(base.parent)+"/"
    selected=[n for n in names if n.startswith(modelroot) and re.search(r'\.(key|k|dyn|inc)$',n,re.I) and ("/50F-standing/" in n or "/common/" in n)]
    nodes={}; conflicts=0; counts=collections.Counter(); parts=collections.Counter(); jointcards=[]; sample=[]; fileinfo=[]
    for fn in selected:
        lines=z.read(fn).decode("latin1").splitlines(); card=""; data=[]
        def finish():
            if card.startswith("*CONSTRAINED_JOINT"):
                jointcards.append({"file":fn,"card":card,"rows":data[:8]})
        local=collections.Counter()
        for line in lines:
            s=line.strip()
            if not s or s.startswith("$"):continue
            if s.startswith("*"):
                finish();card=s.upper().split()[0];counts[card]+=1;local[card]+=1;data=[];continue
            if card.startswith("*CONSTRAINED_JOINT"):
                if len(data)<8:data.append(s)
            elif card=="*NODE":
                try:
                    t=s.replace(","," ").split()
                    if len(t)<4:t=[line[:8],line[8:24],line[24:40],line[40:56]]
                    i=int(t[0]);xyz=tuple(float(x.replace("D","E")) for x in t[1:4])
                    if i in nodes and nodes[i]!=xyz:conflicts+=1
                    else:nodes[i]=xyz
                except (ValueError,IndexError):pass
            elif card in ("*ELEMENT_SOLID","*ELEMENT_SHELL"):
                try:
                    t=s.replace(","," ").split()
                    if len(t)<2:t=[line[:8],line[8:16]]
                    parts[int(t[1])]+=1
                except (ValueError,IndexError):pass
        finish()
        if local:fileinfo.append({"file":fn,"cards":dict(local)})
    report={"status":"SOURCE_INVENTORY_ONLY_NOT_REGISTERED","archive_sha256":hashlib.sha256(raw).hexdigest(),"archive_md5":hashlib.md5(raw).hexdigest(),"source":"VIVA+ v2.0.2 standing 50F, DOI 10.5281/zenodo.18338876, LGPL-3.0-or-later","main":main,"scanned_files":len(selected),"raw_unique_node_ids":len(nodes),"conflicting_duplicate_node_ids":conflicts,"keyword_counts":dict(counts),"raw_part_element_counts":dict(parts),"joint_card_count":len(jointcards),"limitations":["Inventory of standing and common files, not a flattened LS-DYNA include graph. No transformations applied.","No segmentation, FEM solution, new weights, or art acceptance. Do not treat injury model soft tissue as individual muscle fascicles.","No medical asset merged with Ariadne."],"formal_react_credit":0,"release_allowed":False}
    (out/"V609_Source_Inventory.json").write_text(json.dumps(report,indent=2))
    (out/"V609_Joint_Cards.json").write_text(json.dumps(jointcards,indent=2))
    (out/"V609_File_Index.json").write_text(json.dumps(fileinfo,indent=2))
    (out/"V609_Main_Include.key.txt").write_bytes(z.read(main))
    print("V609_INVENTORY",json.dumps({k:v for k,v in report.items() if k not in ("raw_part_element_counts","keyword_counts")}),flush=True)
    assert len(nodes)>10000 and len(jointcards)>0, "insufficient source parse"
