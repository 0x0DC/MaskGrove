# Testing the Mac package

Use only the synthetic fixtures in this repository. Run from the repository root with the pinned development environment active. Use one Vision test run at a time to keep latency measurements comparable. The app and its recognizer need no remote service.

## Automated checks

```sh
tools/build-mac.sh --qa
QT_QPA_PLATFORM=offscreen python -m pytest -q
QT_QPA_PLATFORM=cocoa python -m pytest -q tests/test_window.py
python -m tools.check_accessibility
python -m tools.corpus
python -m tools.clean_launch
python tools/privacy_check.py
```

The QA build includes a separate test launcher. Both launchers use the same editor, image module and Vision worker. `clean_launch` copies the bundle to a temporary home. It denies network access, reads of the account home and common development directories, and writes outside the temporary home. It drives both selection dialogs and checks the resulting files using Pillow. It also checks for the two synthetic folder markers in Qt dialog settings across two launches. macOS can supply shared preferences and system assets under this profile. A separate new macOS account is still a useful distribution check.

The accessibility probe compiles a test-only Swift library and queries the host application's AppKit accessibility tree in Italian and English. It checks that hidden values stay out of accessible titles, labels, values and help text until requested. It includes a preview at 400% and leaves the system screen reader untouched. Test VoiceOver navigation separately.

See [privacy checks](privacy-check.md) for the second protocol and its limits.

## Demo and performance

```sh
app=dist/MaskGrove.app/Contents/MacOS/MaskGrove
offline() {
    /usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)' "$app" "$1"
}
offline --qa-demo
python tools/verify_demo.py "$(ls -td build/demo-* | head -1)"
offline --qa-speed
cp build/acceptance.json build/speed.json
```

The demo opens each PNG from the app bundle through the same function as the sample chooser. It covers undo, redo, confirmation, cancellation, a simulated full disk, a destination created during selection, existing files and symlinks. The Pillow oracle compares every pixel to the source with independently fixed rectangles. Its rectangle expectations apply to the stated host and Vision revision. Review differences against the annotated source before changing them.

To check the bundle without the checkout, copy the QA app to an empty local directory, create an empty `build` directory there, and run the offline demo from that directory. Use the original checkout to run `tools/verify_demo.py` against the new output folder. Verify the app signature again after the run. The build script checks the exact names and bytes of the six packaged PNGs and their runtime location.

### Language checks for build 3

1. Start with a fresh test profile. Check the initial language, then switch with **English** or **Italiano**. Reopen the app and confirm the choice persists.
2. Select **English** and try the light ticket. Check for **Sync paused** and **Customer ID** inside the image. Repeat with the dark ticket and the IP exercise. Verify the ambiguous build is still marked for review.
3. Switch while a scan is running and after drawing a rectangle. Check the same image and covers remain, and the next scan result uses the current interface language. A previously revealed value should be hidden again.
4. Switch from a confirmed preview. Verify export requires confirmation again. Reopen an exercise to load the other language. Declining to discard edits should keep the existing image.

The speed run measures one first 1080p scan, 100 further 1080p scans cycling through the calibration images, and all six 4K calibration cases. Time runs from opening the input through the UI update. A successful scan with readable text and no matches counts as ready. An error, timeout or unreadable image counts as a failure. Record app and largest child peak RSS separately.

## Regression and independent evaluation

```sh
offline --qa-holdout
cp build/acceptance.json build/regression.json
python -m tools.confirmation
offline --qa-confirm
cp build/acceptance.json build/confirmation.json
```

The original 40 held-out cases became regression tests after guiding a correction. Formerly unseen cases follow [the confirmation procedure](confirmation.md). Generate that set once, freeze the code and only then run its evaluation. Preserve the aggregate reports on each attempt, including failures. Both commands replace `build/acceptance.json`. A status of 1 indicates a failed check and 2 a runner problem.

Each automatic proposal is matched to one annotated location by category and overlap. Report full box coverage and transcription separately. The PNG check accepts automatic suggestions, excludes version reviews and adds the annotated manual rectangle. It checks all covered and preserved fields as well as output integrity. No user behavior can be inferred from this procedure.

## Before sharing

Build the ordinary app again with `tools/build-mac.sh`. Confirm that its archive omits all QA modules. Exercise both languages, both system appearances, keyboard focus, screen magnification, VoiceOver and offline recognition on the intended machines. Inspect the distribution dependencies, notices and signature. Keep the instrumented app local.

## Pre-push checks on the development Mac

Run `tools/check-mac.sh` from the checkout with the pinned environment and Node.js 24 installed. It rebuilds both Swift helpers, runs the extension tests with Node, checks formatting and runs the Python suite. No hosted runner is needed. A contributor can use the script from a local pre-push hook in this checkout. Git does not ship a checkout's installed hooks to other clones.

## Build 4 Chrome prototype

Build with `tools/build-mac.sh --chrome` and use the [separate trial profile](../browser/README.md). Keep the app, scripts and unpacked extension together. The standard build stays independent of Chrome.

1. Serve only synthetic content on a loopback test page. Show the [IP or version ticket](../examples/build-vs-ip.png) at its natural size and put an extra fictional address below the viewport. The web server is a test fixture. The extension and editor communicate through the native host.
2. With the prototype closed, click the toolbar action. Check that the editor opens, shows only the visible page and suggests the email and IP. Exclude the identical version, draw a rectangle over the customer ID and confirm the preview.
3. Open a second ticket with **⌘⇧Y**. Cancel replacement and check that the first preview can still be exported. Repeat with a disconnected host while the prompt is open. Verify the same behavior. Then accept a replacement and check that the same editor window starts a new review.
4. Try an internal Chrome page and a missing host registration. Check the guidance, reconnect and restart. Remove the extension and the trial connection when finished. The removal script keeps browsing data.

### Results on Apple Silicon

On macOS 27.3, the test used Chrome 159.0.8154.113 and Chrome for Testing 159.0.8154.112. Launch, reuse, cancellation and recovery passed. The stable Chrome export was an RGB PNG measuring 2560 × 1596 pixels. A separate Pillow check found only black pixels in the three annotated sensitive regions at twice the source scale. The identical version remained readable. A PNG with an invalid checksum was rejected.

The automated checks passed with 185 Python tests and 7 Node tests. The browser trial used synthetic pages in separate profiles. Installation in another macOS account, VoiceOver and full-screen zoom across the browser workflow are still pending. The build 3 accessibility results below apply to the standalone editor.

## VoiceOver and screen zoom

Use the built-in synthetic ticket in an ordinary local build. Record the initial state of VoiceOver, system zoom, zoom shortcuts and gestures before testing. Avoid personal images, other windows and notifications. Keep the system volume unchanged.

For build 2, check **All samples** at startup and **Samples** in the editor in both languages. Confirm that the three choices are announced in order. Try Tab, Return and Escape, then cancel from a confirmed preview and decline a request to discard unsaved covers. Focus should return to the opener and the preview should remain exportable. Check the IP and version exercise separately from the baseline usability exercise.

1. With VoiceOver enabled, navigate to the sample button and activate it. Confirm that the email and IPv4 controls identify the category and occurrence without disclosing the value.
2. Activate the reveal control. Check that the selected value becomes accessible, that selecting another row hides the earlier value and that the preview exposes neither value.
3. Check preview confirmation and the export button with VoiceOver. Cancel the file picker and verify that focus returns to the export button. Return to editing. Cancel an IPv4 category change and check that focus and the selected state are preserved.
4. Repeat keyboard navigation and both cancellation checks with full-screen macOS zoom at 2×. This is separate from zooming the image inside the editor.
5. Restore the original system controls and verify their state. Record aggregate outcomes only.

The Italian interface passed these checks on build 1, macOS 27.3 on Apple Silicon. The AppKit probe separately covers English and Italian accessible labels. This limited check leaves broader assistive technology and participant testing open.

### Build 2 sample chooser

On macOS 27.3 on Apple Silicon, the ordinary build from `36e0758` passed the following checks with the three bundled tickets.

- **VoiceOver** reported the names and button roles of all three choices in order. The caption panel showed the Italian and English labels as the interface language changed. Escape returned focus to **All samples** in both languages.
- **Full-screen macOS zoom** stayed active at 2.0× through Tab navigation and cancellation in both languages. Return opened the IP and version ticket. Reopening the chooser in the editor and pressing Escape returned focus to **Samples**.

The VoiceOver check used captions with the system audio muted. These checks cover keyboard focus and the announced labels. Participant testing remains open.

### Build 3 language switching and preview

On 28 December 2026 the ordinary Mac app from [`b425e52`](https://github.com/0x0DC/MaskGrove/commit/b425e5226b4a6aa7a13528175d9fcf0056ba4f3c)
passed the checks below on macOS 27.3, Apple Silicon. The test used a temporary
copy with the [same executable](dependencies.md) and network access denied.
The only input was the built-in light ticket. VoiceOver and full-screen macOS
zoom were exercised in separate runs.

- **VoiceOver.** With the Mac already muted, the caption panel showed both
  language button names, the three sample choices in each language, the email
  and IPv4 row numbers, the confirmation checkbox and the export button.
  macOS reported the roles in Italian. The test did not assess pronunciation.
- **Privacy.** The app's accessibility tree hid both values initially. Revealing
  the email exposed only that value. Choosing the IPv4 row hid the email again.
  Neither value appeared in the preview controls.
- **System zoom.** The full-screen zoom flag was on and the system factor
  measured exactly 2.0× at all 27 checkpoints, including language changes,
  Tab navigation, opening the ticket with Return and confirming the preview.
- **Focus and confirmation.** Escape returned focus to the sample opener,
  IPv4 filter or export button as appropriate in both runs. Canceling the
  sample chooser preserved a confirmed preview. Switching languages required
  a new confirmation before export. The file picker was canceled in this test.

VoiceOver, magnification, shortcuts, gestures, app language and audio returned
to their initial settings. The only change across the seven preference domains
checked was the system-maintained display usage history. Repeat these checks on
the distribution candidate. The five-person usability exercise remains separate.
