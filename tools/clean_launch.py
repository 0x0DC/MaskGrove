"""Install a private QA copy in a disposable home and deny developer resources."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from tools.verify_demo import verify

ROOT = Path(__file__).resolve().parents[1]
PROFILE = """
(version 1)
(allow default)
(deny network*)
(deny file-read*
    (subpath (param "REALHOME"))
    (subpath "/Applications/Xcode.app")
    (subpath "/Library/Developer")
    (subpath "/opt/homebrew")
    (subpath "/usr/local"))
(deny file-write*
    (require-all (require-not (subpath (param "TEMPHOME")))
                 (require-not (literal "/dev/null"))))
"""


def run():
    if sys.platform != "darwin" or os.geteuid() == 0:
        raise SystemExit("Run in a standard Mac user session.")
    with tempfile.TemporaryDirectory(prefix="maskgrove-", dir="/private/tmp") as tmp:
        home = Path(tmp)
        stage = home / "MaskGrove.app"
        subprocess.run(["/usr/bin/ditto", ROOT / "dist/MaskGrove.app", stage], check=True)
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", stage], check=True)
        for directory in ("MG_INPUT_9274", "MG_OUTPUT_5716", "tmp"):
            (home / directory).mkdir()
        source = home / "MG_INPUT_9274" / "ticket-light.png"
        shutil.copyfile(ROOT / "examples/ticket-light.png", source)
        original = source.read_bytes()
        cmd = [
            "/usr/bin/sandbox-exec",
            "-D",
            f"REALHOME={Path.home().resolve()}",
            "-D",
            f"TEMPHOME={home}",
            "-p",
            PROFILE,
            stage / "Contents/MacOS/MaskGrove",
            "--qa-clean",
        ]
        for attempt in (1, 2):
            env = {
                "PATH": "/usr/bin:/bin",
                "HOME": tmp,
                "CFFIXED_USER_HOME": tmp,
                "TMPDIR": f"{tmp}/tmp/",
                "LANG": "it_IT.UTF-8",
                "MG_TEST_START": str(time.monotonic()),
                "MG_TEST_RUN": str(attempt),
            }
            result = subprocess.run(
                cmd, env=env, cwd=home, capture_output=True, timeout=85, check=False
            )
            if result.returncode or result.stdout or result.stderr:
                print(
                    {"exit": result.returncode, "console_bytes": len(result.stdout + result.stderr)}
                )
                return 1
            timing = json.loads((home / f"timing-{attempt}.json").read_text())
            print(json.dumps(timing), flush=True)
            if source.read_bytes() != original:
                return 1
            output = home / "MG_OUTPUT_5716" / f"redacted-{attempt:03}.png"
            verify("ticket-light", output.read_bytes())
        return 0


if __name__ == "__main__":
    sys.exit(run())
