"""Exercise the unpackaged Chrome helper without launching MaskGrove."""

import base64
import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "build/maskgrove-chrome"
ORIGIN = "chrome-extension://dgnmjoeplpggokenmkieohkcdmkkdbpb/"
PNG = (ROOT / "examples/ticket-light.png").read_bytes()
ENCODED = base64.b64encode(PNG).decode("ascii")

pytestmark = pytest.mark.skipif(
    sys.platform != "darwin" or not HOST.is_file(), reason="Build the Chrome helper on macOS"
)


def frame(message):
    payload = json.dumps(message).encode()
    return struct.pack("<I", len(payload)) + payload


def check(data, expected, args=(ORIGIN,)):
    # Only use the build product. Running the copy inside a bundle would
    # actually contact the user's app or ask Launch Services to start it.
    assert HOST.resolve().parent == (ROOT / "build").resolve()
    assert HOST.resolve().parent.name == "build"
    result = subprocess.run([HOST, *args], input=data, capture_output=True, timeout=5, check=True)
    assert not result.stderr
    (size,) = struct.unpack("<I", result.stdout[:4])
    assert size == len(result.stdout) - 4
    assert json.loads(result.stdout[4:]) == {"status": expected}


@pytest.mark.parametrize("args", [(), ("other", ORIGIN), (ORIGIN[:-1],), (ORIGIN + "spoof",)])
def test_wrong_origin(args):
    check(frame({"v": 1, "png": ENCODED}), "invalid", args)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x00\x01",
        struct.pack("<I", 0),
        struct.pack("<I", 1024) + b"{}",
        struct.pack("<I", 1) + b"{",
        struct.pack("<I", 2) + b"[]",
    ],
)
def test_invalid_framing(data):
    check(data, "invalid")


def test_declared_size_checked_before_reading_payload():
    check(struct.pack("<I", 64 * 1024 * 1024 + 1), "too_large")


def test_utf16_envelope_rejected():
    message = json.dumps({"v": 1, "png": ENCODED}).encode("utf-16")
    check(struct.pack("<I", len(message)) + message, "invalid")


@pytest.mark.parametrize("version", [True, 1.0, "1", 2, None])
def test_protocol_version(version):
    check(frame({"v": version, "png": ENCODED}), "invalid")


def test_unexpected_fields():
    check(frame({"v": 1, "png": ENCODED, "url": "private"}), "invalid")


@pytest.mark.parametrize(
    "encoded",
    [
        None,
        1,
        "",
        "not base64",
        "data:image/png;base64," + ENCODED,
        ENCODED + "====",
        ENCODED + "\n",
        base64.b64encode(b"not an image").decode(),
        base64.b64encode(PNG[:-1]).decode(),
        base64.b64encode(PNG + b"extra").decode(),
    ],
    ids=["null", "number", "empty", "junk", "url", "padding", "newline", "text", "short", "extra"],
)
def test_invalid_png(encoded):
    check(frame({"v": 1, "png": encoded}), "invalid")


@pytest.mark.parametrize(
    "width,height,expected",
    [(0, 1, "invalid"), (32_769, 1, "too_large"), (5001, 5000, "too_large")],
)
def test_dimension_limits(width, height, expected):
    png = PNG[:16] + struct.pack(">II", width, height) + PNG[24:]
    check(frame({"v": 1, "png": base64.b64encode(png).decode()}), expected)


def test_one_message_only_and_no_launch_outside_bundle():
    first = frame({"v": 1, "png": ENCODED})
    check(first + frame({"v": 2}), "unavailable", (ORIGIN, "--parent-window=0"))


def test_second_capture_cannot_start_another_instance():
    import fcntl

    data = frame({"v": 1, "png": ENCODED})
    with HOST.open("rb") as helper:
        fcntl.flock(helper, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(data, "busy")
    check(data, "unavailable")
