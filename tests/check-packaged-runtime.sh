#!/bin/bash
# Run inside the build VM, never against the host Python installation.
set -euo pipefail
cd /opt/app
package=$(realpath "${1:?Usage: bash tests/check-packaged-runtime.sh /opt/app/package.spk}")
work=$(mktemp -d /tmp/pocket-runtime.XXXXXX)
trap 'sudo rm -rf -- "$work"' EXIT
spk unpack "$package" "$work/root"
cp tests/packaged_runtime_smoke.py "$work/root/opt/app/runtime-smoke.py"
sudo mkdir -p "$work/root/var"
sudo chroot "$work/root" /usr/bin/python3 -B /opt/app/runtime-smoke.py
