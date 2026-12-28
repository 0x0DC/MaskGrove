"""PL-19. Exercise the instrumented Mac app with synthetic data only."""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import resource
import signal
import socket
import struct
import subprocess as sp
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dist/MaskGrove.app/Contents/MacOS/MaskGrove"
PROFILE = """
(version 1)
(allow default)
(deny file-write*
    (require-all (require-not (subpath (param "ROOT")))
                 (require-not (literal "/dev/null"))))
"""
TOKENS = (
    "marta@example.com",
    "@example.com",
    "192.0.2.42",
    "10.1.2.3",
    "cli-042",
    *(
        f"{name}{suffix}.png"
        for name in ("ticket-light", "ticket-dark", "build-vs-ip")
        for suffix in ("", "-en")
    ),
)
MARKERS = tuple(
    token.encode(encoding) for token in TOKENS for encoding in ("ascii", "utf-16-le", "utf-16-be")
)


class CheckError(Exception):
    """Only fixed diagnostics are safe to print."""


def marked(data: bytes) -> bool:
    data = data.lower()
    return any(marker in data for marker in MARKERS)


def inspect_files(root: Path) -> dict:
    """Fail closed on unknown files, even if they only contain compressed data."""
    models = prefs = unknown = markers = 0
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        markers += marked(os.fsencode(relative))
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            unknown += 1
        elif path.is_file():
            if path.stat().st_size > 16 * 1024**2:
                unknown += 1
                continue
            data = path.read_bytes()
            markers += marked(data)
            if relative.parts[:4] == (
                "Library",
                "Caches",
                "maskgrove-vision",
                "com.apple.e5rt.e5bundlecache",
            ) and path.suffix in {".anehash", ".e5"}:
                models += 1
            elif (
                relative.as_posix() == "Library/Preferences/com.maskgrove.MaskGrove.plist"
                and plistlib.loads(data) in ({"language": "it"}, {"language": "en"})
            ):
                prefs += 1
            else:
                unknown += 1
    return {
        "model_files": models,
        "preferences": prefs,
        "unknown_files": unknown,
        "file_markers": markers,
    }


def run(*args, codes=(0,)):
    result = sp.run(args, capture_output=True, timeout=15, check=False)
    if result.returncode not in codes or result.stderr:
        raise CheckError(f"{Path(args[0]).name} unavailable")
    return result.stdout


def group(pid):
    # A new session gives each run its own group. Never list all system processes.
    rows = run("/bin/ps", "-g", str(pid), "-o", "pid=,comm=", codes=(0, 1))
    return {int(row.split()[0]): row.endswith(b"/maskgrove-vision") for row in rows.splitlines()}


def sample(pid, members):
    # -P omits endpoints. -n disables name resolution. No packet data is captured.
    pids = [flag for member in members for flag in ("-p", str(member))]
    rows = run(
        "/usr/bin/nettop", "-P", "-n", "-x", *pids, "-L", "1", "-J", "bytes_in,bytes_out"
    ).splitlines()
    if not rows or rows[0] != b",bytes_in,bytes_out,":
        raise CheckError("unrecognized nettop output")
    active = False
    for row in rows[1:]:
        process, received, sent, _ = row.split(b",")
        if int(process.rsplit(b".", 1)[1]) not in members:
            raise CheckError("unexpected process")
        active |= int(received) + int(sent) > 0
    sockets = run("/usr/sbin/lsof", "-nP", "-a", "-g", str(pid), "-i", "-Ft", codes=(0, 1))
    return active, bool(sockets)


def logs(start, pids):
    # Inspect only the test PIDs and matching sandbox denial messages.
    processes = " OR ".join(f"processIdentifier == {pid}" for pid in pids)
    matches = " OR ".join(f'eventMessage CONTAINS "({pid})"' for pid in pids)
    reports = f'((process == "sandboxd" OR process == "kernel") AND ({matches}) AND eventMessage CONTAINS "deny")'
    time.sleep(0.25)
    content = run(
        "/usr/bin/log",
        "show",
        "--start",
        f"@{start}",
        "--style",
        "ndjson",
        "--no-pager",
        "--info",
        "--debug",
        "--predicate",
        f"{processes} OR {reports}",
    )
    entries = [json.loads(row) for row in content.splitlines()]
    if len(entries) < 2 or not entries[-1].get("finished"):
        raise CheckError("empty or incomplete log query")
    denials = [
        event["eventMessage"]
        for event in entries
        if "deny" in event.get("eventMessage", "") and "network-" in event["eventMessage"]
    ]
    # macOS also calls the local AF_UNIX syslog socket "network-outbound".
    # Keep it blocked. Report that specific path separately from IP activity.
    local = sum(line.endswith("network-outbound /private/var/run/syslog") for line in denials)
    return {
        "log_rows": len(entries) - 1,
        "log_markers": marked(content),
        "syslog_denials": local,
        "network_denial": len(denials) != local,
    }


def launch(root: Path, offline: bool, command, payload=None):
    temporary = root / "tmp"
    temporary.mkdir(exist_ok=True)
    env = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(root),
        "CFFIXED_USER_HOME": str(root),
        "TMPDIR": f"{temporary}/",
        "LANG": "en_US.UTF-8",
    }
    profile = PROFILE + ("(deny network*)" if offline else "")
    start = int(time.time())
    proc = sp.Popen(
        ["/usr/bin/sandbox-exec", "-D", f"ROOT={root}", "-p", profile, *command],
        env=env,
        cwd=root,
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        stderr=sp.PIPE,
        start_new_session=True,
    )
    pids = {proc.pid}
    vision = traffic = sockets = False
    samples = child_samples = 0
    deadline = time.monotonic() + 85
    with ThreadPoolExecutor(1) as pool:
        pipes = pool.submit(proc.communicate, payload)
        try:
            while members := group(proc.pid):
                if time.monotonic() > deadline:
                    raise CheckError("process group timeout")
                pids.update(members)
                vision |= any(members.values())
                active, opened = sample(proc.pid, members)
                traffic |= active
                sockets |= opened
                samples += 1
                child_samples += any(member != proc.pid for member in members)
            out, err = pipes.result(timeout=3)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            raise
    result = {
        "exit": proc.returncode,
        "samples": samples,
        "child_samples": child_samples,
        "vision": vision,
        "ip_socket": sockets,
        "transferred": traffic,
    }
    return result, out, err, start, pids


def controls():
    """Prove inheritance of the sandbox and visibility of a child on loopback."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        for offline in (True, False):
            probe = f"""
import errno, socket, time
s = socket.socket()
result = s.connect_ex({listener.getsockname()!r})
if {offline}:
    raise SystemExit(0 if result in (errno.EACCES, errno.EPERM) else 1)
s.sendall(b"test")
time.sleep(0.5)
"""
            wrapper = f"""
import subprocess, sys
sys.exit(subprocess.call([sys.executable, "-IS", "-c", {probe!r}]))
"""
            with TemporaryDirectory() as tmp:
                result, _, err, *_ = launch(
                    Path(tmp).resolve(), offline, [sys.executable, "-IS", "-c", wrapper]
                )
            if (
                result["exit"]
                or err
                or (
                    not offline
                    and not (
                        result["ip_socket"] and result["transferred"] and result["child_samples"]
                    )
                )
            ):
                raise CheckError("network controls failed")
    if not marked(b"CLI-042") or not marked("MARTA@example.com".encode("utf-16-le")):
        raise CheckError("marker controls failed")


def exercise(root, case, offline):
    standalone = case == "worker"
    payload = None
    if standalone:
        from PIL import Image

        image = Image.open(ROOT / "examples/ticket-light.png").convert("RGBX")
        payload = struct.pack("<II", *image.size) + image.tobytes()
        command = [ROOT / "build/maskgrove-vision"]
    else:
        command = [APP, "--qa-smoke", "ok" if case == "reopen" else case]
    result, out, err, start, pids = launch(root, offline, command, payload)
    result.update(logs(start, pids))
    result.update(inspect_files(root))
    result.update(mode="deny" if offline else "observe", case=case, stderr_bytes=len(err))
    if standalone:
        # Only the OCR worker's private result pipe should contain recognized text.
        result["recognized"] = b"marta@example.com" in out.lower()
        out = b""
    result.update(stdout_bytes=len(out), console_markers=marked(out + err))
    passed = (
        result["exit"] == (73 if case == "crash" else 0)
        and result["samples"] > 0
        and (case in {"cancel", "error"} or result["vision"])
        and result.get("recognized", True)
        and not any(
            result[k]
            for k in (
                "ip_socket",
                "transferred",
                "network_denial",
                "log_markers",
                "console_markers",
                "file_markers",
                "unknown_files",
                "stdout_bytes",
                "stderr_bytes",
            )
        )
    )
    print(json.dumps({**result, "passed": passed}), flush=True)
    return passed


def suite(offline):
    results = []
    for case in ("ok", "cancel", "error", "crash"):
        with TemporaryDirectory(prefix="mg-privacy-") as tmp:
            root = Path(tmp).resolve()
            results.append(exercise(root, case, offline))
            if case == "crash":
                results.append(exercise(root, "reopen", offline))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--self-test", action="store_true", help="controls and standalone Vision only"
    )
    args = parser.parse_args()
    if sys.platform != "darwin" or os.geteuid() == 0:
        parser.error("Use a standard user on macOS")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if not args.self_test and not APP.is_file():
        parser.error("Build the instrumented app first")
    controls()
    print(json.dumps({"loopback_controls": True}), flush=True)
    if args.self_test:
        with TemporaryDirectory(prefix="mg-privacy-") as tmp:
            return int(not exercise(Path(tmp).resolve(), "worker", True))
    results = suite(True)
    if not run("/usr/sbin/scutil", "-r", "192.0.2.1").startswith(b"Reachable"):
        raise CheckError("no route for the observed run")
    results.extend(suite(False))
    return int(not all(results))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CheckError as exc:
        print(json.dumps({"incomplete": str(exc)}), file=sys.stderr)
        sys.exit(2)
    except (OSError, ValueError, plistlib.InvalidFileException, sp.TimeoutExpired) as exc:
        # Paths, logs, network details and child output stay local and in memory.
        print(json.dumps({"incomplete": type(exc).__name__}), file=sys.stderr)
        sys.exit(2)
