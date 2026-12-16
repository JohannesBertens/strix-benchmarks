#!/usr/bin/env bash
# The official gfx1151 build targets ROCm 7.2.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p .cache/superroc-0.26.0
cd .cache/superroc-0.26.0
name=superroc-0.26.0-linux-x86_64-rocm7.2-gfx1151.tar.gz
if [[ ! -f $name ]];then
 curl -fLSs --retry 3 "https://github.com/kingjones30/superroc/releases/download/v0.26.0/$name" -o "$name"
fi
echo "7d062bdf0aed138412f22fb5245a4fe49166965a10f10217f28df748a556ac35  $name" | sha256sum -c -
tar xzf "$name" --strip-components=1
# Supply the two Ubuntu ABIs absent on Fedora without installing system packages.
fetch_lib(){
 local file=${1##*/}
 curl -fLSs --retry 3 "https://archive.ubuntu.com/ubuntu/pool/main/$1" -o "$file"
 echo "$2  $file" | sha256sum -c -
 ar p "$file" data.tar.zst | tar --zstd -xf - ./usr/lib/x86_64-linux-gnu
}
fetch_lib i/icu/libicu74_74.2-1ubuntu3_amd64.deb d29c97a21a3e3254731cfac186e4d4e611e5e67d2c9a0430f6acfbd9acaefa2e
fetch_lib libj/libjpeg-turbo/libjpeg-turbo8_2.1.5-2ubuntu2_amd64.deb f68b5b23bc8a1688fb787d2aed7e2cdf895a73022f6a5025e183162dac4500b2
