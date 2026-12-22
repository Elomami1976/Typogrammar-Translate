# Contributing

Thank you for helping improve TypoGrammar Translate.

## Ground rules

These are product requirements, and pull requests that break them will not be accepted:

- **Offline and private.** Translation and speech must run locally. Do not add cloud
  translation or speech APIs, LLMs, telemetry, analytics, crash uploaders or accounts. Any
  new network endpoint must be user-initiated and documented in `docs/privacy.md`.
- **English-only policy.** Exactly the 20 directions to or from English. No pivoting
  between two non-English languages. Policy changes go through
  `core/language_policy.py` and must keep the tests in `tests/unit/test_language_policy.py`
  passing.
- **Windows 10/11 x64** desktop app (PySide6). No Electron, browser UI or local HTTP server.
- **No PyTorch / Stanza / spaCy** in the bundle (see `docs/architecture.md`).

## Development setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -r requirements-argos.txt
$env:PYTHONPATH = "src"
python -m typogrammar_translate
```

## Checks before opening a pull request

```powershell
python -m ruff check src tests scripts
python -m pytest -rs
```

To run the real-model tests, see *Running tests* in the README. Tests that stub the engine
must say so in their docstring. Do not present them as evidence that real inference works.

## Changing models

When a pinned model changes, download it, run
`python scripts/verify_models.py --download … --install … --translate`, review the outputs,
update `core/model_registry.py` (version, URL, size, SHA-256, license) and
`THIRD_PARTY_NOTICES.md`, and describe your testing in the pull request.

## Style

- Python 3.12, Ruff (`pyproject.toml`), type hints on public functions.
- Keep `core/` free of Qt imports.
- Never log translation text.
- Write UI strings in plain English, and keep every control functional and accessible
  (tooltip and accessible name).

## Brand assets

The TypoGrammar name and logo are not covered by the MIT License. Forks that are distributed
publicly must use different branding.
