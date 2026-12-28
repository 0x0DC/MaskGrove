# MaskGrove roadmap

The [source preview](README.md) runs locally on Apple Silicon. There is no prebuilt download. The milestones below describe what to verify before distributing the app.

## In local testing

- **Build 1** is the baseline for a usability exercise. Review a single PNG or JPEG, resolve email and IPv4 suggestions, add manual covers and save a verified flattened PNG.
- **Build 2** adds three offline examples to the start screen and editor. The [IP or version exercise](https://orbitadc.it/diario/maskgrove/) shows why two identical strings may need different decisions.
- **Build 3** adds fully English screenshots for all three examples. The [language control](README.md#choose-your-language) switches the interface without replacing an open image.
- **Build 4** is an [optional Chrome prototype](browser/README.md). A click opens the visible part of the active web tab in the Mac editor. The [Mac test](docs/testing.md#build-4-chrome-prototype) covered launch, document replacement, cancellation and PNG export. Before considering distribution, test setup and removal on a clean account, review permissions and signing, and check accessibility of the complete browser workflow.

## Before a Mac beta

1. Observe five people using the same baseline build with a fictional ticket. At least four should hide the three sensitive fields without assistance, preserve the visible version, create a verified copy and leave the original intact. Investigate every technical failure.
2. Use the observations to refine the workflow. Repeat the exercise on a fixed revision if the target is missed.
3. Check installation from a separate macOS account. Review bundled licenses and notices, signing, notarization, accessibility, offline recognition and export integrity on the candidate package.

## Before a public download

Reproduce the build and tests from a clean checkout. Address beta feedback, repeat the package checks after changes, and verify that the downloaded artifact matches the approved build.

## Research

Repeated values, phone numbers, paths and labeled credentials still miss examples or produce unwanted matches. These experiments remain outside the editor. Windows and Linux require separate testing on those systems.
