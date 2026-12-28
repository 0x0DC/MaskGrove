"""PL-32. Exercise local review on synthetic text rows with no application imports."""

from __future__ import annotations

import re
from collections import Counter
from typing import Literal, NamedTuple

# Brackets mark intended occurrences. The first marked span is the selection.
# Some later spans contain deliberate recognition or spacing errors.
CASES = {
    "address": (
        "Build «10.1.2.3»    IP «10.1.2.3»",
        "IP «10.1.2.3»:443, host [«10.1.2.3»]",
        "«10.1.2.3».",
        "110.1.2.3  10.1.2.30  v10.1.2.3  10.1.2.3.4  10x1x2x3",
        "Split «10.1. 2.3»",
    ),
    "email": (
        "From <«marta+qa@example.com»>",
        "To «marta+qa@example.com»; cc «marta+qa@example.com»",
        "other-marta+qa@example.com  marta+qa@example.com.au  marta+qa@example.company",
        "Split «marta+qa @example.com»",
    ),
    "client": (
        "Cliente «CLI-042»",
        "«CLI-042»/«CLI-042»",
        "Order CLI-042-1  XCLI-042  CLI-042A  CLI-042_test",
        "Misread «CLI-O42»",
    ),
    "phrase": (
        "Team «Pine Grove»",
        "«Pine Grove», («Pine Grove»)",
        "Alpine Grove  Pine Groves  XPine Grove  Pine Grove-01",
        "Extra space «Pine  Grove»",
    ),
}


class Span(NamedTuple):
    row: int
    start: int
    stop: int


class Suggestion(NamedTuple):
    source: str
    span: Span


Decision = Literal["review", "cover", "exclude"]


def fixture(annotations):
    rows, truth = [], []
    for row, text in enumerate(annotations):
        offset = 0
        for match in re.finditer(r"«([^«»]+)»", text):
            start = match.start() - offset
            truth.append(Span(row, start, start + len(match[1])))
            offset += 2
        rows.append(text.replace("«", "").replace("»", ""))
    return rows, truth


def find(rows, selected: Span, *, bounded=True):
    """Match the selected literal in the same immutable recognition result."""
    if not (
        0 <= selected.row < len(rows)
        and 0 <= selected.start < selected.stop <= len(rows[selected.row])
    ):
        raise ValueError("Invalid selection")
    value = rows[selected.row][selected.start : selected.stop]
    if not value.strip():
        raise ValueError("Empty selection")
    pattern = re.escape(value)
    if bounded:
        pattern = r"(?<![\w.@+%'-])" + pattern + r"(?![\w@+%'-]|\.\w)"
    matcher = re.compile(pattern)
    return [
        Span(row, *match.span())
        for row, text in enumerate(rows)
        for match in matcher.finditer(text)
    ]


def add_matches(decisions: dict[Suggestion, Decision], spans):
    for span in spans:
        decisions.setdefault(Suggestion("selection", span), "review")


def decide(decisions: dict[Suggestion, Decision], item: Suggestion, choice: Decision):
    if item not in decisions:
        raise KeyError("Unknown suggestion")
    decisions[item] = choice


def visible(decisions):
    return {item: choice for item, choice in decisions.items() if choice != "exclude"}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def check_review(spans):
    """Test every possible single exclusion in an otherwise populated review."""
    initial = {
        Suggestion("automatic", spans[0]): "review",
        Suggestion("automatic", spans[1]): "cover",
        Suggestion("manual", Span(0, 0, 3)): "cover",
    }
    add_matches(initial, spans)
    check(len(initial) == len(spans) + 3, "Duplicate or missing candidate")
    for span in spans:
        decisions = initial.copy()
        selected = Suggestion("selection", span)
        decide(decisions, selected, "exclude")
        expected = initial.copy()
        del expected[selected]
        check(visible(decisions) == expected, "Another suggestion disappeared or changed")

        # A repeat search must keep explicit decisions even in a different order.
        other = Suggestion("selection", next(s for s in spans if s != span))
        decide(decisions, other, "cover")
        before = decisions.copy()
        add_matches(decisions, reversed(spans))
        check(decisions == before, "Repeat search reset decisions or created duplicates")
        decide(decisions, selected, "review")
        check(visible(decisions).keys() == initial.keys(), "Failed to restore one occurrence")
    check(
        all(initial[Suggestion("selection", s)] == "review" for s in spans),
        "Unexpected decision outside the current review",
    )


def check_context():
    rows, truth = fixture(CASES["address"])
    build, ip = truth[:2]
    choices = {
        Suggestion("automatic", build): "review",
        Suggestion("automatic", ip): "cover",
    }
    # Start on the IP. The earlier, identical Build value must also be found.
    add_matches(choices, find(rows, ip))
    decide(choices, Suggestion("selection", build), "exclude")
    check(
        visible(choices)[Suggestion("automatic", build)] == "review",
        "A search decision suppressed a colocated alert",
    )
    decide(choices, Suggestion("automatic", build), "exclude")
    decide(choices, Suggestion("selection", ip), "cover")
    check(
        {s.span for s in visible(choices)} == set(truth[1:-1]),
        "Excluding the build hid a different copy",
    )
    check(
        {s.span for s, action in choices.items() if action == "cover"} == {ip},
        "The IP should be the only confirmed location",
    )


def evaluate():
    check_context()
    totals = Counter()
    for name, marked_rows in CASES.items():
        rows, truth = fixture(marked_rows)
        expected = set(truth)
        scores = []
        for bounded in (False, True):
            spans = find(rows, truth[0], bounded=bounded)
            found = set(spans)
            tp, fp, fn = len(found & expected), len(found - expected), len(expected - found)
            scores.append((tp, fp, fn))
            totals[bounded, "tp"] += tp
            totals[bounded, "fp"] += fp
            totals[bounded, "fn"] += fn
            if bounded:
                # The last label is the intentionally altered occurrence.
                check(spans == truth[:-1], "Unexpected exact occurrence list")
                check_review(spans)
        print(f"{name:<9}  literal {scores[0]}  bounded {scores[1]}  (TP, FP, FN)")
    for bounded in (False, True):
        tp, fp, fn = (totals[bounded, key] for key in ("tp", "fp", "fn"))
        method = "bounded" if bounded else "literal"
        print(f"{method:<9}  precision {tp}/{tp + fp}  recall {tp}/{tp + fn}")
    print(f"Individual exclusions checked  {totals[True, 'tp']}")


if __name__ == "__main__":
    evaluate()
