"""Extract source-declared anatomical joint anchors from pinned standing female model. No retargeting or medical certification."""
import re, json, pathlib, hashlib, sys, zipfile, math, collections
p=pathlib.Path(sys.argv[1]);out=pathlib.Path("evidence");out.mkdir(exist_ok=True)
assert hashlib.sha256(p.read_bytes()).hexdigest()=="94b9415ffdc844c14e6ff79ca5a7a79810bc7f7e8632966dedf20f7faddcf7d1"
with zipfile.ZipFile(p) as z:
    root="vivaplus-v2.0.2/model/"
    main=z.read(root+"50F-standing/vivaplus-50F-standing.key").decode("latin1")
    nodefile=root+"50F-standing/vivaplus_50F-standing_nodes.k"
    nodes={};invalid=0
    card=""
    for l in z.read(nodefile).decode("latin1").splitlines():
        s=l.strip()
        if not s or s.startswith("$"):continue
        if s.startswith("*"):card=s.upper().split()[0];continue
        if card!="*NODE":continue
        try:
            t=s.replace(","," ").split()
            if len(t)<4:t=[l[:8],l[8:24],l[24:40],l[40:56]]
            n=int(t[0]);a=[float(x.replace("D","E")) for x in t[1:4]]
            assert len(a)==3 and all(math.isfinite(x) for x in a)
            if n in nodes:assert nodes[n]==a
            nodes[n]=a
        except (ValueError,IndexError):invalid+=1
    cards=[];kind="";lines=[]
    def emit():
        if kind not in ("*CONSTRAINED_JOINT_REVOLUTE_ID","*CONSTRAINED_JOINT_SPHERICAL_ID"):return
        if len(lines)<2:return
        # LS-DYNA ID/title row: fixed width 10 columns, fallback regex
        m=re.match(r"^\s*(\d+)\s*(.*)$",lines[0])
        if not m:return
        title=m.group(2).strip(); t=lines[1].split()
        need=4 if "REVOLUTE" in kind else 2
        try:ids=[int(x) for x in t[:need]]
        except ValueError:ids=[]
        if len(ids)!=need or not all(i in nodes for i in ids):
            try:ids=[int(lines[1][i*10:(i+1)*10]) for i in range(need)]
            except ValueError:pass
        points=[nodes.get(i) for i in ids]
        row={"source_id":int(m.group(1)),"title":title,"card":kind,"node_ids":ids,"node_points_mm":points,"all_nodes_resolved":len(ids)==need and all(x is not None for x in points)}
        # Record raw ordered points only. No assumed hinge-pair ordering or axis frame.
        if row["all_nodes_resolved"]:
            row["all_pair_distances_mm"]=[[math.dist(a,b) for b in points] for a in points]
        cards.append(row)
    for l in z.read(root+"common/vivaplus-joints.k").decode("latin1").splitlines():
        s=l.strip()
        if not s or s.startswith("$"):continue
        if s.startswith("*"):emit();kind=s.upper().split()[0];lines=[]
        else:lines.append(l)
    emit()
    parts=[]
    for name in z.namelist():
        if not name.startswith(root+"common/") or not re.search(r"vivaplus-(10|20|22|30|40|50|60|70)-",name):continue
        kind="";lines=[]
        def part():
            if kind not in ("*PART","*PART_CONTACT","*PART_AVERAGED") or len(lines)<2:return
            title=lines[0].strip()
            try:pid=int(lines[1][:10])
            except ValueError:
                try:pid=int(lines[1].split()[0])
                except (ValueError,IndexError):return
            parts.append({"file":name,"title":title,"part_id":pid,"keyword":kind})
        for l in z.read(name).decode("latin1").splitlines():
            s=l.strip()
            if not s or s.startswith("$"):continue
            if s.startswith("*"):part();kind=s.upper().split()[0];lines=[]
            else:lines.append(l)
        part()
    report={"status":"SOURCE_ANCHOR_EXTRACTION_NOT_REGISTERED","source_archive_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"nodefile":nodefile,"node_count":len(nodes),"unparsed_node_lines":invalid,"explicit_joint_cards":len(cards),"resolved_joint_cards":sum(c["all_nodes_resolved"] for c in cards),"part_title_records":len(parts),"distinct_part_ids":len({a["part_id"] for a in parts}),"selected_joint_titles":[c["title"] for c in cards if re.search("Humeroulnar|Radioulnar|Glenohumeral|Malleola|Tempero|Hip|Knee",c["title"],re.I)],"limitations":["Raw medical anchor positions in source millimeters; no anatomical coordinate registration or LS-DYNA solve.","Joint-card count does not equal all human anatomical joints; no muscle activation or skin weights.","Source-derived reference remains separate from CC0 production model; preserve LGPL source provenance."],"formal_react_credit":0,"release_allowed":False}
    (out/"V610_Female_Joint_Anchors.json").write_text(json.dumps(cards,indent=2))
    (out/"V610_Female_Part_Registry.json").write_text(json.dumps(parts,indent=2))
    (out/"V610_Female_Anchor_Audit.json").write_text(json.dumps(report,indent=2))
    print("V610_MEDICAL",json.dumps(report),flush=True)
    assert len(cards)>30 and report["resolved_joint_cards"]==len(cards) and len(parts)>300
