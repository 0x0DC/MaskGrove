"""Synthetic tickets shared by the editor and the Mac bundle specification."""

import sys
from pathlib import Path

SAMPLES = {
    "ticket-light.png": ("sun", "Ticket chiaro", "Light ticket"),
    "ticket-dark.png": ("moon", "Ticket scuro", "Dark ticket"),
    "build-vs-ip.png": ("compare", "IP o versione?", "IP or version?"),
}
SAMPLE_FILES = tuple(SAMPLES)


def sample_path(name: str) -> Path:
    if name not in SAMPLE_FILES:
        raise ValueError("Unknown sample")
    root = (
        Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    )
    return root / "examples" / name
