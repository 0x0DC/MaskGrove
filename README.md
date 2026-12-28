# MaskGrove

Review one screenshot at a time and export a flattened PNG with solid black covers. MaskGrove runs on your Mac. It suggests email addresses and IPv4 addresses using Apple Vision. You decide what to cover.

**Source preview for Apple Silicon.** [Build MaskGrove locally](#build-locally) to try it. The build uses an ad hoc signature for testing. There is no prebuilt Mac download yet. The tested host runs macOS 27.3. The included libraries require macOS 15 or later. Other macOS versions, Windows and Linux remain unverified.

**New in build 4** · The [optional Chrome prototype](#optional-chrome-prototype) opens the visible part of a web tab in the editor with one click. The default Mac build remains build 3.

## Choose your language

Select **English** in the top right to switch from Italian. Select **Italiano** to switch back. MaskGrove remembers your choice. On first launch it uses the first supported language in the system preferences, with English as the fallback.

The interface changes immediately. Your open image, covers and review decisions stay in place. If you switch during preview, check the preview again before exporting. Recognition always looks for both English and Italian text, even in the same screenshot.

## Try a synthetic ticket

1. Select **Try a sample** to open the light ticket in the current language.
2. Select the email and IPv4 rows to locate their rectangles. The eye shows one value in the list. The original image remains visible.
3. Choose **Rectangle** and drag across the entire customer ID. Leave the product version visible. Undo and redo once to check the placement.
4. Choose **Preview**. Check the three black covers, the visible version and the rest of the image. Choose **Edit** to make corrections.
5. Check **I checked the preview** and choose **Export PNG**. Use a new name in a local directory. MaskGrove rereads the file before reporting success.

Choose **All samples** on the start screen or **Samples** in the editor. Use Tab and Return to choose an exercise. Escape keeps your current work. Build 3 includes English versions of all three tickets offline. To see the same exercise in the other language, switch languages and reopen the sample.

| Sample | What to check |
| --- | --- |
| [Light ticket](examples/ticket-light-en.png) | Cover the email, IP and customer ID. Leave version 2.4.1 visible. |
| [Dark ticket](examples/ticket-dark-en.png) | Repeat on a dark background. Check the edges of each cover in the exported PNG. |
| [IP or version?](examples/build-vs-ip-en.png) | The same number appears twice. Exclude the build number in **Needs review** and keep the IP covered. |

Build 1 opens the light ticket directly. To try the other exercises there, choose **Open** and select a PNG from the checkout. The [project page](https://orbitadc.it/progetti/maskgrove/) and [interactive example](https://orbitadc.it/diario/maskgrove/) are in Italian.

## What to check before sharing

- **Review every part of the screenshot.** OCR can miss data or misread a character. A valid PNG confirms the selected pixels. It says nothing about sensitive details outside those rectangles.
- Names, customer codes, phone numbers, hosts, credentials and faces need manual review. Check corners, title bars, tabs, URLs and tooltips. A very short numeric value might be a version.
- When recognition fails, stops or finds nothing, retry or select **Review manually**. A preview with zero covers leaves every visible pixel exposed.
- Files in a cloud-backed directory may be transferred by your operating system or sync client. Choose a local directory for private material. The app keeps no recent-files list or saved project. It stores the chosen interface language. System caches, swap, backups and other applications are outside its control.

## Controls

| Key | Action |
| --- | --- |
| ⌘ Shift O | Choose an offline sample |
| ⌘ O, ⌘ Return | Open an image, run or stop analysis |
| R, V, N | Draw, select, add a centered cover |
| Arrow keys, Option + arrows | Move or resize the selected cover |
| Shift + arrows | Move in steps of ten source pixels |
| Delete | Remove a manual area or exclude a suggestion |
| Space + drag | Pan the image |
| Arrows in preview or pan mode | Pan, with larger steps when Shift is held |
| ⌘ 0, ⌘ 1, ⌘ +, ⌘ − | Fit, actual size, zoom in, zoom out |
| ⌘ Z, ⇧ ⌘ Z | Undo, redo within the current analysis |
| P, ⌘ S | Toggle preview, save the confirmed preview |
| ⌘ L, Option + Up | Edit the folder path or move to the parent in the picker |
| F1 | Show in-app help |

## Build locally

Use native arm64 Python 3.12 and the Apple Swift toolchain. The build downloads no OCR model. The first dependency installation needs the pinned packages or a local wheel cache.

```sh
git clone https://github.com/0x0DC/MaskGrove.git
cd MaskGrove
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
tools/build-mac.sh
open dist/MaskGrove.app
```

The build script regenerates `dist/MaskGrove` and `dist/MaskGrove.app`. Use a separate checkout to preserve an earlier build. To run directly from the checkout after building the helper, use `python -m maskgrove`. Keep all six PNGs in `examples/`. The default build excludes the instrumented QA entry point.

### Optional Chrome prototype

1. Run `tools/build-mac.sh --chrome` in the same environment. Open `dist/Prototipo-Chrome/Prova.command` to launch a dedicated Chrome profile with sync disabled.
2. In that window, open `chrome://extensions`, enable **Developer mode**, choose **Load unpacked** and select `dist/Prototipo-Chrome/Chrome`.
3. Open an HTTP or HTTPS page with fictional data. Click **Open in MaskGrove** or press **⌘⇧Y**. Review the capture, add missing covers and confirm the preview before exporting.

The prototype passes the visible area in memory without saving an original screenshot. The default build contains no Chrome host or listener. Neither build registers anything with Chrome during compilation. See [setup and removal](browser/README.md) and [what we tested](docs/testing.md#build-4-chrome-prototype).

### Checks

For the full Mac suite run `tools/check-mac.sh` with Node.js 24 available. It builds both Swift helpers, checks the extension with Node's built-in test runner and runs the Python checks below. No npm installation is required.

```sh
QT_QPA_PLATFORM=offscreen python -m pytest -q
ruff check maskgrove tools tests experiments
ruff format --check maskgrove tools tests experiments
```

Build first so tests can run the native Vision helper. The input limits are 64 MiB per file, 25 million pixels and 32,768 pixels per side. MaskGrove accepts a single static PNG or JPEG, applies orientation, converts tagged colors to sRGB and composites transparency onto white. The output is RGB8 at the oriented resolution. The app checks PNG structure, decodes the final bytes and compares every pixel against the intended result. It rejects existing destinations and never saves an editable project.

## Engineering notes

- [Development roadmap](ROADMAP.md)
- [How the OCR engine was selected](docs/ocr.md)
- [Synthetic screenshots and ground truth](docs/corpus.md)
- [Independent confirmation set](docs/confirmation.md)
- [Local privacy checks](docs/privacy-check.md)
- [Test the packaged application](docs/testing.md)
- [Component inventory](docs/dependencies.md)
- [Phone recognition experiment outside the app](experiments/phones.md)

Source code is available under [Apache-2.0](LICENSE). See [name and logo](BRANDING.md) for the separate visual identity.
