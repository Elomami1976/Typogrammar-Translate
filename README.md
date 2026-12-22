<p align="center">
  <img src="src/typogrammar_translate/resources/icons/app_icon_256.png" width="96" alt="TypoGrammar logo">
</p>

<h1 align="center">TypoGrammar Translate</h1>
<p align="center"><b>Offline English Translation Engine</b> &middot; v1.0.0 &middot; Windows 10 / 11 (64-bit)</p>
<p align="center"><a href="https://typogrammar.com">typogrammar.com</a></p>

TypoGrammar Translate is a free, open-source desktop translator for Windows that
translates **between English and nine languages entirely on your computer**. It uses
neural machine translation models from the [Argos Translate](https://github.com/argosopentech/argos-translate)
project. Your text never leaves your PC: no cloud services, no accounts and no telemetry.

![TypoGrammar Translate main window](docs/images/translate_light.png)

## Features

- **Private, offline neural translation**: inference runs locally with CTranslate2. After the
  models are installed, translation works without an internet connection.
- **11 languages, 20 directions**: English ↔ Arabic, French, Spanish, Portuguese, German,
  Italian, Russian, Indonesian, Japanese and Chinese (Simplified).
- **Language Models manager**: install, update, remove and import models; see versions, sizes
  and installation progress. Every download is checked against a pinned SHA-256 checksum.
- **Read aloud**: offline text-to-speech with the voices installed in Windows. The speaker
  buttons are disabled when no voice is installed for a language.
- **Built for every script**: right-to-left layout for Arabic, and correct rendering of
  Japanese, Chinese and Cyrillic text.
- Light, dark and system themes; adjustable text size; high-DPI support; keyboard shortcuts.
- Copy, clear, swap and an expanded reading view. Long texts run in the background and can
  be cancelled.

| Dark theme | Language Models |
|---|---|
| ![Dark theme](docs/images/translate_dark.png) | ![Language models](docs/images/models_light.png) |

## Supported languages

| Language | Code | To English | From English |
|---|---|:-:|:-:|
| Arabic | `ar` | ✔ | ✔ |
| French | `fr` | ✔ | ✔ |
| Spanish | `es` | ✔ | ✔ |
| Portuguese | `pt` | ✔ | ✔ |
| German | `de` | ✔ | ✔ |
| Italian | `it` | ✔ | ✔ |
| Russian | `ru` | ✔ | ✔ |
| Indonesian | `id` | ✔ | ✔ |
| Japanese | `ja` | ✔ | ✔ |
| Chinese (Simplified) | `zh` | ✔ | ✔ |

### English-only translation policy

Every translation goes **to or from English**. Translation between two other languages
(for example Arabic → French) is not offered and **is not silently routed through English**.
The translation engine enforces this rule independently of the interface: it rejects any
other direction, uses only the direct model for the requested direction, and ignores model
packages for other directions even if they are present on disk.

## Requirements

- Windows 10 (version 1809 or later) or Windows 11, 64-bit.
- About 200 MB of disk space for the app, plus 65–300 MB per translation model
  (about 2.3 GB for all 20).
- 4 GB RAM recommended. Measured on the development PC: about 105 MB after startup, and about
  700 MB peak while switching between models (two models are kept loaded at a time).
- An internet connection only to download models (and, if you enable it, to check for updates).
- Python is **not** required for the installer version.

## Installation

1. Download `TypoGrammarTranslate-1.0.0-Setup-x64.exe` from the
   [Releases page](https://github.com/Elomami1976/Typogrammar-Translate/releases).
2. Optional: verify the file against the published `.sha256` checksum.
3. Run the installer. Choose *Install for me only* (no administrator rights) or
   *Install for all users*.
4. Start **TypoGrammar Translate** from the Start menu.

> The 1.0.0 installer is **not code-signed**, so Microsoft Defender SmartScreen may show
> "Windows protected your PC". Choose **More info → Run anyway** if you trust the download.
> See [docs/installation.md](docs/installation.md).

A portable ZIP version is also published. Extract it and run `TypoGrammarTranslate.exe`.

## Installing translation models

Models are not included in the installer, so you only download the languages you need.

1. Open **Language Models** in the sidebar.
2. Click **Install** next to a direction, or choose a language and click
   **Install both directions**. **Install all missing** downloads all 20 (about 2.3 GB).
3. Download and verification progress appears below the table.

You can also **import** a `.argosmodel` file you already have. Details:
[docs/model_management.md](docs/model_management.md).

## Offline use

Once models are installed, translation and speech need no internet connection, and the app
starts normally offline. A network failure never affects models that are already installed.

## Speech synthesis (read aloud)

The speaker buttons use the Windows speech engine (SAPI 5 and the Windows OneCore voices).
Voices are matched by their language metadata. If no voice for a language is installed, its
speaker button is disabled and its tooltip explains why. To add voices, go to Windows
**Settings → Time & language → Speech → Add voices**, then restart the app. The voices installed
on your PC are listed under **Settings → Speech voices**.

## Privacy

- Text you translate stays on your computer and is never sent anywhere.
- No telemetry, analytics, advertising, crash-report uploads, accounts or API keys.
- Network access is limited to: (1) downloading models you request from the Argos package
  repository, and (2) an optional update check against the GitHub Releases API, which is off
  by default.
- Log files (`%LOCALAPPDATA%\TypoGrammar\Translate\logs`) never contain translation text.

Full details and the list of network endpoints: [docs/privacy.md](docs/privacy.md).

## Building from source

Requirements: Python 3.12 (64-bit), Git, and Inno Setup 6 (for the installer only).

```powershell
git clone https://github.com/Elomami1976/Typogrammar-Translate.git
cd Typogrammar-Translate
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -r requirements-argos.txt   # Argos without PyTorch/Stanza/spaCy
python -m typogrammar_translate                              # run from source (add src to PYTHONPATH)
```

To run from source without installing the package, set `$env:PYTHONPATH = "src"`, or run
`pip install -e .` once.

Build the application folder and the installer:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -OutDir build-output
```

This runs lint and tests, collects the third-party licenses, builds with PyInstaller
(`build-output\dist\TypoGrammarTranslate`), and compiles the Inno Setup installer
(`build-output\installer`).

## Running tests

```powershell
python -m pytest                                   # unit + UI tests (no models needed)

# Real-model tests: download and verify the 20 models, then run everything
python scripts\verify_models.py --index --download model-cache --install models --translate
$env:TYPOGRAMMAR_TEST_MODELS_DIR = "$PWD\models"
$env:TYPOGRAMMAR_TEST_MODEL_CACHE = "$PWD\model-cache"
python -m pytest -rs
```

Tests that rely on a stubbed engine only check the interface flow. Real translation quality
is covered by `tests/integration` with the actual models.

## Troubleshooting

Common issues (SmartScreen, missing voices, failed downloads, moving the model folder) are
covered in [docs/troubleshooting.md](docs/troubleshooting.md).

## Documentation

- [Architecture](docs/architecture.md)
- [Installation](docs/installation.md)
- [Model management](docs/model_management.md)
- [Privacy](docs/privacy.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## License

The application source code is released under the [MIT License](LICENSE). The TypoGrammar
name and "tg." logo are trademarks of TypoGrammar and are not covered by the license.

## Third-party acknowledgements

Built with [Argos Translate](https://github.com/argosopentech/argos-translate) (MIT),
[CTranslate2](https://github.com/OpenNMT/CTranslate2) (MIT),
[SentencePiece](https://github.com/google/sentencepiece) (Apache-2.0),
[SacreMoses](https://github.com/hplt-project/sacremoses) (MIT),
[Qt 6 / PySide6](https://www.qt.io/qt-for-python) (LGPL-3.0) and
[pywin32](https://github.com/mhammond/pywin32) (PSF). Translation models are by
Argos Open Technologies and the [OPUS-MT](https://github.com/Helsinki-NLP/Opus-MT) project.
Model licenses differ: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

TypoGrammar · <https://typogrammar.com>
