# Architecture

TypoGrammar Translate is a single-process PySide6 (Qt 6) desktop application. Translation,
model management and speech run on background threads, and the GUI thread never blocks on
I/O or inference.

```
src/typogrammar_translate/
  main.py                 entry point: logging, single-instance mutex, build_app()
  selftest.py             --self-test: headless verification of a (frozen) build
  core/                   no Qt imports - fully unit-testable
    language_policy.py    the 11 languages, 20 directions, English-only rules
    translator.py         TranslationEngine: discovery, loading, inference
    sentence_splitter.py  offline rule-based sentence segmentation
    model_registry.py     pinned model manifest (SHA-256) + index parsing
    model_manager.py      download / verify / install / update / remove
    exceptions.py         user-presentable error hierarchy
  services/
    settings_service.py   JSON settings in %LOCALAPPDATA% (atomic writes)
    speech_service.py     Windows SAPI 5 / OneCore TTS on a dedicated thread
    update_service.py     optional GitHub release check
  ui/
    main_window.py        sidebar, header, page stack, theming
    translate_page.py     main screen
    models_page.py        Language Models screen
    settings_page.py      Settings screen
    about_page.py         About, licenses, privacy
    app_context.py        shared services + background task runner
    workers/              QRunnable task wrapper (signals, cancellation)
    widgets/              language selector, text cards, expanded view
    theme.py, icons.py    light/dark style sheets, SVG line icons
  resources/              logo, icons (.ico/.png/.svg)
```

## Translation pipeline

1. **Policy** (`language_policy.validate_direction`): the codes must be among the eleven approved
   languages, the source and target must differ, and one side must be English. Otherwise a
   `TranslationPolicyError` is raised. The UI only offers legal pairs, but the engine checks
   every request independently.
2. **Input checks**: empty text and text over the configured limit (default 5,000
   characters) are rejected with a clear message. Text is never truncated.
3. **Model lookup**: only the *direct* package for `(source, target)` is used. There is no
   composite or pivot translation. `discover_models` ignores packages for any other direction
   found on disk.
4. **Segmentation**: the text is split into lines (preserving blank lines), then into
   sentences by `sentence_splitter` (Latin, Cyrillic, Arabic, Japanese and Chinese punctuation, common
   abbreviations, decimals). Sentences over 400 characters are split at clause boundaries.
5. **Tokenization**: SentencePiece or BPE (Argos `apply_bpe` + SacreMoses), matching how each
   package was trained.
6. **Inference**: CTranslate2 on the CPU, with beam size 4 and length penalty 0.2 (Argos
   defaults), batched by up to 16 sentences. Cancellation is checked between batches.
   Models run in the precision they were packaged with (`compute_type="default"`).
   CTranslate2's `auto` mode can pick `int16` on some CPUs, which makes some Argos models
   (e.g. es → en) produce repeated garbage. As a safety net, runaway repetitive output is
   detected and the batch is retried with the model reloaded in `float32`.
7. **Reassembly**: sentences are joined with a space (no space for Japanese or Chinese), and lines are
   restored.

### Why Argos Translate's own `translate` module is not used

`argostranslate.translate` imports Stanza (which requires **PyTorch**, about 1 GB) and, for
packages without a bundled splitter, MiniSBD, which can **download data at translation
time**. Both conflict with the requirements for a small, fully offline Windows app.
TypoGrammar Translate therefore:

- installs `argostranslate` with `pip --no-deps`;
- uses Argos's model package format, package index and BPE implementation;
- runs inference with CTranslate2 directly, with Argos's decoding parameters;
- performs sentence splitting with its own deterministic splitter.

Every Argos model package for the 20 directions was tested this way (see the release report
in `CHANGELOG.md`).

### Memory

Models are loaded lazily on first use. At most two are kept in memory (LRU) and the rest are
unloaded. Measured on the development PC: about 105 MB working set after startup, and about
700 MB peak while switching through all 18 models of release 1.0.0.

## Model management

- `model_registry.PINNED_MODELS` lists the exact package (URL, version, size, SHA-256) for
  each direction. These were downloaded, inspected and test-translated for this release.
- Downloads use HTTPS only (redirects to non-HTTPS URLs are refused), from `argos-net.com`
  only. Files are written to `models\.downloads\*.part`, and the size and SHA-256 are verified
  before installation.
- `inspect_archive` validates the archive before anything is extracted: one top-level
  folder; no absolute, `..`, drive-letter or backslash paths; no symlinks; bounded file count
  and size; valid UTF-8 JSON metadata for an approved direction; and `model/model.bin` plus a
  tokenizer present. Nothing from a package is executed.
- Extraction goes to `models\.staging-*`. The existing version is moved aside
  (`.old-*`), the new folder is renamed into place, and only then is the old one deleted. On
  startup, `cleanup_leftovers` removes partial files and restores an `.old-*` folder if a swap
  was interrupted.
- Upstream versions newer than the pinned ones are offered as updates. Because no trusted
  checksum exists for them, the user must explicitly confirm an *unverified* install. The same
  applies to importing a local file that does not match a pinned checksum.

## Threads

| Work | Where |
|---|---|
| Translation | `translate_pool` (1 thread); request IDs plus an input snapshot discard stale results |
| Downloads / installs / removal / index refresh | `model_pool` (1 thread), queued in the UI |
| Update check | `misc_pool` |
| Speech | dedicated `tts-worker` thread that owns the SAPI COM objects |

Engine access is serialized by an `RLock`. Model swaps take the same lock and unload loaded
models first, so files are never replaced while in use.

## Speech

`SapiBackend` enumerates voice tokens from both `HKLM\...\Speech\Voices` (SAPI 5) and
`HKLM\...\Speech_OneCore\Voices` (modern Windows voices). Voices are matched by the
`Language` attribute (LCID primary language), never by display name. Text is spoken with
`SVSFIsNotXML`, so input cannot inject SAPI XML. A generation counter makes repeated clicks
safe: stale queued requests are dropped.

## Data locations

| Data | Location |
|---|---|
| Settings | `%LOCALAPPDATA%\TypoGrammar\Translate\settings.json` |
| Models (default) | `%LOCALAPPDATA%\TypoGrammar\Translate\models` |
| Model index cache | `%LOCALAPPDATA%\TypoGrammar\Translate\cache\index.json` |
| Logs | `%LOCALAPPDATA%\TypoGrammar\Translate\logs\app.log` (no translation text) |

Nothing is written to the installation folder. The models folder can be changed in Settings
(Program Files and Windows folders are refused).

## Packaging

- `installer/typogrammar_translate.spec` (PyInstaller, one-folder build): it explicitly
  excludes torch, stanza and spacy, and includes the `*.libs` DLLs of delvewheel-repaired
  wheels.
- `installer/typogrammar_translate.iss` (Inno Setup 6): per-user or all-users install, Start
  Menu shortcut, optional desktop shortcut, and an uninstall prompt to keep or delete models.
- `TypoGrammarTranslate.exe --self-test report.json [--models-dir DIR]` checks a built
  application without the GUI.
