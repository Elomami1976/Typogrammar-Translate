# Changelog

All notable changes are documented here. The project follows
[Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-21

### Added
- Chinese (Simplified) in both directions: English → Chinese and Chinese → English
  (Argos packages version 1.9, derived from OPUS-MT, CC BY 4.0). The pinned manifest now
  covers 20 models.
- Chinese sentence handling: translated Chinese sentences are joined without spaces, and very
  long sentences are broken at full-width punctuation (，；：).
- Read aloud for Chinese prefers a mainland-China (zh-CN) voice over Taiwan or Hong Kong
  voices when several are installed.

### Changed
- The Language Models screen counts models from the pinned manifest instead of a fixed
  number.
- The model download User-Agent now carries the app version.

Traditional Chinese (`zt`) is not included.

## [1.0.0] - 2026-11-09

First public release.

### Added
- Offline neural translation between English and Arabic, French, Spanish, Portuguese, German,
  Italian, Russian, Indonesian and Japanese (18 directions), using Argos Translate model
  packages and CTranslate2.
- A centralized English-only translation policy enforced by the engine. There is no pivot
  translation between non-English languages.
- A Language Models screen: install single directions or both directions of a language,
  install all missing models, update, remove, import `.argosmodel` files, view
  versions, sizes, integrity and licenses, track progress and cancel.
- SHA-256 pinned verification of all 18 model packages, safe archive validation, and atomic
  installation with rollback.
- Offline text-to-speech through Windows SAPI 5 and OneCore voices, matched by language
  metadata, with disabled controls and explanations when no voice is installed.
- A translation screen based on the approved TypoGrammar design: sidebar, large side-by-side
  text areas, language swap, copy, clear, character counter, expanded view and a cancellable
  background translation.
- Right-to-left display for Arabic, and Japanese and Cyrillic font support.
- Settings: theme (system, light or dark), default direction, text size, character limit
  (default 5,000), models folder, installed voices, an optional update check (off by default),
  and privacy information.
- An About screen with license, privacy and third-party acknowledgements.
- A Windows installer (Inno Setup) with Start Menu and optional desktop shortcuts, per-user or
  all-users installation, and an uninstall option to keep or delete models.
- A `--self-test` mode for headless verification of a build.
- Protection against CPU-dependent garbage output: models run in their packaged precision,
  and runaway repetitive output is detected and retried in full precision.
- GitHub Actions workflows for tests, Windows builds and draft releases.

### Verification performed for this release
- Unit tests (204), UI tests (21) and integration tests (36, with real models and Windows
  speech) passed locally on Windows 11 with Python 3.12.10.
- All 18 pinned models were downloaded from argos-net.com, checksum-verified, installed and
  test-translated, from source and from the frozen executable (`--self-test`: 18/18).
- The installer was built and silently installed per-user, launched, self-tested and
  silently uninstalled on Windows 11 Home (build 26200).

### Known limitations
- The installer and executable are not code-signed, so SmartScreen may warn.
- Some models alter times, dates or numbers, or drop phrases (see
  `docs/model_management.md`).
- Text-to-speech is available only for languages that have a Windows voice installed.
- The interactive uninstall prompt (keep or delete models) was not exercised in automated
  testing. Silent uninstall was.
- Not tested on Windows 10 or on ARM64 devices.
