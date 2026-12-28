# Contributing to MaskGrove

Keep each change small and explain the user-visible effect, test evidence and remaining limits. Use English for project files. Keep Italian and English labels in sync. Cover new review states with keyboard, focus and accessible-name checks.

1. Follow [the build guide](README.md) to create the native helper and run the test suite.
2. Use generated fixtures only. Avoid real screenshots, OCR output, machine paths, identifiers and saved user documents in reports and commits.
3. For an export change, compare the result against the intended source pixels with a separate decoder. Include border pixels, overlaps, metadata and write failures.
4. For a matcher change, record calibration results before using an independent test sample. Once an evaluation guides a change, keep it as a regression check.
5. For a dependency change, record the version, reason, transitive runtime contents, license review and measured effect on local installation. Avoid runtime downloads.
6. Run [the package checks](docs/testing.md) when a change affects recognition, bundles, file handling or private data.

Review both the diff and the staged file list. Never upload user data to CI. Do not publish a release or send a build to external testers as part of a routine change.
