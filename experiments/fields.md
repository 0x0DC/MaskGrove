# PL-31 · User paths and labeled credentials

Keep both rules experimental. Reading a nearby caption helped on these fictional fields,
but seven labeled credentials and three user paths still went undetected. Four detected
values already lacked characters. A matching field alone gives no assurance that a
rectangle would contain all the original text.

Run the experiment and its separate checks from the repository root with Python 3.12.

```sh
python3 -B experiments/fields.py
python3 -B -m pytest -q experiments/fields.py
```

The standalone script uses only the standard library. It accepts no data, reads no
documents or environment secrets, checks no actual paths, makes no connections and
prints only group totals. All 65 fields are invented. The credential examples are
stationery names and short indices serving as stand-ins. They carry no authority.
The app and its package have no dependency on this study.

## Error catalog and method

The first evaluation exposed a context problem across lines. Transcriptions can also
lose characters. These tests simulate both issues on pre-segmented fields without
reading any OCR output. Each fixture supplies a value, an optional same-line label
and an optional caption above it with a relative position.

| Error pattern | Controlled variation | Consequence |
| --- | --- | --- |
| Context on a separate line | Vary the gap and horizontal alignment | A valid label can fall outside the search area. |
| Neighboring caption | Pair the same value and apparent caption with a different intended field | Geometry can admit an unrelated caption. |
| Missing caption characters | Delete part or all of an explicit label | Exact label matching misses the value. |
| Missing value characters | Remove a root character, account character or part of a stand-in | Detection can fail or succeed with incomplete text. |
| Non-sensitive context | Mix examples, shared folders, status text, IDs and masked values | Similar shapes and labels can prompt extra reviews. |

The **inline** rule uses only the current field label. The **nearby** rule falls back
to the caption above when the inline label is blank, the left edges differ by at
most 12 synthetic units and the vertical gap is 0–20 units. These are exploratory
bounds on one coordinate scale. Both rules fold case, normalize Unicode with NFKC
and collapse whitespace.

The path check looks for a home-directory root on Linux, macOS or Windows and an
account segment. It skips common shared or default accounts and known example or
URL labels. The credential check requires an explicit English or Italian caption,
an alphanumeric character in the value and no match to a small list of status strings.
Each category has its own positive and negative fixtures. Each field counts once.

## Results

A true positive (TP) means the rule flagged a target field. A false positive (FP)
flags a counterexample. A false negative (FN) misses a target and a true negative
(TN) leaves a counterexample alone. Damaged TP counts the subset of true positives
with simulated value loss.

| Category | Context | TP | FP | FN | TN | Damaged TP | Precision | Recall |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| User path | Inline | 11 | 4 | 3 | 12 | 2 | 11/15 | 11/14 |
| User path | Nearby | 11 | 2 | 3 | 14 | 2 | 11/13 | 11/14 |
| Credential | Inline | 7 | 1 | 11 | 16 | 1 | 7/8 | 7/18 |
| Credential | Nearby | 11 | 2 | 7 | 15 | 2 | 11/13 | 11/18 |

| Counterexample group | Inline false alerts | Nearby false alerts |
| --- | ---: | ---: |
| Shared or system paths | 0/6 | 0/6 |
| Example paths | 3/5 | 1/5 |
| Path lookalikes | 1/5 | 1/5 |
| Unrelated credential labels | 0/6 | 0/6 |
| Unavailable or status values | 1/6 | 1/6 |
| Neighboring credential fields | 0/5 | 1/5 |

Two false path alerts remain because a distant example caption and a displaced URL
label provide no usable context. All three missed paths have damaged roots. The
nearby credential rule misses two displaced labels, four incomplete or absent labels
and one missing value. It flags a status and a neighboring field. That field has
exactly the same visible inputs as one genuine target in this study.

These are design fixtures without an independent evaluation split. The numbers
cannot estimate real-world accuracy or pixel coverage. Before considering a product
change, test new synthetic screenshots with unseen layouts, actual OCR and annotated
character boundaries. Measure incomplete redactions and reviewer corrections separately.
