#!/bin/bash
# Local Apple Silicon development build. Neither uploads nor notarizes.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -sm) != 'Darwin arm64' ]]; then
    echo "Use a native Apple Silicon Mac." >&2
    exit 1
fi
case "${1:-}" in
    --qa) export MG_QA=1 ;;
    '') export MG_QA=0 ;;
    *) echo "Usage: tools/build-mac.sh [--qa]" >&2; exit 2 ;;
esac
mkdir -p build
xcrun swiftc -target arm64-apple-macos15.0 -O tools/vision.swift -o build/maskgrove-vision
QT_QPA_PLATFORM=offscreen python -m tools.icon
iconutil -c icns build/MaskGrove.iconset -o build/MaskGrove.icns
python -m PyInstaller --noconfirm --workpath build/pyinstaller --distpath dist tools/MaskGrove.spec
codesign --verify --deep --strict dist/MaskGrove.app
# Check the finished package independently of the app's sample list.
python - <<'PY'
from pathlib import Path

contents = Path("dist/MaskGrove.app/Contents")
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
du -sh dist/MaskGrove.app
