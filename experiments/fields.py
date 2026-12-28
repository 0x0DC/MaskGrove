"""PL-31. Classify pre-segmented fictional fields. No I/O beyond aggregate counts."""

from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Field:
    value: str
    inline: str = ""
    above: str = ""
    dx: int = 0  # Offset of the caption's left edge relative to the value.
    gap: int = 8  # Vertical whitespace between the caption and the value.


@dataclass(frozen=True, slots=True)
class Group:
    title: str
    positive: bool
    examples: tuple[Field, ...]
    value_damaged: bool = False  # Ground truth only. The rule never sees this.


# The value is what survived a simulated transcription. No filesystem lookup.
PATHS = (
    Group(
        "ordinary",
        True,
        (
            Field("/Users/sketch-a/Desktop/card.png", "File"),
            Field("/home/sketch-b/reports", "Cartella"),
            Field(r"C:\Users\sketch-c\Documents\Notes.txt", "File"),
            Field(r"d:\Users\Sketch Lab\Pictures", "Percorso"),
            Field("/Users/sketch-d/Progetti attivi/Scheda.png"),
            Field("/home/sketch-e"),
        ),
    ),
    Group(
        "caption above",
        True,
        (
            Field("/Users/sketch-f/Library", above="Directory", dx=6),
            Field("/home/sketch-g/Pictures", above="Percorso", gap=16),
            Field(r"C:\Users\sketch-h", above="Folder", dx=-5),
        ),
    ),
    Group(
        "omission in value",
        True,
        (
            Field("/Uers/sketch-i/Documents", "File"),
            Field("home/sketch-j/Desktop", "Path"),
            Field(r"C:\Uers\sketch-k\Pictures", "Percorso"),
            Field("/Users/sketch-/Downloads", "Directory"),
            Field("/home/sketc-m/Desktop", above="Path"),
        ),
        value_damaged=True,
    ),
    Group(
        "shared and system",
        False,
        (
            Field("/Users/Shared/Team"),
            Field(r"C:\Users\Public\Documents"),
            Field(r"C:\Users\Default\Desktop"),
            Field("/home/../opt"),
            Field("/usr/share/icons"),
            Field("/Users/"),
        ),
    ),
    Group(
        "examples",
        False,
        (
            Field("/Users/sketch-a/Desktop/card.png", "Example"),
            Field("/home/sketch-b/reports", "Modello"),
            Field(r"C:\Users\sketch-c\Documents\Notes.txt", above="Example path", dx=5),
            Field("/Users/sketch-d/Progetti attivi/Scheda.png", above="Esempio"),
            Field("/home/sketch-e", above="Example", gap=40),
        ),
    ),
    Group(
        "lookalikes",
        False,
        (
            Field("https://example.invalid/Users/sketch-a"),
            Field("/topics/home/sketch-a"),
            Field("Users/sketch-a", "Navigation"),
            Field("/home/news", "URL"),
            Field("/home/news", above="URL", dx=140),
        ),
    ),
)

# Deliberately ordinary, fictional stationery labels. No working credentials.
CREDENTIALS = (
    Group(
        "ordinary",
        True,
        (
            Field("Paper-17", "Password"),
            Field("Card-09", "Chiave API"),
            Field("Felt-33", "API key:"),
            Field("Quill-04", "Access token"),
            Field("Chalk-61", "Passphrase"),
            Field("Brush-52", "Token di accesso"),
        ),
    ),
    Group(
        "caption above",
        True,
        (
            Field("Paper-17", above="Password", dx=4),
            Field("Card-09", above="Chiave API", gap=15),
            Field("Felt-33", above="API KEY", dx=-7),
            Field("Quill-04", above="Access token", dx=13),
            Field("Brush-52", above="Token di accesso", gap=24),
        ),
    ),
    Group(
        "omission in caption",
        True,
        (
            Field("Paper-17", "Passwrd"),
            Field("Card-09", above="Chave API"),
            Field("Felt-33", "API ke"),
            Field("Quill-04"),
        ),
    ),
    Group(
        "omission in value",
        True,
        (
            Field("Papr-17", "Password"),
            Field("Card-0", above="Chiave API"),
            Field("", "API key"),
        ),
        value_damaged=True,
    ),
    Group(
        "unrelated labels",
        False,
        (
            Field("Paper-17", "Order"),
            Field("Card-09", "Customer ID"),
            Field("Felt-33", "Build"),
            Field("Quill-04", "Codice cliente"),
            Field("Paper-17", "Password policy"),
            Field("Brush-52", "Token count"),
        ),
    ),
    Group(
        "unavailable or status",
        False,
        (
            Field("••••••", "Password"),
            Field("***", "Chiave API"),
            Field("N/A", "API key"),
            Field("Disabled", above="Access token"),
            Field("Scaduto", above="Token di accesso"),
            Field("Required", "Password"),
        ),
    ),
    Group(
        "neighboring field",
        False,
        (
            Field("Paper-17", above="Password", dx=120),
            Field("Card-09", above="Chiave API", gap=60),
            Field("Felt-33", "Build", above="API key"),
            Field("Quill-04", "ID", above="Access token", dx=4),
            Field("Paper-17", above="Password", dx=4),
        ),
    ),
)


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def caption(field, stacked):
    text = field.inline
    if stacked and not text.strip() and abs(field.dx) <= 12 and 0 <= field.gap <= 20:
        text = field.above
    return normalize(text).rstrip(":").strip()


def user_path(value, label):
    if label in {"example", "example path", "esempio", "modello", "url"}:
        return False
    parts = value.replace("\\", "/").split("/")
    if len(parts) < 3:
        return False
    drive, root, account = parts[:3]
    unix = not drive and root in {"home", "users"}
    windows = len(drive) == 2 and drive[0].isalpha() and drive[1] == ":" and root == "users"
    return (unix or windows) and account not in {"", ".", "..", "shared", "public", "default"}


def credential(value, label):
    if label not in {
        "password",
        "passphrase",
        "api key",
        "chiave api",
        "access token",
        "token di accesso",
    }:
        return False
    return value not in {"n/a", "disabled", "scaduto"} and any(c.isalnum() for c in value)


def measure(rule, groups, stacked):
    """Report each group and the field-level confusion matrix."""
    counts = Counter()
    flagged = {}
    for group in groups:
        n = sum(rule(normalize(f.value), caption(f, stacked)) for f in group.examples)
        flagged[group.title] = n
        counts["TP" if group.positive else "FP"] += n
        counts["FN" if group.positive else "TN"] += len(group.examples) - n
        if group.positive and group.value_damaged:
            counts["damaged_tp"] += n
    return counts, flagged


def test_context_precedence_and_alignment():
    assert caption(Field("", "Build", "Password"), True) == "build"
    assert caption(Field("", above="Password", gap=21), True) == ""
    assert caption(Field("", above="Password", dx=13), True) == ""
    assert caption(Field("", above="Password", dx=12, gap=20), True) == "password"
    assert caption(Field("", above="Password"), False) == ""


def test_identical_observations_can_have_different_meanings():
    positives = {f for g in CREDENTIALS if g.positive for f in g.examples}
    negatives = {f for g in CREDENTIALS if not g.positive for f in g.examples}
    assert positives & negatives


def test_reported_confusion_matrices():
    for rule, groups, inline, nearby in (
        (user_path, PATHS, (11, 4, 3, 12, 2), (11, 2, 3, 14, 2)),
        (credential, CREDENTIALS, (7, 1, 11, 16, 1), (11, 2, 7, 15, 2)),
    ):
        for stacked, expected in ((False, inline), (True, nearby)):
            counts, _ = measure(rule, groups, stacked)
            assert tuple(counts[k] for k in ("TP", "FP", "FN", "TN", "damaged_tp")) == expected


def main():
    for name, rule, groups in (
        ("Paths", user_path, PATHS),
        ("Credentials", credential, CREDENTIALS),
    ):
        print(name)
        for stacked in (False, True):
            counts, flagged = measure(rule, groups, stacked)
            print("  With nearby caption" if stacked else "  Inline only")
            for group in groups:
                print(f"    {group.title:<24} {flagged[group.title]}/{len(group.examples)} flagged")
            print(
                "    "
                + "  ".join(
                    f"{key} {counts[key]}" for key in ("TP", "FP", "FN", "TN", "damaged_tp")
                )
            )


if __name__ == "__main__":
    main()
