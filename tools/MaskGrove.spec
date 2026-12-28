# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path
from runpy import run_path

root = Path(SPECPATH).parent
sample_files = run_path(str(root / "maskgrove/samples.py"))["BUNDLED_FILES"]
entry = "tools/local_app.py" if os.environ.get("MG_QA") == "1" else "maskgrove/__main__.py"
chrome = os.environ.get("MG_CHROME") == "1"
binaries = [(str(root / "build/maskgrove-vision"), ".")]
if chrome:
    entry = "tools/chrome_app.py"
    binaries.append((str(root / "build/maskgrove-chrome"), "."))
icon = str(root / "build/MaskGrove.icns")
a = Analysis(
    [str(root / entry)],
    pathex=[str(root)],
    binaries=binaries,
    datas=[(str(root / "examples" / name), "examples") for name in sample_files],
    excludes=["PIL", "pytest", "tkinter", "tesserocr"],
)
# Keep only the Qt platform, Cocoa style and JPEG codec used by this editor.
plugins = (
    "/platforms/libqcocoa.dylib",
    "/styles/libqmacstyle.dylib",
    "/imageformats/libqjpeg.dylib",
)
a.binaries = [
    item for item in a.binaries if "/plugins/" not in item[0] or item[0].endswith(plugins)
]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MaskGrove",
    console=False,
    upx=False,
    target_arch="arm64",
    icon=icon,
    disable_windowed_traceback=True,
)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="MaskGrove")
app = BUNDLE(
    coll,
    name="MaskGrove.app",
    icon=icon,
    bundle_identifier="io.github.0x0dc.maskgrove" + (".chrome" if chrome else ""),
    version="0.1.0",
    info_plist={
        "CFBundleVersion": "4" if chrome else "3",
        "LSMinimumSystemVersion": "15.0",
        "CFBundleLocalizations": ["it", "en"],
        "NSQuitAlwaysKeepsWindows": False,
        "NSSupportsAutomaticTermination": False,
    },
)
