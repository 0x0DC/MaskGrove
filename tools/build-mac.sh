#!/bin/bash
# Local Apple Silicon development build. Neither uploads nor notarizes.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -sm) != 'Darwin arm64' ]]; then
    echo "Use a native Apple Silicon Mac." >&2
    exit 1
fi
export MG_QA=0 MG_CHROME=0
out=dist
case "${1:-}" in
    --qa) export MG_QA=1 ;;
    --chrome) export MG_CHROME=1; out=dist/Prototipo-Chrome ;;
    '') ;;
    *) echo "Usage: tools/build-mac.sh [--qa|--chrome]" >&2; exit 2 ;;
esac
mkdir -p build
xcrun swiftc -target arm64-apple-macos15.0 -O tools/vision.swift -o build/maskgrove-vision
if [[ $MG_CHROME == 1 ]]; then
    xcrun swiftc -target arm64-apple-macos15.0 -O tools/chrome_host.swift -o build/maskgrove-chrome
fi
QT_QPA_PLATFORM=offscreen python -m tools.icon
iconutil -c icns build/MaskGrove.iconset -o build/MaskGrove.icns
python -m PyInstaller --noconfirm --workpath "build/pyinstaller-$MG_CHROME" --distpath "$out" tools/MaskGrove.spec
codesign --verify --deep --strict "$out/MaskGrove.app"
# Check the finished package independently of the app's sample list.
python - "$out" <<'PY'
import sys
from pathlib import Path

contents = Path(sys.argv[1]) / "MaskGrove.app/Contents"
if (contents / "Frameworks/maskgrove-chrome").is_file() != (sys.argv[1] != "dist"):
    raise SystemExit("Unexpected or missing Chrome helper")
samples = contents / "Resources/examples"
expected = {
    f"{ticket}{suffix}.png"
    for ticket in ("ticket-light", "ticket-dark", "build-vs-ip")
    for suffix in ("", "-en")
}
if samples.is_symlink() or {p.name for p in samples.iterdir()} != expected:
    raise SystemExit("Unexpected or missing files in bundled examples")
if not (contents / "Frameworks/examples").samefile(samples):
    raise SystemExit("The runtime cannot access the bundled examples")
for name in sorted(expected):
    bundled = samples / name
    if bundled.is_symlink() or bundled.read_bytes() != (Path("examples") / name).read_bytes():
        raise SystemExit(f"Bundled sample differs from its source: {name}")
PY
if [[ $MG_CHROME == 1 ]]; then
    mkdir -p "$out/Chrome"
    rsync -a --delete --exclude=.DS_Store --exclude=_metadata browser/chrome/ "$out/Chrome/"
    cp -p browser/mac/*.command browser/mac/chrome-host.sh browser/README.md "$out/"
fi
du -sh "$out/MaskGrove.app"
