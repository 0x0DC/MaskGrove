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
du -sh dist/MaskGrove.app
