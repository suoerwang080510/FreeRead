# FreeRead V1.2

Windows desktop package for offline English-to-Chinese document translation.

## Build
On the Windows GitHub Actions runner, the workflow downloads the official Argos en->zh model, checks its SHA-256 and performs a build-time translation smoke test. The resulting `.argosmodel` archive is bundled into the installer.

## First run
The app imports the bundled model locally. It does not update the Argos index or download model files on the end-user machine.

## Supported input
Text, DOCX, text-based PDF. Scanned PDFs require OCR, which is not included in this build.

## Important release gate
This is a V1.2 development candidate. Before public distribution, validate model and dependency redistribution licenses, perform a clean Windows installation, disconnect the network, initialize the model and translate a sample document.
