"""One PNG per connection from the bundled native messaging host on macOS."""

import ctypes
import fcntl
import os
import socket
import stat
from contextlib import suppress
from pathlib import Path

from PySide6.QtCore import QSocketNotifier, QTimer

# Chrome's 64 MiB request includes a JSON envelope and Base64 encoding.
MAX_PAYLOAD = ((64 * 1024 * 1024 - len(b'{"v":1,"png":""}')) // 4) * 3
READ = QSocketNotifier.Type.Read


def peer_is_host(client, host):
    """Look up the kernel's peer PID instead of accepting a claimed path."""
    try:
        pid = client.getsockopt(0, 0x002)  # SOL_LOCAL, LOCAL_PEERPID
        if pid <= 0:
            return False
        path = ctypes.create_string_buffer(4096)
        lib = ctypes.CDLL("/usr/lib/libproc.dylib")
        if lib.proc_pidpath(pid, path, len(path)) <= 0:
            return False
        return Path(os.fsdecode(path.value)).resolve(strict=True) == host
    except OSError:
        return False


def bind_listener(path):
    directory = path.parent
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError
    # The per-executable lock is already held, so only a crash can leave a socket.
    try:
        info = path.lstat()
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
            raise PermissionError
        path.unlink()
    listener = socket.socket(socket.AF_UNIX)
    try:
        listener.bind(str(path))
        path.chmod(0o600)
        listener.setblocking(False)
        listener.listen(2)
        return listener
    except OSError:
        listener.close()
        raise


def reply(client, status):
    with client, suppress(OSError):
        client.sendall(status.encode("ascii") + b"\n")


class Bridge:
    """Bounded, nonblocking reads on the Qt event loop, including during dialogs."""

    def __init__(self, executable, receive, directory=None):
        self.receive = receive
        self.host = executable.parents[1] / "Frameworks/maskgrove-chrome"
        directory = directory or Path(f"/tmp/maskgrove-chrome-{os.getuid()}")
        self.lock = executable.open("rb")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.path = directory / f"{os.fstat(self.lock.fileno()).st_ino}.sock"
            self.listener = bind_listener(self.path)
            self.inode = self.path.lstat().st_ino
        except OSError:
            self.lock.close()
            raise
        self.client = None
        self.acceptor = QSocketNotifier(self.listener.fileno(), READ)
        self.acceptor.activated.connect(self.accept)
        self.timer = QTimer(singleShot=True, interval=12000)
        self.timer.timeout.connect(self.timeout)

    def accept(self):
        try:
            client, _ = self.listener.accept()
        except OSError:
            return
        client.setblocking(False)
        if not peer_is_host(client, self.host):
            client.close()
            return
        if self.client is not None:
            reply(client, "busy")
            return
        self.client = client
        self.buffer = bytearray()
        self.length = None
        self.reader = QSocketNotifier(client.fileno(), READ)
        self.reader.activated.connect(self.read)
        self.timer.start()

    def connected(self):
        try:
            self.client.recv(1, socket.MSG_PEEK)
        except BlockingIOError:
            return True
        except OSError:
            pass
        # Both a disconnect and bytes following the one frame are invalid.
        return False

    def read(self):
        remaining = (self.length or 4) - len(self.buffer)
        try:
            chunk = self.client.recv(min(remaining, 256 * 1024))
        except BlockingIOError:
            return
        except OSError:
            chunk = b""
        if not chunk:
            self.finish("invalid")
            return
        self.buffer.extend(chunk)
        if len(chunk) < remaining:
            return
        if self.length is None:
            self.length = int.from_bytes(self.buffer, "big")
            self.buffer.clear()
            if not self.length or self.length > MAX_PAYLOAD:
                self.finish("too_large" if self.length else "invalid")
            return
        # A discard prompt runs a nested Qt loop. Keep this connection reserved.
        self.reader.setEnabled(False)
        self.timer.stop()
        status = "unavailable"
        try:
            if self.connected():
                data = bytes(self.buffer)
                self.buffer.clear()
                status = self.receive(data, self.connected)
        finally:
            self.finish(status)

    def timeout(self):
        if self.client is not None:
            self.finish("invalid")

    def finish(self, status):
        self.timer.stop()
        self.reader.setEnabled(False)
        self.reader.deleteLater()
        self.buffer.clear()
        reply(self.client, status)
        self.client = None

    def close(self):
        self.acceptor.setEnabled(False)
        if self.client is not None:
            self.finish("unavailable")
        self.listener.close()
        with suppress(OSError):
            if self.path.lstat().st_ino == self.inode:
                self.path.unlink()
        self.lock.close()
