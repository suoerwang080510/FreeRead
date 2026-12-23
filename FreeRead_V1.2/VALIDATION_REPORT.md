# FreeRead V1.2.1 validation report

## Repository inspected
Repository: https://github.com/suoerwang080510/FreeRead, default branch main.
Read live workflow .github/workflows/windows-v1.2.yml (blob 79cb10f298a2ef1c5d5c67aaa815490111d8e5c2) and 9 core V1.2 files; all 9 source blob SHA values equalled the supplied V1.2 source ZIP. The workflow was different: it attempted a direct Stanza trainer patch to disable weights-only loading.
No repository write was performed, and V1.1 was not changed.

## Fix rationale
Old dependency chain: argostranslate → Stanza/PyTorch sentence detection → legacy checkpoint deserialization. An explicit weights_only=True is not reliably overridden by environment defaults. Disabling weights-only on unverified pickle files would add execution risk. The replacement loads the same official Argos en→zh 1.9 CTranslate2 model and SentencePiece tokenizer directly, with local sentence splitting and bounded token groups. No old .pt files are extracted. All six packaged assets are checked against a build-time manifest. The archived upstream model source is pinned by SHA256. The hash was measured from the downloaded file, not independently signed by the publisher.

## Actual results (Linux x86-64, Python 3.12)
- Official model at pinned URL downloaded successfully using curl, SHA256 matched exactly. Archive was 70,743,021 bytes. The archive contains an unused Stanza ewt.pt (excluded), the CTranslate2 model and tokenizer, and attribution. The model config specifies simplified Chinese source BOS tag.
- Isolated venv installed the pinned direct requirements, pip check passed. Python 3.11 Windows x64 wheels for CTranslate2 4.6.0 and SentencePiece 0.2.0 were separately downloaded, not executed.
- Seven tests passed: paragraph splitting, chunk cap, missing model behavior, glossary substitution/rollback, protected API/Word extraction and export, real translation.
- Actual model tested with Python socket connect/connect_ex/create_connection/DNS blocked. Three real Chinese translations passed; one case had a glossary preservation warning and fell back to ordinary translation.
- PyInstaller Linux onedir build with corresponding collection options passed. The final Linux frozen executable --self-test passed, including in-process API translation.
- Actual Linux frozen local HTTP service auto-loaded model, returned Chinese for an authorized translation request and exited successfully using authenticated quit API.
- YAML parsed with expected workflow steps; JS syntax checked for frontend and extension. Browser GUI and extension GUI not tested.
- No Windows executable or installer was executed here. Win x64 packaging, app-local VC runtime behavior and clean-machine installation are pending GitHub Actions. The workflow tests source, frozen exe, installed exe, actual local HTTP API before providing an installer artifact. GitHub Windows runner validation is not a clean consumer-PC offline test.

## Actual output
| Input | Actual output |
|---|---|
| This is an offline translation test. | 这是离线翻译测试 |
| Urban flooding threatens public safety. | 城市洪水威胁到公共安全。 |
| The study evaluates flood risk and urban resilience in Beijing. | 该研究评价了北京的洪水风险和城市抗洪能力. |
| The city is preparing for extreme rainfall. | 该市正在准备极端降雨. |

The third sentence triggered the glossary fallback warning. These examples prove actual inference, not a benchmark of paper translation quality. The model sometimes drops punctuation or translates technical terms too literally; review important papers. No signed Windows installer, no public release, no guaranteed redistribution rights for the derived package yet.

## Windows installer note
The installer maintains the existing application ID and default directory, so installing on a PC that already has FreeRead normally upgrades/replaces the previous installed application. The V1.1 GitHub folder is not touched. User history data is stored separately. Quit old FreeRead first. The unsigned installer may show Windows publisher warnings.
