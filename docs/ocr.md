# Local text recognition on macOS

## Decision, 28 December 2026

Use Apple Vision on the tested Apple Silicon configuration. Vision missed zero
targets on the 20 calibration images. Tesseract missed five. Vision also used
less additional disk space, less worker memory and less time in this test.
Tesseract remains a candidate for other platforms. This choice and the rules
were fixed before evaluating the 40 held-out cases.

The test machine was an Apple M4 Pro with 24 GiB running macOS 27.3 (26C62).
MaskGrove 0.1.0.dev1 used Python 3.12.16 and PySide6 Essentials 6.11.3.
SHA-256 prefixes identify the calibration inputs and implementation at selection.

| Source | SHA-256 prefix |
| --- | --- |
| tools/corpus.py | 861e98191194 |
| tools/vision.swift | 505e59f5dce1 |
| maskgrove/detection.py | bc502f65d9d4 |
| maskgrove/ocr.py | 8435e40a88f9 |
| tools/benchmark.py | d5ae62bdb478 |

### Calibration results

The same 20 synthetic screens include 17 positives, three negatives and
three version numbers that need human review. The rows below measure
occurrences. A suggestion must intersect the correct location and have
the correct category and review state. Each match consumes one suggestion.
Full coverage additionally requires the entire annotated ink rectangle inside
the proposed mask. The source rectangles precede JPEG compression.

| Engine | Category | Precision | Recall | Missed | Spurious | Full coverage of matches | Exact text of matches |
| --- | --- | --- | --- | ---: | ---: | --- | --- |
| Vision | Email | 17/17 | 17/17 | 0 | 0 | 17/17 | 17/17 |
| Vision | IPv4 | 17/17 | 17/17 | 0 | 0 | 17/17 | 16/17 |
| Vision | Version review | 3/3 | 3/3 | 0 | 0 | 3/3 | 3/3 |
| Tesseract | Email | 15/15 | 15/17 | 2 | 0 | 15/15 | 15/15 |
| Tesseract | IPv4 | 14/14 | 14/17 | 3 | 0 | 14/14 | 14/14 |
| Tesseract | Version review | 3/3 | 3/3 | 0 | 0 | 3/3 | 3/3 |

The Vision pipeline dropped the final digit of an IPv4 value on dashboard-02.
The rectangle still covered the entire original value. The separate dark
demo ticket also had an IPv4 transcription error. Always check the source
pixels. Tesseract missed both automatic fields on customer-03 and ticket-03
and the IPv4 field on ticket-05. The expected text was absent from the OCR
tokens at those locations. Neither run showed missed rule matches on correctly
read targets or partial boxes on matched targets. Fixing omissions would
require zero extra rectangles for Vision and five for Tesseract. These counts
exclude the planned 17 manual customer codes and three review decisions.

Both engines ran again under a process sandbox denying network operations.
Both loaded English and Italian successfully, with identical detection
counts. Results below come from that repeat. Each sample started a fresh
worker. Timings include pixel conversion, pipes, recognition, parsing and
rules. They exclude loading the image and updating the GUI.

| Engine | 1080p median / max, 14 cases | 4K median / max, 6 cases | Peak worker RSS | Additional OCR bytes |
| --- | --- | --- | ---: | ---: |
| Vision | 0.173 / 0.183 s | 0.275 / 0.287 s | 115.1 MiB | 101,232 |
| Tesseract | 0.343 / 0.401 s | 0.591 / 0.656 s | 219.8 MiB | 15,752,002 |

Peak RSS is the largest child maximum reported by getrusage. It excludes
the parent app, OS services and accelerator memory. Additional bytes count
the local Swift helper or the native tesserocr extension,
bundled dynamic libraries and both model files. They exclude common runtime
dependencies and system frameworks. The system was already warm. During
initial development an early Vision invocation exceeded ten seconds.
First launch on a clean profile, observed network traffic, user review and
packaged-app latency require separate checks. No other OS version is certified
by this experiment.

After a Qt callback lifetime fix in `maskgrove/ocr.py` (SHA-256 prefix
`03a621a36b2d`), all 20 calibration images also ran through the app's
asynchronous process runner. In-memory test copies used 90° rotations in
both directions with compensating EXIF orientation. The normalized images
kept their native dimensions and the detection, transcription and coverage
counts were unchanged. The recognition parameters and rules stayed fixed.

### Runtime contract

The app sends only the oriented image size (two little-endian 32-bit unsigned
integers) and packed RGBX pixels through a private pipe. The child returns
JSON arrays of words with upper-left pixel rectangles and confidence.
The app discards worker diagnostics, rejects invalid replies and stops the
worker on cancellation, supersession, timeout (60 seconds) or excessive
output (4 MiB). Each job has its own process identity. No OCR image file
or recognized-text log is created by the app. A separate process alone
does not restrict OS permissions.

Vision uses VNRecognizeTextRequest revision 3 with accurate recognition,
English (en-US) and Italian (it-IT), language correction off and minimum
text height 0.003. Every request checks both system languages. Missing
support fails the analysis so the user can choose manual review. Other
system configurations need the same offline test before release.

Both engines use the same local rules. Short horizontal gaps next to email
or address punctuation can join fragments on a row. The detector accepts
four decimal octets from 0 to 255. Nearby build or version labels send a
four-part number to review. Each proposal includes a margin of 20% of text
height, at least three pixels, clipped at the image edges. Confidence and
rule reason are independent. OCR mistakes, omitted text, joined tokens and
imprecise boxes remain possible.

## Reproduce the comparison

Use the project's Python environment at the repository root. Build the
local helper and generate only the calibration cases.

```sh
mkdir -p build
xcrun swiftc -target arm64-apple-macos13.0 -O tools/vision.swift -o build/maskgrove-vision
.venv/bin/python -m tools.corpus --split calibration
```

For the benchmark only, install tesserocr 2.13.0 in the ignored directory
`.local/benchmark`. Its arm64 wheel contains Tesseract 5.5.4 and Leptonica
1.87.0. Use the sparse text page segmentation mode with eng+ita. The two
[tessdata_fast models](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd)
are development dependencies. The Mac app ships neither the wheel nor the models.

```sh
uv pip install --python .venv/bin/python --target .local/benchmark --only-binary=:all: --no-deps tesserocr==2.13.0
mkdir -p .local/benchmark/tessdata
base=https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd
for lang in eng ita; do
  curl --fail --location "$base/$lang.traineddata" -o ".local/benchmark/tessdata/$lang.traineddata"
done
shasum -a 256 -c <<'CHECKSUMS'
7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  .local/benchmark/tessdata/eng.traineddata
b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827  .local/benchmark/tessdata/ita.traineddata
CHECKSUMS
```

Run each backend separately, after verifying the model checksums. The
benchmark reports aggregate counts and optionally synthetic case identifiers.

```sh
for engine in vision tesseract; do
  /usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)' .venv/bin/python -m tools.benchmark "$engine" --verbose
done
```

## Post-calibration changes

The hashes above identify the selection trial. The first held-out trial exposed
three misclassified version headers, a damaged dotted address and two failed scans.
Those 40 images then became regression cases. The revised detector considers the
nearest heading above an aligned cell. It stops at intervening content and respects
an explicit inline IP label. Vision can retry one failed recognition operation
within the original job timeout.

For a short dotted token with three numeric groups and one damaged group, the worker
can reread a padded 2× crop in memory. All previously readable groups must agree.
The rule engine still validates all four octets. This path is limited to four crops
per image. It cannot recover every bad transcription.

The fresh 40-image confirmation run used revision `902b462` and macOS 27.3. On 37
positive images and three negative controls, all 37 emails, 37 IPv4 addresses and
six ambiguous version fields had one correct, fully covering proposal per occurrence.
Three IPv4 strings were transcribed inaccurately. All 40 PNGs passed the field and
pixel checks. A local rebuild reproduced these counts. See [the procedure](testing.md).
These are measurements on generated fixtures. They do not predict accuracy on
previously unseen user screenshots.
