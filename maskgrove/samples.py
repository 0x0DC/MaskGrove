"""Synthetic tickets shared by the editor and the Mac bundle specification."""

import sys
from pathlib import Path

SAMPLES = {
    "ticket-light.png": ("sun", "Ticket chiaro", "Light ticket"),
    "ticket-dark.png": ("moon", "Ticket scuro", "Dark ticket"),
    "build-vs-ip.png": ("compare", "IP o versione?", "IP or version?"),
}
SAMPLE_FILES = tuple(SAMPLES)
ENGLISH_FILES = {name: name.removesuffix(".png") + "-en.png" for name in SAMPLE_FILES}
BUNDLED_FILES = (*SAMPLE_FILES, *ENGLISH_FILES.values())


def sample_path(name: str, language: str = "it") -> Path:
    """Resolve a chooser ID to a bundled image only when opening a new sample."""
    if name not in SAMPLE_FILES:
        raise ValueError("Unknown sample")
    root = (
        Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    )
    return root / "examples" / (ENGLISH_FILES[name] if language == "en" else name)
