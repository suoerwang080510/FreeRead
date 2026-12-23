# Third-party components and model attribution
FreeRead uses CTranslate2 4.6.0 (MIT), SentencePiece 0.2.0 (Apache-2.0), and the Argos English→Chinese 1.9 model archive. No Argos runtime, Stanza, PyTorch, legacy .pt files or unsafe pickle loads are required.

Official model index: https://github.com/argosopentech/argospm-index
Pinned archive: https://argos-net.com/v1/translate-en_zh-1_9.argosmodel
SHA256 (calculated from inspected HTTPS download, not a signed upstream checksum):
433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab

The archive README attributes the original OPUS-MT model to Jörg Tiedemann and Santhosh Thottingal, “OPUS-MT — Building open translation services for the World”, EAMT 2020, Lisbon, Portugal, and states that the original model is CC BY 4.0. License link: https://creativecommons.org/licenses/by/4.0/
The original model README and metadata accompany the installer inside _internal/assets/models. FreeRead changes the packaging and sentence splitting, not model weights; it omits the Stanza files.
The archive's wording specifies the original model license; verify terms for the derived Argos package before broad public redistribution.
Dependency versions and available license/notice files are staged into third_party. Microsoft app-local Visual C++ runtime files are from the build runner Visual Studio redist directory; redistribute only under applicable Microsoft redistributable terms. The inventory is not a substitute for an independent release license review.

Official documentation:
- https://opennmt.net/CTranslate2/installation
- https://argos-translate.readthedocs.io/en/latest/source/argostranslate.html
