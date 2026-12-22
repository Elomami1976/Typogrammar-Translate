# Third-Party Notices

TypoGrammar Translate 1.0.0 is licensed under the MIT License (see `LICENSE`).
It bundles or uses the components below. Full license texts are in the
`licenses/` folder (the Windows installer copies it to the installation folder).

## Components bundled in the Windows build

| Component | Version | License | Use in this app |
|---|---|---|---|
| [Argos Translate](https://github.com/argosopentech/argos-translate) | 1.11.0 | MIT, © 2020 Argos Open Technologies, LLC | `apply_bpe` tokenizer module; model package format and index |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2) | 4.8.5 | MIT, © SYSTRAN, © The OpenNMT Authors | Neural translation inference |
| [SentencePiece](https://github.com/google/sentencepiece) | 0.2.3 | Apache-2.0, © Google LLC | Subword tokenization |
| [SacreMoses](https://github.com/hplt-project/sacremoses) | 0.1.1 | MIT | Tokenization for BPE models |
| [Qt 6](https://www.qt.io/) via [PySide6-Essentials / shiboken6](https://wiki.qt.io/Qt_for_Python) | 6.12.0 | LGPL-3.0-only (also GPL-2.0/3.0, commercial) | User interface |
| [pywin32](https://github.com/mhammond/pywin32) | 312 | PSF-2.0 (plus component licenses) | Windows Speech API (SAPI) access |
| [NumPy](https://numpy.org/) | 2.5.4 | BSD-3-Clause (plus bundled component licenses) | CTranslate2 dependency |
| [PyYAML](https://pyyaml.org/) | 6.0.3 | MIT | CTranslate2 dependency |
| [regex](https://github.com/mrabarnett/mrab-regex) | 2026.11.9 | Apache-2.0 | SacreMoses dependency |
| [click](https://palletsprojects.com/p/click/) | 8.5.1 | BSD-3-Clause | SacreMoses dependency |
| [joblib](https://joblib.readthedocs.io/) | 1.6.0 | BSD-3-Clause | SacreMoses dependency |
| [tqdm](https://github.com/tqdm/tqdm) | 4.70.1 | MPL-2.0 AND MIT | SacreMoses dependency |
| [colorama](https://github.com/tartley/colorama) | 0.4.6 | BSD-3-Clause | click dependency |
| [Python](https://www.python.org/) | 3.12.10 | PSF-2.0 | Runtime |

Per-package license files: `licenses/packages/`. Standard texts:
`licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt`, `licenses/Apache-2.0.txt`,
`licenses/CTranslate2-LICENSE.txt`.

### Qt / PySide6 (LGPL-3.0) obligations

* Qt and PySide6 are used unmodified and are **dynamically linked**: the Qt
  DLLs and PySide6 modules are separate files in the installation folder
  (`_internal\PySide6`) and can be replaced by the user with compatible
  versions.
* The LGPL-3.0 and GPL-3.0 texts are distributed with the application.
* Qt source code is available from <https://download.qt.io/official_releases/qt/>
  and PySide6 source from <https://code.qt.io/cgit/pyside/pyside-setup.git/>
  (tag `v6.12.0`).

## Tools used to build (not redistributed)

PyInstaller (GPL-2.0 with bootloader exception — the exception permits
distributing the generated executable under any license), Inno Setup
(Inno Setup License), pytest / pytest-qt (MIT), Ruff (MIT), Pillow (MIT-CMU, used
only to generate icons).

## Not bundled: Argos Translate optional dependencies

`argostranslate` declares `stanza`, `spacy` and `minisbd` as dependencies.
TypoGrammar Translate installs Argos Translate without them and does not
import or ship them (or PyTorch). See `docs/architecture.md`.

## LibreTranslate

[LibreTranslate](https://github.com/LibreTranslate/LibreTranslate) (AGPL-3.0)
was reviewed as a technical reference only. **No LibreTranslate source code is
included** in this project, so its AGPL obligations do not apply.

## Translation models (downloaded separately by the user)

Models are **not** included in the application or installer. They are
downloaded on request from the Argos Translate package repository
(`argos-net.com`) and verified against SHA-256 checksums pinned in
`src/typogrammar_translate/core/model_registry.py`. Licenses differ per model
and were reviewed from each package's README:

| Direction(s) | Package version | License stated by upstream |
|---|---|---|
| en→fr, fr→en, es→en, en→pt, pt→en, en→id, id→en, en→zh, zh→en | 1.9 | **CC BY 4.0** — derived from OPUS-MT (Tiedemann & Thottingal, "OPUS-MT — Building open translation services for the World", EAMT 2020). Attribution required. |
| en→ru, ru→en | 1.9 | **Not stated.** Trained by Argos Open Technologies on OPUS data (CCMatrix, GlobalVoices, MultiUN, …); README lists data citations. |
| en→ar, ar→en, en→es, en→it, it→en | 1.0 | **Not stated.** Trained on OPUS corpora (OpenSubtitles, UNPC, ParaCrawl, EUbookshop, WikiMatrix). |
| en→de, de→en | 1.3 | **Not stated.** README contains no license or data statement. |
| en→ja, ja→en | 1.1 | **Not stated.** Trained on OPUS data and Wiktionary (via Wiktextract); README lists data citations. |

Most packages also contain Stanza sentence-splitting data (Apache-2.0); this
app does not load it.

> **Unresolved licensing question (flagged):** for the 11 packages marked
> "Not stated", neither the package nor the Argos index declares a license.
> The underlying OPUS corpora carry a mix of licenses. Because TypoGrammar
> Translate does not redistribute these models (the user downloads them
> directly from the upstream repository), the app is not a redistributor, but
> anyone who wants to **redistribute** model files should first obtain
> clarification from Argos Open Technologies. Each installed model folder keeps
> the upstream `README.md` with its credits.

## Brand assets

The TypoGrammar name and "tg." logo are trademarks of TypoGrammar and are not
licensed under the MIT License (see `LICENSE`).
