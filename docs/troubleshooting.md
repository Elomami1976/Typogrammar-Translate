# Troubleshooting

### "Windows protected your PC" when running the installer
Release 1.0.0 is not code-signed. Click **More info → Run anyway** if you downloaded it from
the official GitHub release. See [installation.md](installation.md#smartscreen-and-code-signing).

### "The English → X model is not installed"
Click **Open Language Models** (or open it from the sidebar) and install that direction.
Each direction is a separate model: installing English → French does not install
French → English.

### A download fails or stops
- Check your internet connection and try again. Partial files are discarded automatically.
- "Failed its integrity check": the file did not match the pinned SHA-256 and was deleted.
  This can be caused by a proxy or antivirus product that alters downloads. Try another
  network, or download the file in a browser and use **Import .argosmodel…**.
- Corporate proxies: the app uses the Windows/system proxy settings through Python's
  `urllib` (`HTTPS_PROXY` environment variable).

### Translation between two non-English languages
This is intentionally not supported. Translate into English first if you need to, and be
aware that this compounds errors.

### The speaker button is greyed out
There is no Windows voice for that language. Its tooltip says so, and **Settings → Speech
voices** lists the voices that were found. Add one through **Settings → Time & language →
Speech → Add voices**, or **Language & region → (language) → Language options → Speech**,
then restart TypoGrammar Translate. The button is also disabled when the text box is empty.

### Arabic text looks left-aligned
Arabic text is shown right-to-left automatically when Arabic is the selected language. If
you paste Arabic while another source language is selected, choose **Arabic** as the source
language.

### "The text is … characters long; the limit is 5,000"
Shorten the text, or raise **Settings → Translation → Character limit** (up to 50,000).
Longer texts take more time and memory. Text is never cut off silently.

### Translation is slow
The first translation in a direction loads the model, which takes a few seconds. Later
translations are faster. Very long texts are processed sentence by sentence, and you can
click the button again to cancel.

### "The translation engine failed" / "Could not load the … model"
The model files may be damaged or incomplete. **Remove** the model and install it again.

### The app says it is already running
Only one instance can run at a time, because two instances could otherwise change the models
folder at once. Look for the open window in the taskbar, or end
`TypoGrammarTranslate.exe` in Task Manager if it stopped responding.

### Resetting settings
Close the app and delete `%LOCALAPPDATA%\TypoGrammar\Translate\settings.json`. A damaged
settings file is detected automatically: it is renamed to `settings.json.corrupt` and
defaults are used.

### Collecting diagnostics
`%LOCALAPPDATA%\TypoGrammar\Translate\logs\app.log` contains technical errors (never
translation text). For more detail, set the environment variable `TYPOGRAMMAR_DEBUG=1`
before starting the app. A headless check of the installation:

```powershell
& "$env:LOCALAPPDATA\Programs\TypoGrammar Translate\TypoGrammarTranslate.exe" --self-test "$env:TEMP\tg-selftest.json"
Get-Content "$env:TEMP\tg-selftest.json"
```

Please attach the self-test report (it contains only built-in sample sentences) when you
[open an issue](https://github.com/Elomami1976/Typogrammar-Translate/issues).
