"""Generate the independent PL-21 confirmation sample once, without OCR."""

import argparse
import random
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .corpus import FAMILIES, ROOT, Case, Screen, cases
else:
    from corpus import FAMILIES, ROOT, Case, Screen, cases


def confirmation_cases():
    """Match the original difficulty mix while assigning fresh documents."""
    rng = random.Random(483907)
    profiles = [c for c in cases() if c.split == "holdout"]
    rng.shuffle(profiles)
    numbers = list(range(61, 61 + len(profiles)))
    rng.shuffle(numbers)
    counts = {}
    for index, (profile, number) in enumerate(zip(profiles, numbers, strict=True), 1):
        # Balance each family and occurrence pattern between the new templates.
        group = (profile.family, profile.negative, profile.ambiguous)
        counts[group] = counts.get(group, FAMILIES.index(profile.family)) + 1
        yield replace(
            profile,
            id=f"confirmation-{index:02}",
            number=number,
            layout=("record", "steps")[counts[group] % 2],
        )


def confirmation_fields(case: Case):
    it = case.language != "en"
    n = case.number
    email = f"reports+{n}@example.net" if n % 3 else f"desk.{n}@example.org"
    address = (
        f"10.2.{n}.8"
        if case.ambiguous
        else ("10.8.1.", "203.0.113.", "198.51.100.", "192.0.2.")[n % 4] + str(n)
    )
    rows = [
        ("Email", "email", email, "auto"),
        ("IP", "ipv4", address, "auto"),
        ("Cliente" if it else "Customer", "client", f"AC-{500 + n}", "manual"),
        ("Build", "version", address, "review")
        if case.ambiguous
        else ("Versione" if it else "Version", "version", f"4.{n}.3", "preserve"),
    ]
    if case.negative:
        rows[:3] = [
            ("Servizio" if it else "Service", "context", "Desktop", "preserve"),
            ("Area" if it else "Region", "context", "EU North", "preserve"),
            ("Profilo" if it else "Profile", "context", "Plus", "preserve"),
        ]
    random.Random(n).shuffle(rows)
    return rows


class ConfirmationScreen(Screen):
    """Reuse only the rasterization, palette and annotation primitives."""

    def header(self):
        it = self.case.language == "it"
        self.box(0, 0, 1280, 166, "#112A41")
        for i, height in enumerate([20, 34, 26]):
            self.box(60 + 12 * i, 54 - height, 8, height, "#7FE4D7", 4)
        self.text(111, 38, "Fielddesk", 22, "white", True)
        self.text(264, 38, "Spazio di prova" if it else "Test workspace", 16, "#B8D3E5")
        self.text(1062, 38, "Dati sintetici" if it else "Synthetic data", 15, "#B8D3E5")
        self.box(60, 74, 1160, 1, "#30516D")
        titles = (
            ("Richiesta di verifica", "Servizi attivi", "Dettagli account")
            if it
            else ("Verification request", "Live services", "Account details")
        )
        self.text(60, 118, titles[FAMILIES.index(self.case.family)], 30, "white", True)
        self.text(1080, 118, f"REF-{6720 + self.case.number}", 18, "#7FE4D7", True)

    def content(self):
        it = self.case.language != "en"
        fields = confirmation_fields(self.case)
        if self.case.layout == "record":
            self.box(60, 205, 1160, 214, self.paper, 14, self.line)
            self.text(90, 246, "Riepilogo" if it else "Summary", 20, bold=True)
            self.box(90, 278, 1100, 1, self.line)
            x = 90
            for field in fields:
                self.text(x, 310, field[0], 17, self.muted, True)
                self.value(x, 365, field)
                x += 380 if field[1] == "email" else 240
            self.box(60, 450, 1160, 161, self.paper, 14, self.line)
            self.text(90, 492, "Stato verifica" if it else "Check status", 20, bold=True)
            stages = (
                ("Registrazione", "Convalida", "Conferma")
                if it
                else ("Registration", "Validation", "Confirmation")
            )
            for i, title in enumerate(stages):
                x = 90 + 366 * i
                self.box(x, 531, 350, 6, self.accent if i < 2 else self.line, 3)
                self.text(x, 568, title, 16, self.muted)
        else:
            self.text(80, 212, "Attività" if it else "Activity", 17, self.muted, True)
            self.box(113, 275, 2, 320, self.line)
            for i, field in enumerate(fields):
                y = 282 + i * 102
                self.box(96, y - 18, 36, 36, self.accent, 18)
                self.text(109, y, str(i + 1), 16, self.paper, True)
                self.box(162, y - 39, 1058, 78, self.paper, 12, self.line)
                self.text(195, y, field[0], 18, self.muted, True)
                self.value(423, y, field)
                self.text(1078, y, f"09:{12 + 5 * i}", 15, self.muted)
        self.text(63, 675, "Ambiente di prova" if it else "Testing environment", 15, self.muted)


def generate(root: Path):
    """Publish a complete set in a new directory. Never replace existing fixtures."""
    target = root / "holdout"
    if target.exists() or target.is_symlink():
        raise FileExistsError("Use a fresh destination for the confirmation sample.")
    root.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=root) as temporary:
        staging = Path(temporary) / "holdout"
        for case in confirmation_cases():
            ConfirmationScreen(case).save(staging)
        staging.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "confirmation")
    try:
        generate(parser.parse_args().output)
    except FileExistsError as error:
        parser.error(str(error))
