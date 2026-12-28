# Local privacy checks on macOS

Use the instrumented build in `dist/MaskGrove.app` and the development environment. The checks use the bundled synthetic light ticket. Run from the repository root as the logged-in user in a graphical Mac session.

```sh
.venv/bin/python tools/privacy_check.py --self-test
.venv/bin/python tools/privacy_check.py
```

The optional self-test uses `build/maskgrove-vision` directly and feeds the RGBX image over a pipe. It checks for the sample address in the private OCR response. Neither command needs elevated privileges, a proxy, packet capture or a change to system networking.

## Test procedure

1. Calibrate on loopback. A disposable child process must get a permission error when connecting to the test listener with networking denied. A second child sends four bytes to the same local listener with networking available. Both the IP socket and transferred bytes must be detected.
2. Launch the app executable directly in a fresh process group. Set only the system path, locale, `HOME`, `CFFIXED_USER_HOME` and `TMPDIR`. Give each case a new temporary home and working directory. Apply a per-process `sandbox-exec` profile that restricts file writes to this home and the null device. Deny networking for the first series.
3. Exercise the app through `--qa-smoke`. The app builds and checks the preview in memory without saving an export. Each process group has an 85-second timeout.

| Case | Expected behavior | Exit code |
| --- | --- | --- |
| `ok` | Analyze the ticket, add a manual rectangle, confirm the preview | 0 |
| `cancel` | Cancel analysis immediately, enter manual review, confirm the preview | 0 |
| `error` | Simulate a missing worker and complete manual review | 0 |
| `crash` | Analyze and confirm, then terminate abruptly with `os._exit(73)` | 73 |
| `reopen` | Repeat `ok` with the home left by the preceding abrupt exit | 0 |

4. Check route availability with `scutil -r` and repeat the same cases with the network restriction removed. The route query uses a numeric documentation address. It makes no request to a remote test server.

## What counts as a finding

- The runner samples process group membership with `ps`, per-PID byte counters with `nettop` and IP sockets for the whole group with `lsof`. Any observed IP socket, data transfer or network denial fails the case. macOS also reports a local UNIX socket at `/private/var/run/syslog` as `network-outbound`. That socket stays blocked in the deny series. The runner reports this exact destination separately under `syslog_denials`.
- A full analysis requires a sample of the Vision executable. Immediate cancellation may finish before a worker appears. The missing-worker case deliberately has no OCR executable.
- The runner checks standard streams, accessible unified logs for the observed PIDs and matching sandbox reports. App stdout and stderr must be empty. It searches for the synthetic email, domain, IP, client code and example filenames in ASCII and UTF-16, including file names and contents under the temporary home.
- Unrecognized files, symlinks, oversized files and marker matches fail the check. The only allowed files are Vision model artifacts with the observed E5 cache path and suffixes, and a MaskGrove preference file containing only the selected language. The temporary home is deleted after inspection and any scheduled reopening.
- Output contains aggregate JSON records. Exit code 0 means the selected checks passed, 1 indicates a failed case and 2 indicates incomplete coverage or an unavailable tool. Treat incomplete checks as unresolved.

## Local QA observation

On 28 December 2026 the instrumented build passed all ten runs on macOS 27.3 arm64. Both loopback controls passed. The counts below are one run of the procedure and vary with scheduling.

| Series | Group samples | Samples with a child | Log entries | Local syslog denials |
| --- | ---: | ---: | ---: | ---: |
| Network denied | 353 | 256 | 2,169 | 4 |
| Network available | 348 | 255 | 2,225 | 0 |

No sampled IP socket, transfer, unexpected file or marker match appeared. Each profile that completed OCR had six Vision model cache files. The immediate cancellation runs ended before a worker could be sampled. These observations apply to the instrumented local build only.

## Scope of the evidence

A fresh test home still uses the current macOS account and its installed frameworks and models. Network denial applies to the app and its descendants. The operating system stays connected. Sampling can miss very short connections, and separate OS services fall outside the process group. Route availability alone cannot establish internet connectivity.

Log entries may be redacted, delayed or unavailable. Marker scanning covers literal strings and files present at inspection time. It cannot rule out transient files that were already deleted, encoded data inside caches, memory paging, backups or system crash reports. The abrupt exit skips normal cleanup after review. It does not simulate a kernel crash or power failure during a write.

Repeat on the final distribution build using the equivalent interactive workflow in a clean macOS account. Check the first launch with networking disconnected and repeat with independent process-level traffic observation. Record the OS, package revision and any coverage gaps before drawing release conclusions.
