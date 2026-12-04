"""Strict single-image admission. Production is fail-closed until real providers exist."""
import argparse, hashlib, json, os, shutil
from pathlib import Path
from PIL import Image
import yaml

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def admit(root, policy, request, source_override=None):
    root=Path(root).resolve()
    require(isinstance(request,dict),"request must be a mapping")
    mode=request.get("mode")
    require(mode in ("smoke","seed","production"),"explicit mode required")
    require(sum(policy["production"]["formal_react"][k] for k in ("global_spherical","global_representative","face","lips","clothed_bust","left_shoulder"))==11880,"formal quota mismatch")
    require(policy["production"]["release_allowed"] is False,"unverified release")
    if mode=="production":
        raise ValueError("PRODUCTION_BLOCKED: " + ", ".join(policy["production"]["required_unimplemented"]))
    if mode=="smoke":
        require(not request.get("image_path") and not source_override,"smoke cannot consume user art")
        source=root/"provider"/policy["input"]["public_smoke_example"]
    else:
        require(request.get("public_input_authorized") is True,"public input requires explicit authorization")
        chosen=source_override or request.get("image_path")
        require(isinstance(chosen,str) and bool(chosen),"missing source; no sample fallback")
        source=(root/chosen).resolve()
    source=source.resolve()
    require(source.is_relative_to(root) and source.is_file(),"source outside repository or missing")
    require(source.suffix.lower().lstrip(".") in policy["input"]["accepted_formats"],"unsupported image format")
    require(0<source.stat().st_size<=policy["input"]["max_bytes"],"invalid file size")
    sha=digest(source)
    if mode=="seed":
        require(request.get("source_sha256")==sha,"source hash mismatch")
        require(request.get("layout") in ("single_subject","reference_sheet"),"layout must be explicit")
    with Image.open(source) as im:
        im.verify()
    with Image.open(source) as im:
        w,h=im.size
        require(32<=min(w,h) and max(w,h)<=8192,"invalid image dimensions")
        require(getattr(im,"n_frames",1)==1,"animated input forbidden")
        im=im.convert("RGBA")
        crop=request.get("subject_crop_xyxy")
        mask_sha=None
        if mode=="seed" and request["layout"]=="reference_sheet":
            mask_name=request.get("subject_mask_path")
            require(isinstance(mask_name,str) and bool(mask_name),"reference sheet requires verified subject mask, not just rectangle")
            mask_path=(root/mask_name).resolve()
            require(mask_path.is_relative_to(root) and mask_path.is_file(),"mask path invalid")
            require(mask_path.suffix.lower()==".png" and 0<mask_path.stat().st_size<=policy["input"]["max_bytes"],"mask format or size invalid")
            mask_sha=digest(mask_path)
            require(mask_sha==request.get("subject_mask_sha256"),"mask hash mismatch")
            with Image.open(mask_path) as m:
                require(m.size==(w,h) and m.mode=="L" and getattr(m,"n_frames",1)==1,"mask must be matching single-channel PNG")
                require(m.getextrema()==(0,255) and m.getbbox() is not None,"empty or opaque mask")
                mask_bbox=m.getbbox()
                im.putalpha(m.copy())
        if mode=="seed" and request["layout"]=="reference_sheet":
            require(isinstance(crop,list) and len(crop)==4 and all(type(v) is int for v in crop),"reference sheet requires crop")
        if crop is not None:
            require(isinstance(crop,list) and len(crop)==4 and all(type(v) is int for v in crop),"invalid crop")
            x0,y0,x1,y1=crop
            require(0<=x0<x1<=w and 0<=y0<y1<=h and min(x1-x0,y1-y0)>=32,"crop out of bounds")
            if mask_sha is not None:
                require(x0<=mask_bbox[0] and y0<=mask_bbox[1] and x1>=mask_bbox[2] and y1>=mask_bbox[3],"crop truncates foreground mask")
            im=im.crop(crop)
        im.convert("RGBA").save(root/"input.png")
    return {"mode":mode,"source":str(source.relative_to(root)),"source_sha256":sha,"prepared_sha256":digest(root/"input.png"),"subject_crop_xyxy":crop,"subject_mask_sha256":mask_sha,"original_size":[w,h],"formal_react_credit":0,"release_allowed":False,"model_scope":"seed_only"}

if __name__=="__main__":
    root=Path.cwd()
    policy=yaml.safe_load((root/"ariadne/one-shot/production.yml").read_text())
    request=yaml.safe_load((root/"ariadne/one-shot/request.yml").read_text())
    evidence=root/"evidence"; evidence.mkdir(exist_ok=True)
    try:
        result=admit(root,policy,request,os.environ.get("REQUESTED_IMAGE") or None)
    except Exception as exc:
        (evidence/"blocked.json").write_text(json.dumps({"status":"BLOCKED","reason":str(exc),"formal_react_credit":0,"release_allowed":False},indent=2))
        raise
    shutil.copyfile(root/"ariadne/one-shot/production.yml",evidence/"production.yml")
    (evidence/"input.json").write_text(json.dumps(result,indent=2))
    with open(os.environ["GITHUB_ENV"],"a") as f:
        f.write("MC_RESOLUTION="+str(policy["provider"]["smoke_resolution" if result["mode"]=="smoke" else "seed_resolution"])+"\n")
    print(json.dumps(result))
