"""Restore private Drive split GLB using a read-only OAuth access token.
Never print token, never make files public, verify every part and the assembled SHA.
"""
import argparse,hashlib,json,os,re,urllib.request,urllib.parse
from pathlib import Path

def request(path,query=None):
    token=os.environ.get('ARIADNE_DRIVE_ACCESS_TOKEN','')
    if not token:raise SystemExit('Missing repository secret ARIADNE_DRIVE_ACCESS_TOKEN (read-only token with folder access)')
    url='https://www.googleapis.com/drive/v3/'+path
    if query:url+='?'+urllib.parse.urlencode(query)
    return urllib.request.urlopen(urllib.request.Request(url,headers={'Authorization':'Bearer '+token}),timeout=180)

def get_json(path,query=None):
    with request(path,query) as f:return json.load(f)

def main():
    p=argparse.ArgumentParser();p.add_argument('--folder',required=True);p.add_argument('--sha256',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',a.folder) or not re.fullmatch(r'[a-fA-F0-9]{64}',a.sha256):raise SystemExit('Invalid folder ID or expected SHA')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    files={};page=None
    while True:
        query={'q':"'"+a.folder+"' in parents and trashed = false",'fields':'nextPageToken,files(id,name,size,mimeType)','pageSize':100,'supportsAllDrives':'true','includeItemsFromAllDrives':'true'}
        if page:query['pageToken']=page
        r=get_json('files',query)
        for f in r['files']:
            if f['name'] in files:raise SystemExit('Duplicate Drive filename: '+f['name'])
            files[f['name']]=f
        page=r.get('nextPageToken')
        if not page:break
    def remote(name):
        return request('files/'+urllib.parse.quote(files[name]['id'],safe=''),{'alt':'media','supportsAllDrives':'true'})
    with remote('manifest.json') as f:m=json.load(f)
    if m['sha256'].lower()!=a.sha256.lower():raise SystemExit('Manifest SHA does not match operator-pinned SHA')
    name=m['file'];parts=m['parts']
    if Path(name).name!=name or not name.endswith('.glb') or not parts:raise SystemExit('Invalid model manifest')
    if len({x['name'] for x in parts})!=len(parts):raise SystemExit('Duplicate manifest part')
    dst=out/name;tmp=out/(name+'.incomplete')
    if dst.exists() or tmp.exists():raise SystemExit('Destination already exists')
    whole=hashlib.sha256();total=0
    try:
        with tmp.open('xb') as w:
            for part in parts:
                fn=part['name'];expected=int(part['bytes']);h=hashlib.sha256();count=0
                if int(files[fn]['size'])!=expected:raise ValueError('Drive size mismatch: '+fn)
                with remote(fn) as f:
                    while b:=f.read(1024*1024):
                        count+=len(b)
                        if count>expected:raise ValueError('Oversized part: '+fn)
                        w.write(b);h.update(b);whole.update(b)
                if count!=expected or h.hexdigest()!=part['sha256'].lower():raise ValueError('Part integrity: '+fn)
                total+=count;print('Verified',fn,count)
        if total!=int(m['bytes']) or whole.hexdigest()!=a.sha256.lower():raise ValueError('Assembled GLB integrity')
        tmp.rename(dst)
    except BaseException:
        tmp.unlink(missing_ok=True);raise
    print('Verified complete private source:',dst.name,total)
if __name__=='__main__':main()
