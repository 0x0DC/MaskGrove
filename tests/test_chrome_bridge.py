"""Use temporary UNIX endpoints and no browser or network in the test suite."""

import os
import socket
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tools import chrome_bridge as ipc

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS peer credentials")


@pytest.fixture
def endpoint():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    # Keep paths comfortably below the 104-byte macOS sockaddr_un limit.
    with tempfile.TemporaryDirectory(dir="/tmp") as name:
        binary = Path(name) / "Contents/MacOS/MaskGrove"
        binary.parent.mkdir(parents=True)
        binary.touch()
        yield binary, Path(name) / "ipc"
        app.processEvents()


@pytest.fixture
def bridge(endpoint, monkeypatch):
    executable, directory = endpoint
    server = ipc.Bridge(executable, Mock(return_value="opened"), directory)
    # Exercise kernel PID lookup with our real client executable.
    monkeypatch.setattr(server, "host", Path(sys.executable).resolve())
    try:
        yield server
    finally:
        server.close()
        assert not server.path.exists()


def connect(server):
    client = socket.socket(socket.AF_UNIX)
    client.settimeout(0.5)
    client.connect(str(server.path))
    QTest.qWait(20)
    return client


def test_private_endpoint_and_exclusive_start(bridge, endpoint):
    executable, directory = endpoint
    assert directory.stat().st_mode & 0o777 == 0o700
    assert bridge.path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(BlockingIOError):
        ipc.Bridge(executable, Mock(), directory)
    with connect(bridge) as client:
        for chunk in (b"\x00\x00", b"\x00\x04", b"ab", b"cd"):
            client.sendall(chunk)
            QTest.qWait(25)
        assert client.recv(64) == b"opened\n"
    bridge.receive.assert_called_once_with(b"abcd", bridge.connected)
    assert not bridge.buffer


def test_unexpected_peer_cannot_start_a_message(bridge):
    bridge.host = Path("/not-the-host")
    with connect(bridge) as client:
        assert client.recv(1) == b""
    assert bridge.client is None
    bridge.receive.assert_not_called()


def test_only_one_client_and_disconnect_releases_buffer(bridge):
    with connect(bridge) as first:
        first.sendall(b"\0\0\0\x08abc")
        with connect(bridge) as second:
            assert second.recv(64) == b"busy\n"
        assert bridge.buffer == b"abc"
    QTest.qWait(30)
    assert not bridge.buffer and bridge.client is None
    bridge.receive.assert_not_called()


@pytest.mark.parametrize(
    "frame,status",
    [
        (b"\0\0\0\0", b"invalid"),
        ((ipc.MAX_PAYLOAD + 1).to_bytes(4, "big"), b"too_large"),
        (b"\0\0", b"invalid"),
    ],
)
def test_invalid_or_incomplete(bridge, frame, status):
    bridge.timer.setInterval(60)
    with connect(bridge) as client:
        client.sendall(frame)
        QTest.qWait(100)
        assert client.recv(64) == status + b"\n"
    bridge.receive.assert_not_called()


def test_disconnect_while_confirming(bridge):
    with connect(bridge) as client:

        def confirm(data, connected):
            assert connected()
            client.close()
            assert not connected()
            return "cancelled"

        bridge.receive.side_effect = confirm
        client.sendall(b"\0\0\0\x03png")
        QTest.qWait(60)
        bridge.receive.assert_called_once()
        assert bridge.client is None


def test_reject_unsafe_paths_and_recover_own_stale_socket(endpoint):
    binary, directory = endpoint
    directory.symlink_to(binary.parent)
    with pytest.raises(PermissionError):
        ipc.Bridge(binary, Mock(), directory)
    directory.unlink()
    directory.mkdir()
    directory.chmod(0o755)
    with pytest.raises(PermissionError):
        ipc.Bridge(binary, Mock(), directory)
    directory.chmod(0o700)
    path = directory / f"{binary.stat().st_ino}.sock"
    path.write_text("existing")
    with pytest.raises(PermissionError):
        ipc.Bridge(binary, Mock(), directory)
    assert path.read_text() == "existing"
    path.unlink()
    with socket.socket(socket.AF_UNIX) as stale:
        stale.bind(str(path))
    server = ipc.Bridge(binary, Mock(), directory)
    server.close()
    assert not path.exists()
