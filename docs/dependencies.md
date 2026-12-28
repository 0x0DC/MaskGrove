# Local dependency inventory

## macOS QA snapshot, 28 December 2026

This inventory describes one **QA** build of `dist/MaskGrove.app` on Apple
Silicon. The entry executable's SHA-256 was
`e19fa40c616612e8cb5ba7a68e827b2a4a6020fae7b5f077f702706caef101aa`.
Inspection used local files, Mach-O headers and load commands, Info.plist
files, PyInstaller archive tables, wheel metadata and installed license texts.
The app was not launched for this inventory. Repeat the inspection on the
exact candidate selected for distribution.

| Bundle contents | Regular files | Bytes |
| --- | ---: | ---: |
| PySide6 and shiboken6 bindings and support libraries | 9 | 25,109,808 |
| Qt frameworks, including their plists and signatures | 18 | 23,541,520 |
| CPython, 38 extension modules and base_library.zip | 40 | 18,373,365 |
| Qt translation catalogs | 99 | 7,021,506 |
| Qt plugins | 3 | 1,704,304 |
| Entry executable including the Python archive | 1 | 1,537,552 |
| Icon, synthetic ticket, app plist and signature resources | 4 | 488,214 |
| Packaged Vision helper | 1 | 100,048 |
| **Total** | **175** | **77,876,317** |

The logical total is 74.27 MiB. It sums regular file sizes once per path
without following the 51 symbolic links, all of which resolved. The separate
PyInstaller staging directory is excluded. Disk allocation from `du -sk`
was 76,464 KiB. Re-signing changes sizes and hashes. The packaged helper targets
macOS 15.0. The earlier [OCR trial](ocr.md) used a macOS 13.0 target.

All 59 Mach-O files were arm64. Their recorded minimum macOS versions were
11.0 for 40 binaries, 13.0 for nine and 15.0 for the Vision helper and the
nine PySide6 and shiboken6 binaries. The app plist sets a minimum of macOS
15.0. Successful execution on macOS 15 has not been established by inspecting
files. The app identifier was `io.github.0x0dc.maskgrove`. The QA signature
was ad hoc with no team identifier. The inspected plist had a short version
of `0.1.0`, build number `1` and Italian and English localizations.
Project metadata was `0.1.0.dev1`.

## Runtime components and evidence

| Component | Evidence in the build or installed environment | Remaining review |
| --- | --- | --- |
| MaskGrove | [LICENSE](../LICENSE) contains Apache-2.0. The entry archive contains the application modules. | Keep name and logo terms separate from the source license. |
| CPython 3.12.16 | Version string in libpython matches the build interpreter. Its `lib/python3.12/LICENSE.txt` includes the PSF License Version 2 and earlier notices. | Collect the complete text and trace linked and embedded libraries in the specific interpreter and extension build. |
| PySide6 Essentials and shiboken6 6.11.3 | Both installed wheel METADATA files declare `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. Their native bindings are separate dynamic files. | Neither wheel supplied a complete Qt component attribution inventory in the inspected installation. Check license texts, selected terms, corresponding sources and library replacement on the final signed build. |
| Qt 6.11.3 | All six framework plists report this build version. Frameworks and matching Python extensions cover Core, DBus, Gui, Network, Svg and Widgets. | Review each library, plugin, translation catalog and embedded third-party component individually. Wheel metadata alone cannot identify every term. |
| PyInstaller 6.22.3 | Installed `licenses/COPYING.txt` describes GPL-2.0-or-later with a bootloader exception. The two embedded runtime hooks, `pyi_rth_inspect` and `pyi_rth_pyside6`, have Apache-2.0 source headers. | Preserve the relevant notices and identify any changes to the bootloader, runtime hooks or loader. |
| Apple Vision | `maskgrove-vision` links to the system Vision, CoreGraphics and Foundation frameworks and Swift runtime. No additional language models were found in the app. | Verify English and Italian are available offline on each supported system. |

### Plugins and bundled code

The three plugins are Cocoa (`libqcocoa`), macOS style (`libqmacstyle`)
and JPEG (`libqjpeg`). Local binary strings identify libpng 1.6.59 in
QtGui and libjpeg-turbo 3.2.0 in the JPEG plugin. Strings are clues for
source matching. They cannot establish the complete list of compiled-in
components or their licensing.

The translation files comprise 37 qt, 29 qt_help and 33 qtbase catalogs.
QtGui links directly to QtDBus. The bundle retains QtNetwork and QtSvg
even after removing network, TLS and SVG plugins. The presence of a
network library does not demonstrate that a connection occurred.

The entry's archive table identifies `local_app` as the QA launcher. Its
embedded Python archive has 124 entries including `tools.acceptance` and
`tools.benchmark`. No PIL, pytest, tesserocr or Tesseract binaries or trained
models were found in the package or Python module tables.

### Development environment

[requirements-dev.txt](../requirements-dev.txt) pins the development wheels.
The local metadata lists Pillow 13.0.0 as MIT-CMU, pytest 9.2.0 and ruff
0.17.8 as MIT, and packaging 26.4 as Apache-2.0 OR BSD-2-Clause.
The installed pyinstaller-hooks-contrib 2026.11 license separates standard
hooks (GPL-2.0-or-later) and runtime hooks (Apache-2.0). The separate OCR
comparison installed tesserocr 2.13.0 (MIT) with Tesseract 5.5.4 and
Leptonica 1.87.0. The comparison models and local tooling are outside the
Mac runtime inventory. Reassess the native libraries and models if another
platform ships that engine.

## Before external distribution

1. Build the ordinary application entry point. Check the version, build
   number, minimum system version and identifier in its plist. Check the
   archive again for QA entry points and test modules.
2. Review unused plugins and translations in the build recipe. Validate
   dynamic dependencies and rerun opening, image decoding, localization,
   offline and package tests after any removal.
3. Collect the matching component sources, build information, license texts
   and notices. No standalone LICENSE, COPYING or NOTICE files were found
   inside this QA bundle. Document how to replace the relevant libraries and
   test the procedure on a separate copy of the signed candidate.
4. Record the final hashes and repeat the inventory, signature, privacy and
   acceptance checks on the actual distribution artifact. This snapshot
   leaves the release license review and distribution approval open.

## Local application check after the QA snapshot

The ordinary Apple Silicon build at `69e65b5` occupies 77,872,557 logical bytes.
Its entry executable SHA-256 is
`0a6f0c95c52295a9329f3075a32e8ab9f421fa3450ddb5db7fb733fc951d5360`.
Its 121-entry Python archive excludes the QA launcher, acceptance and benchmark
modules, Pillow, Tesseract, the experiments and pytest. The local bundle passed
deep, strict signature verification. The ordinary and confirmation bundles used
the same packaged Vision binary with SHA-256
`15e4793136df242c78b1e53480992ce7a6bf795a4f0067081cd262d9dce176ea`.
This check does not close the distribution review.
