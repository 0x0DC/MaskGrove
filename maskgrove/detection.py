"""Match contact and network data with their individual source rectangles."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

Box = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class Word:
    text: str = field(repr=False)
    rect: Box
    confidence: float


@dataclass(frozen=True, slots=True)
class Hit:
    kind: str
    text: str = field(repr=False)
    rect: Box
    uncertain: bool
    reason: str


_EMAIL = re.compile(
    r"(?<![\w.%+-])[\w.%+'-]{1,64}@"
    r"(?:[\w-]{1,63}\.){1,32}[a-zA-Z]{2,63}(?![\w-])"
)
_IPV4 = re.compile(r"(?<![\d.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?!\d|\.\d)")
_VERSION = re.compile(r"\b(?:build|versione?|release|firmware|ver|v)[\s:./#=-]*$", re.IGNORECASE)


def _rows(lines: list[list[Word]]):
    """Align labels and values even when OCR returned separate observations."""

    def center(word: Word) -> float:
        return word.rect[1] + word.rect[3] / 2

    row: list[Word] = []
    for word in sorted((word for line in lines for word in line), key=center):
        if row and center(word) - center(row[0]) > min(row[0].rect[3], word.rect[3]) * 0.48:
            yield sorted(row, key=lambda w: w.rect[0])
            row = []
        row.append(word)
    if row:
        yield sorted(row, key=lambda w: w.rect[0])


def _groups(words: list[Word]):
    """Rejoin punctuation across short gaps only, never across table gutters."""
    group: list[Word] = []
    for word in words:
        if group:
            prev = group[-1]
            gap = word.rect[0] - (prev.rect[0] + prev.rect[2])
            punctuation = prev.text.endswith((".", "@", "+", "-")) or word.text.startswith(
                (".", "@", "+", "-")
            )
            if not punctuation or gap > 0.80 * min(prev.rect[3], word.rect[3]):
                yield group
                group = []
        group.append(word)
    if group:
        yield group


def _bounds(words: list[Word], width: int, height: int) -> Box:
    left = min(w.rect[0] for w in words)
    top = min(w.rect[1] for w in words)
    right = max(w.rect[0] + w.rect[2] for w in words)
    bottom = max(w.rect[1] + w.rect[3] for w in words)
    # OCR provides approximate boxes. Include glyph edges, then clip to the image.
    pad = max(3, round((bottom - top) * 0.20))
    x, y = max(0, left - pad), max(0, top - pad)
    return x, y, min(width, right + pad) - x, min(height, bottom + pad) - y


def _version_above(rows: list[list[Word]], value: Word) -> bool:
    """Consider only the nearest aligned cell, stopping at intervening content."""
    x, y, _, h = value.rect
    for row in reversed(rows):
        if y - max(w.rect[1] + w.rect[3] for w in row) > 3 * h:
            break
        aligned = [
            w
            for w in row
            if abs(w.rect[0] - x) <= 1.6 * h
            and 0 <= y - w.rect[1] - w.rect[3] <= 2.5 * max(h, w.rect[3])
        ]
        if aligned:
            return any(_VERSION.fullmatch(w.text) for w in aligned)
    return False


def detect(lines: list[list[Word]], width: int, height: int) -> list[Hit]:
    hits = []
    previous = []
    for row in _rows(lines):
        context = ""
        for group in _groups(row):
            token = unicodedata.normalize("NFKC", "".join(word.text for word in group))
            for kind, pattern in (("email", _EMAIL), ("ipv4", _IPV4)):
                for match in pattern.finditer(token):
                    value = match.group()
                    if kind == "ipv4" and any(int(part) > 255 for part in value.split(".")):
                        continue
                    prefix = context + token[: match.start()]
                    uncertain = kind == "ipv4" and (
                        bool(_VERSION.search(prefix))
                        or (
                            not re.search(r"\bip(?:v4)?[\s:=-]*$", prefix, re.IGNORECASE)
                            and _version_above(previous, group[0])
                        )
                    )
                    hits.append(
                        Hit(
                            kind,
                            value,
                            _bounds(group, width, height),
                            uncertain,
                            "version" if uncertain else kind,
                        )
                    )
            context = (context + token + " ")[-64:]
        previous = [*previous[-3:], row]
    return hits
