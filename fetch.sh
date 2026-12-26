#!/usr/bin/env bash
# Fetch only private runtime files. Keep Fedora's system packages unchanged.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cd "$stage"
dnf -q --repo=fedora download tesseract.x86_64 krename.x86_64
dnf -q --repo=fedora --repo=updates download deskflow.x86_64 libportal.x86_64
for rpm in *.rpm; do
    rpmkeys --checksig "$rpm"
    rpm2cpio "$rpm" | cpio -idu --quiet
done
curl -fLsS --retry 2 -o scrcpy.tar.gz https://github.com/Genymobile/scrcpy/releases/download/v5.2/scrcpy-linux-x86_64-v5.2.tar.gz
echo 'b5a13b73dd82d39dd2816b68e28c2f1ef8944d116b29b21b7f0ffd4cda174a9d  scrcpy.tar.gz' | sha256sum -c -
mkdir -p runtime/{bin,lib64,scrcpy}
tar xzf scrcpy.tar.gz --strip-components=1 -C runtime/scrcpy
cp -a usr/bin/{krename,tesseract,deskflow,deskflow-core} runtime/bin/
cp -a usr/lib64/libportal.so* runtime/lib64/
cp -a usr/share/licenses runtime/
runtime/bin/tesseract --version
runtime/bin/krename --version
LD_LIBRARY_PATH="$PWD/runtime/lib64" runtime/bin/deskflow-core --version
runtime/scrcpy/scrcpy --version
# scrcpy leaves adb running. Replace its file, since a running one cannot be overwritten.
cp -a --remove-destination runtime "$root/"
