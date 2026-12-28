# Initial component inventory

MaskGrove's own code is licensed under Apache-2.0. The product name and logo are separate from that grant. This inventory is for local development. Before sharing a binary, audit the actual bundle, its codecs, plugins, component notices, corresponding sources and replacement procedure on the signed build.

| Component | Scope | Terms to review |
|---|---|---|
| CPython 3.12 | Application | PSF and bundled component notices |
| PySide6 Essentials, shiboken6, Qt Core/Gui/Widgets | Application | LGPL-3.0 where available, dynamically loaded. Review the license of every plugin shipped. |
| Apple Vision | macOS OCR candidate | System framework under Apple SDK terms |
| Tesseract and tessdata | OCR comparison | Apache-2.0. Review native libraries separately if included. |
| Pillow | Test oracle and synthetic data | MIT-CMU, codec notices |
| PyInstaller | macOS build | GPL with PyInstaller bootloader exception. Review included bootloader and dependencies. |
| pytest, ruff | Local tests and formatting | MIT |
| setuptools, pip and uv | Local tooling | MIT, MIT, MIT or Apache-2.0 respectively |

Exact Python packages for the development environment are pinned in requirements-dev.txt. The source checkout must contain no end-user images. Only synthetic examples belong in examples/.
