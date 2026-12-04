#!/usr/bin/env bash
set -euo pipefail
mkdir -p v470-output
git init mh
git -C mh remote add origin https://github.com/makehumancommunity/makehuman.git
git -C mh config core.sparseCheckout true
printf '/makehuman/data/hair/\n/makehuman/data/hairstyles/\n/makehuman/data/3dobjs/base.obj\n/LICENSE.ASSETS.md\n/LICENSE.md\n' > mh/.git/info/sparse-checkout
git -C mh fetch --depth 1 origin a8bc2d54ff0ac92e78ff71431b1023eda42bf482
git -C mh checkout --detach FETCH_HEAD
test "$(git -C mh rev-parse HEAD)" = a8bc2d54ff0ac92e78ff71431b1023eda42bf482
cp mh/LICENSE.ASSETS.md v470-output/hair-source-license.md
find mh/makehuman/data -type f | sort | tee v470-output/mh-asset-inventory.txt
find mh/makehuman/data -type f -exec sha256sum {} + > v470-output/mh-asset-sha256.txt

# Resolve official pack links dynamically; reject arbitrary third-party URLs.
python3 - <<'PY'
import urllib.request, urllib.parse, re, pathlib, html
from html.parser import HTMLParser
class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.links.extend(v for k,v in attrs if k=='href')
urls=[]
for host in ['static.makehumancommunity.org','download.makehumancommunity.org','www.makehumancommunity.org']:
    page='https://'+host+'/assets/assetpacks/makehuman_system_assets.html'
    try:
        p=Links(); p.feed(urllib.request.urlopen(page,timeout=30).read().decode())
        for link in p.links:
            u=urllib.parse.urljoin(page,link)
            if urllib.parse.urlparse(u).scheme=='https' and re.search(r'\.(zip|tar\.gz)(\?|$)',u,re.I): urls.append(u)
    except Exception as e: print('PACK_PAGE_ERROR',host,str(e))
pathlib.Path('v470-output/pack-links.txt').write_text('\n'.join(dict.fromkeys(urls)))
PY
mkdir -p recovered/hair
while IFS= read -r url || [ -n "$url" ]; do
  if curl --fail --location --retry 2 --max-time 300 "$url" -o /tmp/mh-system.zip && unzip -tq /tmp/mh-system.zip >/dev/null; then
    printf '%s\n' "$url" > v470-output/hair-pack-source.txt
    sha256sum /tmp/mh-system.zip > v470-output/hair-pack-sha256.txt
    python3 - <<'PY'
import zipfile, pathlib
with zipfile.ZipFile('/tmp/mh-system.zip') as z:
    for n in z.namelist():
        p=pathlib.PurePosixPath(n)
        if p.is_absolute() or '..' in p.parts: continue
        if any(x.lower() in ('long01','braid01') for x in p.parts) and not n.endswith('/'):
            z.extract(n,'recovered/hair')
PY
    break
  fi
done < v470-output/pack-links.txt
find recovered/hair -type f | sort | tee v470-output/hair-pack-inventory.txt
find recovered/hair -type f -exec sha256sum {} + > v470-output/hair-pack-files-sha256.txt
for name in long01 braid01; do
  if ! find recovered/hair -iname "$name.obj" | grep -q .; then
    echo "MISSING_GEOMETRY $name" | tee -a v470-output/hair-blockers.txt
  fi
done
