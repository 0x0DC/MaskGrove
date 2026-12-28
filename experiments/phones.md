# PL-28 · Phone-like fields

Keep phone detection out of the first release. Adding label context removed
18 false alerts from this deliberately difficult set, but the rule still
flagged three identifiers and missed two domestic contact numbers.

Run the standalone experiment from the repository root with Python 3.12.

```sh
python3 -B experiments/phones.py
```

The script uses the standard library and 58 hand-authored synthetic fields.
It prints aggregate counts, accepts no user data and makes no network calls.
The application, packaged runtime, OCR corpus and automated suite do not
depend on the experiment.

## Comparison

Each input is a separately annotated label and value. The positive groups
include Italian landline and mobile shapes with and without a country prefix.
All other international shapes include an explicit plus sign or double zero.
The fixtures include compact digits, groups separated by spaces or hyphens,
dots, parentheses and nonbreaking spaces. Some positive and negative fields
have identical values, including one pair with no label to tell them apart.

The **shape** rule normalizes Unicode with NFKC, allows digits and the
listed punctuation with an optional leading plus sign, strips an opening
double zero and accepts 8 to 15 digits. The **context** rule also rejects
known customer, order and software labels. For explicit international forms
it requires a nonzero first digit after the prefix. For domestic forms it
requires a recognized contact label, an initial 0 or 3 and 8 to 11 digits.
These are experimental cutoffs. Neither rule checks number allocation.

| Ground truth | Shape flagged | Context flagged |
| --- | ---: | ---: |
| Italian phone with explicit prefix | 8/8 | 8/8 |
| Italian phone in domestic form | 8/8 | 6/8 |
| Other phone with explicit prefix | 12/12 | 12/12 |
| Customer code, false alert | 7/10 | 1/10 |
| Order number, false alert | 8/10 | 1/10 |
| Version, false alert | 6/10 | 1/10 |

| Metric | Shape | Context |
| --- | ---: | ---: |
| Precision | 28/49 (57.1%) | 26/29 (89.7%) |
| Recall | 28/28 (100%) | 26/28 (92.9%) |
| False positives | 21/30 | 3/30 |
| Missed phones | 0/28 | 2/28 |

All three residual false alerts lack a label and resemble international
numbers starting with double zero. One missed Italian number lacks a label.
The other has a label outside the rule's vocabulary. Adding more synonyms
cannot resolve identical unlabeled strings with different meanings.

## Limits

These counts describe the fixtures used to design the rules. There is no
independent test split or estimate of real-world prevalence. All values are
pre-segmented, and the script assumes the label belongs to the field. It
does not measure OCR substitutions, broken rows, mixed text, extensions,
box coverage or the cost of manual review. Its punctuation tests permit
invalid groupings. A future study should use new annotated screenshots,
withhold entire layouts, and measure how lost or misaligned labels affect
corrections before proposing integration.
