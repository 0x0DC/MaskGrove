#!/bin/bash
# Check the local checkout with the native worker and synthetic fixtures.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -sm) != 'Darwin arm64' ]]; then
    echo "Use a native Apple Silicon Mac." >&2
    exit 1
fi
export PATH="$PWD/.venv/bin:$PATH"
mkdir -p build
xcrun swiftc -target arm64-apple-macos15.0 -O tools/vision.swift -o build/maskgrove-vision
xcrun swiftc -target arm64-apple-macos15.0 -O tools/chrome_host.swift -o build/maskgrove-chrome
node --test browser/tests/*.mjs
ruff check maskgrove tools tests experiments
ruff format --check maskgrove tools tests experiments
QT_QPA_PLATFORM=offscreen python -m pytest -q
