"""Generate fictional support screens and matching half-open pixel annotations."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = ("ticket", "dashboard", "customer")
# A full layout is assigned to one split before any variations are made.
CALIBRATION_SIZES = (7, 7, 6)


@dataclass(frozen=True)
class Case:
    id: str
    family: str = "ticket"
    layout: str = "rows"
    split: str = "example"
    language: str = "it"
    theme: str = "light"
    width: int = 1280
    size: int = 22
    compressed: bool = False
    faint: bool = False
    negative: bool = False
    ambiguous: bool = False
    number: int = 0


BASE_DEMOS = (
    Case("ticket-light"),
    Case("ticket-dark", theme="dark"),
    Case("build-vs-ip", language="mixed", ambiguous=True),
)
DEMOS = BASE_DEMOS + tuple(replace(case, id=f"{case.id}-en", language="en") for case in BASE_DEMOS)


def cases():
    for index, family in enumerate(FAMILIES):
        for i in range(20):
            calibration = i < CALIBRATION_SIZES[index]
            variant = i + index * 3
            yield Case(
                f"{family}-{i + 1:02}",
                family,
                layout="rows" if calibration else ("tiles" if i % 2 else "split"),
                split="calibration" if calibration else "holdout",
                language=("it", "en", "mixed")[(i + index) % 3],
                theme="dark" if variant % 2 else "light",
                width=3840 if i in (0, 3, 7, 10, 15, 18) else 1920,
                size=(11, 22, 18, 19, 21, 20, 17)[variant % 7],
                compressed=variant % 5 in (1, 4),
                faint=i in (2, 5, 8, 11, 16, 19),
                negative=i in (5, 14),
                ambiguous=i in (3, 10, 17),
                number=index * 20 + i + 1,
            )


@lru_cache(maxsize=100)
def font(size: int, bold: bool):
    # Use installed typefaces only. No font files travel with the screenshots.
    for path, face in [
        ("/System/Library/Fonts/HelveticaNeue.ttc", 1 if bold else 0),
        ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 0),
        ("arialbd.ttf" if bold else "arial.ttf", 0),
    ]:
        try:
            return ImageFont.truetype(path, size, index=face)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def fields(case: Case):
    it = case.language != "en"
    client = "Codice cliente" if it else "Customer ID"
    version = "Versione" if it else "Version"
    n = case.number
    address = f"support+{n}@example.org" if n % 3 else f"team.{n}@example.com"
    ip = ("10.0.4.", "192.0.2.", "198.51.100.", "203.0.113.")[n % 4] + str(n)
    if not n:
        address, ip = "marta@example.com", "192.0.2.42"
    if case.ambiguous:
        ip = "10.1.2.3" if not n else f"10.1.{n}.3"
    rows = [
        ("Email", "email", address, "auto"),
        ("IP", "ipv4", ip, "auto"),
        (client, "client", f"CLI-{42 + n:03}", "manual"),
        ("Build", "version", ip, "review")
        if case.ambiguous
        else (version, "version", "2.4.1" if not n else f"2.{n}.1", "preserve"),
    ]
    if case.negative:
        rows[:3] = [
            ("Canale" if it else "Channel", "context", "Web", "preserve"),
            ("Server", "context", "EU West", "preserve"),
            ("Piano" if it else "Plan", "context", "Standard", "preserve"),
        ]
    offset = n % 4
    return rows[offset:] + rows[:offset]


class Screen:
    """Paint at native pixel resolution using a 1280 x 720 logical grid."""

    def __init__(self, case: Case):
        self.case = case
        self.scale = case.width / 1280
        self.labels = []
        dark = case.theme == "dark"
        self.bg, self.paper = ("#101B29", "#1A2A3D") if dark else ("#F2F5FA", "#FFFFFF")
        self.fg, self.muted = ("#EFF6FF", "#ACBED1") if dark else ("#162B46", "#536782")
        self.line = "#33455B" if dark else "#DCE4EF"
        self.accent = "#64DEC7" if dark else "#01756B"
        self.tint = "#193A3C" if dark else "#E1F7F1"
        self.faint = "#62758B" if dark else "#ADB8C6"
        self.image = Image.new("RGB", (case.width, self.px(720)), self.bg)
        self.draw = ImageDraw.Draw(self.image)
        self.header()
        self.content()

    def px(self, n):
        return round(n * self.scale)

    def box(self, x, y, w, h, fill, r=0, border=None):
        self.draw.rounded_rectangle(
            (self.px(x), self.px(y), self.px(x + w) - 1, self.px(y + h) - 1),
            radius=self.px(r),
            fill=fill,
            outline=border,
            width=self.px(1),
        )

    def text(self, x, y, value, size=16, color=None, bold=False, *, label=None):
        face = font(self.px(size), bold)
        # Measure actual anti-aliased glyph ink, excluding typographic padding.
        left, top, right, bottom = face.getbbox(value)
        mask = Image.new("L", (right - left, bottom - top))
        ImageDraw.Draw(mask).text((-left, -top), value, fill=255, font=face)
        mask = mask.crop(mask.getbbox())
        pos = self.px(x), self.px(y) - mask.height // 2
        if pos[0] + mask.width > self.image.width or pos[1] + mask.height > self.image.height:
            raise ValueError(f"{self.case.id} contains clipped text")
        self.image.paste(color or self.fg, pos, mask)
        if label:
            kind, action = label
            self.labels.append(
                {"kind": kind, "text": value, "action": action, "rect": [*pos, *mask.size]}
            )

    def header(self):
        it = self.case.language == "it"
        self.box(0, 0, 1280, 76, "#10263E")
        # Small four-petal mark, navigation, active tab and workspace avatar.
        for i in range(4):
            self.box(
                60 + 17 * (i % 2),
                22 + 17 * (i // 2),
                15,
                15,
                ("#64DEC7", "#B5FADE", "#94F0DC", "#3EB5B1")[i],
                (7 if i % 3 == 0 else 3),
            )
        self.text(105, 38, "DemoDesk", 22, "white", True)
        tabs = ("Ticket", "Attività", "Clienti") if it else ("Tickets", "Activity", "Customers")
        for i, caption in enumerate(tabs):
            x = 312 + i * 121
            active = self.case.family == FAMILIES[i]
            self.text(x, 38, caption, 16, "white" if active else "#A9BDCF", active)
            if active:
                self.box(x, 72, 61, 4, "#64DEC7", 2)
        self.box(1035, 34, 8, 8, "#64DEC7", 4)
        self.text(1053, 38, "Sandbox", 15, "#CBDAE6")
        self.box(1176, 17, 42, 42, "#34516D", 21)
        self.text(1186, 38, "DD", 14, "white", True)

    def details(self):
        it = self.case.language != "en"
        x = 832
        self.box(x, 219, 388, 409, self.paper, 16, self.line)
        self.text(x + 30, 260, "Attività recente" if it else "Recent activity", 21, bold=True)
        self.box(x + 30, 295, 328, 1, self.line)
        self.box(x + 37, 333, 2, 200, self.line)
        events = (
            ("Analisi in corso", "Diagnostica ricevuta", "Segnalazione aperta")
            if it
            else ("Under review", "Diagnostics received", "Request opened")
        )
        for i, message in enumerate(events):
            y = 337 + i * 95
            self.box(x + 30, y - 8, 16, 16, self.accent if i == 0 else self.line, 8)
            self.box(x + 35, y - 3, 6, 6, self.paper, 3)
            self.text(x + 66, y, message, 17, bold=True)
            self.text(
                x + 66,
                y + 30,
                ("Oggi" if it else "Today") + "   /   " + ("10:42", "10:36", "10:27")[i],
                15,
                self.muted,
            )

    def value(self, x, y, field):
        _, kind, text, action = field
        self.text(
            x,
            y,
            text,
            self.case.size,
            self.faint if self.case.faint else self.fg,
            bold=self.case.number % 3 == 0,
            label=(kind, action),
        )

    def content(self):
        it = self.case.language != "en"
        family = FAMILIES.index(self.case.family)
        headings = (
            ("Sincronizzazione in pausa", "Monitoraggio servizi", "Profilo cliente")
            if it
            else ("Sync paused", "Service monitoring", "Customer profile")
        )
        subtitles = (
            ("Dettagli della richiesta", "Stato del servizio", "Informazioni sul profilo")
            if it
            else ("Request details", "Service status", "Profile information")
        )
        entries = fields(self.case)
        self.text(
            60,
            119,
            ("ASSISTENZA" if it else "SUPPORT")
            + "    /    "
            + ("TKT", "SRV", "ORG")[family]
            + f"-{3104 + self.case.number}",
            14,
            self.accent,
            True,
        )
        self.text(60, 168, headings[family], 34, bold=True)
        self.box(1060, 143, 158, 43, self.tint, 22)
        self.box(1081, 160, 9, 9, self.accent, 5)
        self.text(1104, 164, "In revisione" if it else "In review", 16, self.accent, True)

        if self.case.layout == "rows":
            self.details()
            self.box(60, 219, 748, 409, self.paper, 16, self.line)
            self.text(94, 260, subtitles[family], 21, bold=True)
            for i, entry in enumerate(entries):
                y = 295 + i * 80
                self.box(94, y, 680, 1, self.line)
                self.text(94, y + 39, entry[0], 17, self.muted)
                self.value(310, y + 39, entry)
        elif self.case.layout == "tiles":
            for i, entry in enumerate(entries):
                x, y = 60 + i % 2 * 593, 219 + i // 2 * 218
                self.box(x, y, 566, 193, self.paper, 15, self.line)
                self.box(x + 31, y + 40, 5, 21, self.accent, 2)
                self.text(x + 50, y + 50, entry[0], 18, self.muted, True)
                self.value(x + 31, y + 112, entry)
        else:
            self.box(60, 219, 1160, 409, self.paper, 14, self.line)
            self.box(60, 219, 312, 409, self.tint, 14)
            self.text(90, 270, subtitles[family], 19, self.accent, True)
            for i, entry in enumerate(entries):
                y = 282 + i * 94
                self.text(427, y, entry[0], 17, self.muted)
                self.value(690, y, entry)
                if i < 3:
                    self.box(427, y + 47, 748, 1, self.line)
        self.text(
            63,
            671,
            "Ambiente dimostrativo   /   Dati sintetici"
            if it
            else "Demo workspace   /   Synthetic data",
            14,
            self.muted,
        )

    def save(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        case = self.case
        target = folder / (case.id + (".jpg" if case.compressed else ".png"))
        self.image.save(target, quality=70, compress_level=3)
        info = {
            "id": case.id,
            "file": target.name,
            "split": case.split,
            "family": case.family,
            "layout": case.layout,
            "width": self.image.width,
            "height": self.image.height,
            "theme": case.theme,
            "language": case.language,
            "font_pixels": self.px(case.size),
            "low_contrast": case.faint,
            "labels": self.labels,
        }
        target.with_suffix(".json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--split",
        choices=("example", "calibration", "holdout", "all"),
        help="Generate both corpus splits by default. 'example' and 'all' rewrite the tracked demos.",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "build" / "corpus", help="Root for corpus splits"
    )
    args = parser.parse_args()
    if args.split in ("example", "all"):
        for case in DEMOS:
            Screen(case).save(ROOT / "examples")
    for case in cases():
        if args.split in (None, case.split, "all"):
            Screen(case).save(args.output / case.split)


if __name__ == "__main__":
    main()
