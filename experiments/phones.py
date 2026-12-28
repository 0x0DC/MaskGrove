"""PL-28. Standalone, synthetic field classification. No application imports."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

# Each fixture is a label and a pre-segmented value. Empty labels model lost context.
# Values are invented shapes, never intended for dialing. Some shapes recur under
# different labels to test whether a change of context changes the decision.
FIXTURES = {
    "Italy, explicit": (
        ("Telefono", "+39 02 0000 0101"),
        ("Mobile", "+39 320 000 0102"),
        ("Tel.", "0039 06 0000 0103"),
        ("Phone", "0039-320-000-0104"),
        ("", "+390200000105"),
        ("Contatto", "+39 (06) 0000 0106"),
        ("Cell.", "+39\u202f320\u202f000\u202f0107"),
        ("", "0039.02.0000.0108"),
    ),
    "Italy, domestic": (
        ("Telefono", "02 0000 0101"),
        ("Mobile", "320 000 0102"),
        ("Tel.", "06.0000.0103"),
        ("Phone", "320-000-0104"),
        ("", "0200000105"),
        ("Contatto", "(06) 0000 0106"),
        ("Cell.", "320\u00a0000\u00a00107"),
        ("Recapito", "02 0000 0108"),
    ),
    "International, explicit": (
        ("Phone", "+1 (202) 555-0101"),
        ("Call", "001 202 555 0102"),
        ("", "+44 20 7946 0103"),
        ("Office", "0044-20-7946-0104"),
        ("Work", "+33 1 00 00 01 05"),
        ("", "0033.1.00.00.01.06"),
        ("Contact", "+49 (30) 0000-0107"),
        ("Direct", "00493000000108"),
        ("", "+81 3 0000 0109"),
        ("Tel.", "0081 3 0000 0110"),
        ("Assistenza", "+61 2 0000 0111"),
        ("Primary", "0061 2 0000 0112"),
    ),
    "Customer code": (
        ("Codice cliente", "CLI-042"),
        ("Customer ID", "3200000102"),
        ("Cliente", "02 0000 0101"),
        ("Client", "0039-320-000-0104"),
        ("Account", "0033.1.00.00.01.06"),
        ("ID", "1234567890"),
        ("Customer", "001 202 555 0102"),
        ("", "00390200000108"),
        ("Code", "A002-12345678"),
        ("Account", "000012345678901234"),
    ),
    "Order number": (
        ("Ordine", "ORD-0102"),
        ("Order", "0200000105"),
        ("N. ordine", "320-000-0104"),
        ("Order no.", "0044-20-7946-0104"),
        ("Purchase order", "0039 06 0000 0103"),
        ("Ordine", "0081 3 0000 0110"),
        ("PO", "000000000123"),
        ("", "00493000000108"),
        ("Order", "2026-01-0001"),
        ("Rif.", "8123"),
    ),
    "Version": (
        ("Versione", "2.4.1"),
        ("Version", "10.1.2.3"),
        ("Build", "2026.12.28.1"),
        ("Release", "0039.02.0000.0108"),
        ("Build", "0033.1.00.00.01.06"),
        ("Firmware", "0039-320-000-0104"),
        ("", "0039.02.0000.0108"),
        ("Ver.", "3.200.000.102"),
        ("Version", "v2026.01.02"),
        ("", "2.0.0-rc.1"),
    ),
}
POSITIVES = {"Italy, explicit", "Italy, domestic", "International, explicit"}
NUMBER = re.compile(r"\+?[0-9() .-]+")
CONFLICT = re.compile(
    r"\b(?:cliente|customer|client|account|ordine|order|versione?|build|release|firmware|ver)\b",
    re.IGNORECASE,
)
CONTACT = re.compile(
    r"\b(?:tel|telefono|phone|mobile|cell|cellulare|contatto|contact)\b", re.IGNORECASE
)


def candidate(label: str, value: str, *, contextual: bool) -> bool:
    value = unicodedata.normalize("NFKC", value).strip()
    if not NUMBER.fullmatch(value):
        return False
    digits = re.sub("[^0-9]", "", value)
    international = value.startswith(("+", "00"))
    if value.startswith("00"):
        digits = digits[2:]
    if not 8 <= len(digits) <= 15:
        return False
    if not contextual:
        return True
    if CONFLICT.search(label):
        return False
    if international:
        return not digits.startswith("0")
    return bool(CONTACT.search(label)) and digits.startswith(("0", "3")) and len(digits) <= 11


def evaluate(contextual: bool) -> None:
    scores = Counter()
    print("Context" if contextual else "Shape")
    for group, rows in FIXTURES.items():
        found = sum(candidate(label, value, contextual=contextual) for label, value in rows)
        print(f"  {group:<25} {found}/{len(rows)} flagged")
        if group in POSITIVES:
            scores["tp"] += found
            scores["fn"] += len(rows) - found
        else:
            scores["fp"] += found
            scores["tn"] += len(rows) - found
    tp, fp, fn, tn = (scores[key] for key in ("tp", "fp", "fn", "tn"))
    print(f"  TP {tp}  FP {fp}  FN {fn}  TN {tn}")
    print(f"  Precision {tp}/{tp + fp}  Recall {tp}/{tp + fn}")


if __name__ == "__main__":
    evaluate(contextual=False)
    evaluate(contextual=True)
