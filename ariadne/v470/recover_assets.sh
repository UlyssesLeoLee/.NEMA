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
