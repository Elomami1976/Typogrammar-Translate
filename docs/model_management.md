# Model management

Each of the 20 translation directions uses its own neural model package (`.argosmodel`)
from the Argos Translate package repository. Models are downloaded only when you ask for
them and are stored in `%LOCALAPPDATA%\TypoGrammar\Translate\models`, unless you choose
another folder in Settings.

## The Language Models screen

| Action | What it does |
|---|---|
| **Install** | Downloads the verified package for one direction and installs it. |
| **Install both directions** | Installs English → language and language → English for the selected language. |
| **Install all missing** | Queues every direction that is not installed (about 2 GB). |
| **Update** | Shown when a newer version is available (see below). |
| **Remove** | Deletes the model after confirmation. You can install it again later. |
| **Check for model updates** | Downloads the current Argos package index. |
| **Import .argosmodel…** | Installs a package file from your computer. |
| **Open models folder** | Opens the folder in File Explorer. |

The table shows each direction's status, installed and available versions, size on disk,
integrity status and license. The footer shows the total storage used. Operations run one
at a time in the background with a progress bar, and **Cancel** stops the current one
safely.

## Verified models (release 1.1.0)

The upstream index has no checksums, so this release pins the SHA-256 of each package that
was downloaded and test-translated:

| Direction | Version | Size | Tokenizer | Model license |
|---|---|---|---|---|
| en → ar / ar → en | 1.0 / 1.0 | 88.5 / 81.9 MB | SentencePiece | not stated |
| en → fr / fr → en | 1.9 / 1.9 | 65.5 / 66.6 MB | SentencePiece | CC BY 4.0 (OPUS-MT) |
| en → es / es → en | 1.0 / 1.9 | 87.5 / 285.2 MB | SentencePiece / BPE | not stated / CC BY 4.0 |
| en → pt / pt → en | 1.9 / 1.9 | 66.2 / 69.4 MB | SentencePiece | CC BY 4.0 (OPUS-MT) |
| en → de / de → en | 1.3 / 1.3 | 150.5 / 150.5 MB | SentencePiece | not stated |
| en → it / it → en | 1.0 / 1.0 | 87.7 / 87.2 MB | SentencePiece | not stated |
| en → ru / ru → en | 1.9 / 1.9 | 195.7 / 156.2 MB | SentencePiece | not stated |
| en → id / id → en | 1.9 / 1.9 | 68.0 / 68.7 MB | BPE | CC BY 4.0 (OPUS-MT) |
| en → ja / ja → en | 1.1 / 1.1 | 120.5 / 117.2 MB | SentencePiece | not stated |
| en → zh / zh → en | 1.9 / 1.9 | 70.7 / 74.5 MB | SentencePiece | CC BY 4.0 (OPUS-MT) |

Exact URLs and checksums are in `src/typogrammar_translate/core/model_registry.py`. Licensing
notes are in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## How downloads are protected

1. Only `https://argos-net.com/...` URLs are accepted, and redirects to non-HTTPS addresses are
   refused.
2. The file is downloaded to a temporary `.part` file and its size and SHA-256 are checked
   against the pinned values. Any mismatch discards the file.
3. The archive is inspected before extraction: no path traversal, absolute paths or links;
   exactly one top-level folder; bounded size and file count; valid metadata for an approved
   direction; and the required model and tokenizer files present.
4. Extraction happens in a staging folder. The new version replaces the old one only after it
   is complete. If anything fails or the app is closed mid-install, the previous model stays
   intact, and leftovers are cleaned up on the next start.
5. Nothing in a model package is ever executed.

## Updates and unverified packages

If the Argos index lists a newer version than the pinned one, the row shows **Update
available**. Because no trusted checksum exists for that version, the app asks for explicit
confirmation before installing it as an **unverified package**. It is still downloaded over
HTTPS from the official host and fully validated structurally. The same confirmation appears
when you import a file that does not match a pinned checksum. Unverified models are labelled
in the *Integrity* column.

## Importing a model file

Use **Import .argosmodel…** to install a package you downloaded yourself, for example on
another computer. Packages for directions outside the 20 supported ones (such as fr → de or en → zt, Traditional Chinese) are
always rejected.

## Moving the models folder

**Settings → Model storage → Change…** selects a new folder, which is used after a restart.
Existing models are not moved automatically. Either install them again, or close the app and
move the `translate-*` folders yourself. Program Files and Windows system folders are not
allowed.

## Known model limitations

These were observed while testing the pinned models. They are limitations of the models
themselves:

- **Times, dates and numbers can be altered.** In testing, en → ar rendered "3:30 p.m." as
  "30/15", and en → ja once changed the year "2024" to "2019". Always check numbers in
  important translations.
- **Phrases can be dropped**, especially in longer en → ja sentences.
- The 1.0 models (ar, es, it) are older and generally less fluent than the 1.9 models.
- Register can be informal (es → en produced "wanna").
- Machine translation can be wrong. Do not rely on it for legal, medical or safety-critical
  text.
