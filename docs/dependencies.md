# Local dependency inventory

## Build 3 · Ordinary Mac app · 28 December 2026

The [source revision](https://github.com/0x0DC/MaskGrove/commit/b425e5226b4a6aa7a13528175d9fcf0056ba4f3c)
corresponds to **MaskGrove 0.1.0, build 3** (`0.1.0.dev3`). This inventory
covers the ordinary local Apple Silicon app with identifier
`io.github.0x0dc.maskgrove`. Deep, strict signature verification passed.
The signature is ad hoc, without a team identifier. The executable's SHA-256 is
`d824b1f2a0e17be238243496504109195ad14a216a1633d57929733680692c88`.

**Distribution review remains open.** The app contains no standalone license
or attribution files. Match the embedded components to their sources and
prepare the notices before distributing a candidate. Repeat this inspection
on the exact signed artifact.

| Bundle contents | Regular files | Bytes |
| --- | ---: | ---: |
| PySide6 and shiboken6 bindings and support libraries | 9 | 25,109,808 |
| Qt frameworks, including their plists and signatures | 18 | 23,541,520 |
| CPython, 38 extension modules and base_library.zip | 40 | 18,373,365 |
| Qt translation catalogs | 99 | 7,021,506 |
| Qt plugins | 3 | 1,704,304 |
| Entry executable including the Python archive | 1 | 1,533,872 |
| Icon, six synthetic tickets, app plist and signature resources | 9 | 752,602 |
| Apple Vision helper | 1 | 103,904 |
| **Total** | **180** | **78,140,881** |

The logical total is 74.52 MiB. All 51 symbolic links resolved inside
`Contents` and are excluded from the byte count. The six [sample PNGs](../examples)
match the source files byte for byte. The app declares Italian and English
localizations. Qt supplies 37 `qt`, 29 `qt_help` and 33 `qtbase` translation
catalogs. All 99 match files from the installed PySide6 Essentials wheel.

### Native libraries and archive

- The 59 Mach-O binaries are thin arm64 files. Their deployment targets are
  macOS 11.0 for 40 binaries, 13.0 for nine and 15.0 for ten. The app declares
  macOS 15.0 as its minimum. Testing on macOS 15 remains open.
- The 288 dynamic library load commands include 43 references resolved
  inside the bundle using the loader's run paths and 245 references to
  macOS system paths. This count includes weak loads and repeated references
  across binaries. It excludes library identifiers. Static inspection cannot
  establish which libraries load during a particular session.
- QtCore, QtDBus, QtGui, QtNetwork, QtSvg and QtWidgets report **6.11.3**.
  The three plugins are Cocoa, macOS style and JPEG. QtGui links to QtDBus.
  See [privacy checks](privacy-check.md) for runtime network observations.
- The local Vision helper links to system frameworks including Vision,
  CoreGraphics and Foundation. Its SHA-256 is
  `15e4793136df242c78b1e53480992ce7a6bf795a4f0067081cd262d9dce176ea`.
- The PyInstaller archive starts the ordinary `__main__` script after the
  bootstrap and the `pyi_rth_inspect` and `pyi_rth_pyside6` hooks. The PYZ
  table contains 122 entries. The separate `base_library.zip` contains 155.
  The file and archive names showed no QA launcher, acceptance tools,
  experiments, pytest, Pillow, Tesseract or trained model files.

### Matching components to the build environment

For each packaged Mach-O, the SHA-256 of the arm64 `__TEXT,__text`
instruction section matched its counterpart in the local build environment.
This comparison covers the following 59 files. It leaves signatures, load
paths, data sections and Python archives outside the comparison.

| Reference | Matching instruction sections |
| --- | ---: |
| CPython 3.12.16 and extension modules | 39 |
| PySide6 Essentials 6.11.3, including Qt and the plugins | 16 |
| shiboken6 6.11.3 | 2 |
| PyInstaller 6.22.3 windowed bootloader | 1 |
| Locally compiled Vision helper | 1 |

The installed versions match [the development pins](../requirements-dev.txt).
The bindings still declare `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`
in their wheel metadata. The project's [Apache-2.0 license](../LICENSE)
and [branding terms](../BRANDING.md) are separate from the third-party
review.

### Source and notice follow-up

The 56,135-byte Public Suffix List array in the Qt 6.11.3 source file
[`psl_data.cpp`](https://github.com/qt/qtbase/blob/v6.11.3/src/3rdparty/libpsl/psl_data.cpp)
matched a byte sequence in the packaged QtNetwork binary. Treat the
[list data and lookup code](https://github.com/qt/qtbase/blob/v6.11.3/src/3rdparty/libpsl/qt_attribution.json)
as separate entries when preparing notices. For the list data, check
the source delivery instructions against [MPL 2.0, section 3](https://www.mozilla.org/en-US/MPL/2.0/).

These are **search clues** from local binary strings. Check the build
records, component sources and actual linkage before assigning versions or
licenses. The list cannot establish the full set of embedded components.

| Location | Strings and components to investigate |
| --- | --- |
| QtCore | PCRE2 and the string `10.49 2026-09-28` |
| QtGui | libpng 1.6.59, FreeType and HarfBuzz markers |
| JPEG plugin | libjpeg-turbo 3.2.0 |
| libpython3.12 | OpenSSL 3.5.10 |
| Python extensions | libbzip2 and `1.0.8` in `_bz2`, liblzma and `5.8.5` in `_lzma`, libmpdec and `4.0.0` in `_decimal` |

For the release candidate, collect the matching license texts and notices
for CPython, its compiled dependencies, Qt and its plugins and translations,
the bindings, bootloader and runtime hooks. Review the
[third-party components in Qt](https://doc.qt.io/qt-6.11/licenses-used-in-qt.html)
against the actual files shipped. For the [LGPL option](https://www.qt.io/development/open-source-lgpl-obligations),
prepare the corresponding sources and document and exercise library
replacement on a separate signed copy. Check catalog and plugin usage
before pruning files. Rebuild and repeat [the package tests](testing.md)
after changes.

### Rechecking a local build

From the checkout with the pinned environment active, point `app` at the
ordinary bundle to inspect. The following commands read the signature,
version, architecture, run paths, linked libraries and archive tables.

```sh
app=dist/MaskGrove.app
codesign --verify --deep --strict "$app"
codesign -dv --verbose=4 "$app"
plutil -p "$app/Contents/Info.plist"
shasum -a 256 "$app/Contents/MacOS/MaskGrove" "$app/Contents/Frameworks/maskgrove-vision"
find "$app/Contents" -type f -print0 | xargs -0 file | grep 'Mach-O'
find "$app/Contents" -type f -exec sh -c '
    for binary do
        if file -b "$binary" | grep -q "Mach-O"; then
            otool -l "$binary"
        fi
    done
' sh {} +
pyi-archive_viewer -r -b "$app/Contents/MacOS/MaskGrove"
unzip -Z1 "$app/Contents/Resources/base_library.zip"
```

For matching native sections, use the offset of each arm64 slice plus the
file offset of `__TEXT,__text` and hash exactly the reported section size.
Compare bindable libraries to the matching installed architecture before
signing or replacing any files.

---

## Historical build 1 · macOS QA snapshot, 28 December 2026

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

### Build 1 runtime components and evidence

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

### Build 1 distribution follow-up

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

### Build 1 local application check after the QA snapshot

The ordinary Apple Silicon build at `69e65b5` occupies 77,872,557 logical bytes.
Its entry executable SHA-256 is
`0a6f0c95c52295a9329f3075a32e8ab9f421fa3450ddb5db7fb733fc951d5360`.
Its 121-entry Python archive excludes the QA launcher, acceptance and benchmark
modules, Pillow, Tesseract, the experiments and pytest. The local bundle passed
deep, strict signature verification. The ordinary and confirmation bundles used
the same packaged Vision binary with SHA-256
`15e4793136df242c78b1e53480992ce7a6bf795a4f0067081cd262d9dce176ea`.
This check does not close the distribution review.
