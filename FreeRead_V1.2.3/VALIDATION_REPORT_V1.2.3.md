# V1.2.3 validation report

- Python unit/API tests: 15 passed, 1 skipped.
- The skipped test requires the bundled offline model, which is not present in this source-only workspace.
- Frontend JavaScript syntax: `node --check` passed.
- GitHub Actions workflow YAML: parsed successfully.
- The length-limit regression test verifies that an oversized task chunk is split and processing continues.
- The output-cap regression test verifies recursive splitting of source tokens when simulated decoder output reaches the model cap.
- Not verified here: real-model translation quality, Windows packaging, installer execution, and runtime behavior on a Windows machine. Those must be verified by the GitHub Actions workflow and user-side smoke test.
