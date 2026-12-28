# Synthetic screenshots

The three exercises in [examples](../examples) use fictional support screens. Each has
an original PNG and an English PNG with the suffix `-en`. The two original tickets are
Italian and the IP exercise mixes Italian and English. Each pair uses the same values
and field coordinates. The surrounding text can change Vision's suggested rectangles.

Try them offline without generating the benchmark. In either ticket, accept the email and IP
suggestions, add a manual rectangle over the customer code, and keep the version visible.
In [IP or version?](../examples/build-vs-ip-en.png) the same value appears twice. Cover the
IP occurrence and leave the build occurrence visible.

## Generate the benchmark

From the repository root, use the development environment with Pillow installed.

```sh
python tools/corpus.py --split calibration
python -m pytest -q tests/test_corpus.py
```

Generate both splits with `python tools/corpus.py`. The output stays under `build/corpus/`
unless you specify `--output PATH`. Use a fresh directory for each benchmark session.
Only `--split example` and `--split all` rewrite the tracked screenshots and annotations.

| Directory | Tickets | Dashboards | Customer profiles | Layouts |
| --- | ---: | ---: | ---: | --- |
| `calibration/` | 7 | 7 | 6 | Rows with an activity panel |
| `holdout/` | 13 | 13 | 14 | Cards or a split panel |

Use the same 20 calibration images for both OCR engines. Record the chosen engine,
settings and rules before evaluating the other 40. Layouts are assigned before rendering.
The two splits share navigation and branding. They have separate field layouts, email
addresses, IP addresses and customer codes. The three demo tickets sit outside this count.

Each split includes Italian, English and bilingual screens, both themes, 1080p and 4K,
PNG and lossy JPEG, small text and low contrast. Three screens per split contain only
non-sensitive fields. Three calibration screens and six held-out screens include a build
number identical to an IP address elsewhere in the image. All values are synthetic.

The script uses local fonts in order of availability (Helvetica Neue, DejaVu Sans, Arial,
Pillow default). Fonts, rasterizer versions and encoders can affect pixel coordinates and
OCR results. Keep each generated image with its own annotations through the comparison.
The sample tests a small set of desktop layouts. It cannot establish recall on real tickets.

## Read the annotations

Every image has a JSON file with the same stem. `file` is the adjacent image name.
`id`, `split`, `family`, `layout`, `theme`, `language`, `font_pixels` and `low_contrast`
describe the case. `width` and `height` are native image dimensions. The four entries in
`labels` identify individual field values by `kind`, `text`, `action` and `rect`. Match
occurrences by position even if their text is identical.

| Action | Expected review outcome |
| --- | --- |
| `auto` | Suggest and fully cover an email or IPv4 address. |
| `manual` | Have the reviewer cover a customer code. |
| `review` | Check the ambiguous build in context and leave it visible. |
| `preserve` | Leave a version or other contextual value visible. |

A rectangle is `[x, y, width, height]` in source pixels from the top left. Its right and
bottom edges are exclusive. It encloses the rendered glyph mask before encoding, with no
extra margin. JPEG compression can spread color beyond the glyphs. A reviewer should
inspect the whole image and allow a margin where needed. Verify unselected pixels
against the decoded original, including captions and surrounding context.

The JSON files contain the expected text in clear. They belong only to these synthetic
test fixtures. Never attach them to a redacted copy or use real screenshots for this corpus.
