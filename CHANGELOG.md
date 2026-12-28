# Changes

## 0.1.0 development build 4 · Optional Chrome prototype

- Choose **Open in MaskGrove** or press **⌘⇧Y** to send the visible part of one web tab to the Mac editor. The app opens if needed and starts local recognition.
- Keep the current document and confirmed preview if you cancel or the native connection drops during the replacement prompt. Accepting a new capture starts a fresh review.
- Use a separate Chrome profile with sync disabled. The extension requests only `activeTab` and `nativeMessaging`. MaskGrove transfers the PNG in memory and returns only a status.
- Follow the [setup and removal guide](browser/README.md) and [Mac test procedure](docs/testing.md#build-4-chrome-prototype). The default build remains build 3. The prototype is available as source for local testing.

## 0.1.0 development build 3 · Local testing

- Switch between **English** and **Italiano** using the full language names. The interface follows the first supported system language until you choose one.
- Open any of the three offline exercises with English captions inside the screenshot. Switching languages preserves the current document. Reopen an exercise to change the sample image.
- Localize the interruption message and show a warning when a category includes a match that still needs review.
- Check the language of accessible controls in AppKit and verify both sets of sample exports pixel by pixel.

## 0.1.0 development build 2 · Source preview

- Choose a light ticket, a dark ticket or the identical IP and version exercise from a bilingual picker. The original one-click light ticket remains available.
- Open the sample chooser from the editor with ⌘ Shift O. Cancel without losing the current document or confirmed preview.
- Check all three PNGs in the built app and exercise the bundled copies during offline QA.
- Verify the chooser with VoiceOver captions and full-screen macOS zoom at 2× in both interface languages. See the [test results](docs/testing.md#build-2-sample-chooser).

## 0.1.0 development build 1 · Local only

- Open or drop a static PNG or JPEG. Review Italian and English screenshots using the system Vision framework on Apple Silicon.
- Inspect individual email and IPv4 suggestions, decide on ambiguous versions and add manual rectangles.
- Zoom, pan, resize, undo and redo with mouse or keyboard. Switch language without leaving the document.
- Confirm a decoded, pixel-checked preview before saving a new, opaque PNG. The editor rereads the destination.
- Use the synthetic sample and the included test procedures. Experimental categories remain separate.
