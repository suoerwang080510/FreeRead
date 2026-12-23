# FreeRead V1.2.3 validation report

## Scope
This report covers source-level validation of the new V1.2.3 task manager, document extraction helpers, API routes, and front-end JavaScript. It does not claim that a Windows EXE or installer has been built or executed.

## Checks completed in the current development environment
- Python syntax compilation: passed for all Python source files.
- Front-end JavaScript syntax check with Node.js: passed.
- GitHub Actions workflow YAML parsing: passed.
- Unit/API tests: 12 tests passed; 1 existing real-model test was skipped because the uploaded source archive does not contain generated model assets. The Windows workflow downloads and verifies the pinned model before running tests.
- New tests cover TXT/DOCX extraction, chunk sizing, persistent task completion, automatic chunk saving, manual retry after failure, and the task-creation API.

## Not yet verified
- Downloading and validating the pinned Argos CTranslate2 model on GitHub Actions.
- Windows x64 PyInstaller frozen executable.
- Inno Setup installer compilation and installation.
- Actual long-PDF translation with the packaged model.
- Resume after forcibly terminating the Windows process.

## Known limitations
- Scanned PDFs require OCR, which is not included.
- PDF extraction may reorder content in complex two-column layouts, tables, equations, and figures.
- Upload size remains limited to 30 MB.
- Translation runs sequentially to limit CPU and memory pressure.
- A translation unit is saved atomically after completion; an interruption during the currently running unit causes that unit to be retried after restart.

## Windows SQLite cleanup fix (follow-up)

- `app.db()` now explicitly closes every SQLite connection. The native
  `sqlite3.Connection` context manager only commits/rolls back; it does not close
  the connection, which could leave `freeread.sqlite3` locked on Windows.
- `TaskManager.close()` now signals the worker and joins it before shutdown
  continues, allowing the worker to release its SQLite connection.
- Local verification after this fix: `python -m unittest discover -s tests -v`
  passed 13 tests; 1 real-model test was skipped because the prepared model is
  not present in this source-only environment.
- Windows GitHub Actions / installed EXE have not yet been rerun and are not
  claimed as verified.
