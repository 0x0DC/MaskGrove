# Independent confirmation sample

The initial held-out sample exposed a context error. After using it to guide a fix,
keep it as a regression suite. Record its original outcome and subsequent regression
runs separately from this confirmation run.

## Before the evaluation

Generate the new sample once from the source checkout using the development environment.

```sh
python -m tools.confirmation
python -m pytest -q tests/test_confirmation.py
```

The generator stages the files under `build/confirmation/` and refuses to replace an
existing `holdout/` directory. The structural tests regenerate a separate temporary
copy. They check the split, independent templates and targets, annotation geometry and
the distribution of difficulty factors. They run no OCR.

Keep the sample out of tuning and routine application tests. Record the package
revision, system, OCR engine and rules before evaluation. The separation is procedural.
The generator remains inspectable and the fixtures are synthetic. Cross-platform font
differences can change rasterization. Keep each image paired with its own annotations.

## Evaluate once

Archive the earlier aggregate report before running the instrumented build. Pass
`build/confirmation` as the corpus root and select the held-out phase alone. The runner
writes `build/acceptance.json`. Use the same scoring, review actions and pixel checks
as for the earlier sample. See the [annotation protocol](corpus.md).

Report the aggregate results separately, including failures and skipped checks. Preserve
the original scores if a later fix is needed. Once this sample informs a change, include
it in regression testing and reserve another independent sample for confirmation.
