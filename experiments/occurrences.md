# PL-32 · Reviewing repeated values

A selection can help a reviewer find other copies on the same screenshot. In this synthetic trial, checking the characters at each end of a match removed 14 false alerts. Both methods missed four intended copies with spacing or recognition errors. Keep the experiment separate from the desktop application.

Run from the repository root with Python 3.12.

```sh
python3 -B experiments/occurrences.py
```

The script uses the standard library, accepts no user data and prints aggregate counts. It runs locally on four invented text samples. It loads neither a recognition engine nor the application.

## Search trial

Each sample contains one selected value, repeated occurrences, similar strings and one deliberately altered occurrence. The annotations identify the intended spans before matching. The 18 targets include the four starting selections. Fourteen were exact copies. The other four model discrepancies between visible content and recognized text.

The literal search treats every character in the selection literally, including dots and plus signs. It searches each row separately and preserves case. The bounded search also rejects adjoining word characters, email punctuation and hyphens. It rejects a preceding dot and a following dot that continues into another word or digit. This permits a sentence-ending period.

| Selection | Targets | Literal hits | Literal false alerts | Bounded hits | Bounded false alerts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Address appearing as an IP and a build | 6 | 5 | 4 | 5 | 0 |
| Email with a plus sign | 4 | 3 | 3 | 3 | 0 |
| Customer code | 4 | 3 | 4 | 3 | 0 |
| Two-word phrase | 4 | 3 | 3 | 3 | 0 |
| Total | 18 | 14 | 14 | 14 | 0 |

Literal precision was 14/28 (50%). Bounded precision was 14/14 (100%). Both methods reached 14/18 recall (77.8%). The misses were a split address, an extra space before an email separator, a letter substituted for a digit, and a doubled space inside a phrase.

## Individual decisions

Each suggestion belongs to a single recognition result. Its identity combines the suggestion source, row and half-open character range. A newly found occurrence starts in review. Repeating the search preserves earlier choices.

The script tests each of the 14 exact occurrences as the sole exclusion. It checks the complete set of other visible suggestions and their decisions, including existing automatic and manual suggestions. Each trial also confirms a different copy, repeats the search in reverse result order and restores the excluded copy.

A separate check starts from the IP in a row containing an identical earlier Build value. Excluding the search result for Build leaves its automatic alert open. After the reviewer explicitly excludes that alert and confirms the IP, only the IP location is marked for coverage. Other exact copies remain available for review. All 14 isolation checks and the separate Build check passed.

## Limits

The fixtures were designed alongside the matching rules. The scores describe those examples alone. The trial assumes stable row boundaries and offsets. It does not evaluate OCR quality, pixel boxes, layout changes, cross-line matches or the cost of resolving multiple alerts on one span. A future study should measure these on fresh synthetic screenshots and test how to present overlapping suggestions without silently resolving them.
