# Installation

## System requirements

| | |
|---|---|
| OS | Windows 10 (1809+) or Windows 11, 64-bit (x64; ARM64 devices run it under emulation, which has not been tested) |
| Disk | ~200 MB for the app; 65–300 MB per model (~2.1 GB for all 18) |
| Memory | 4 GB RAM recommended (measured: ~105 MB idle, ~700 MB peak when switching models) |
| Network | Only for downloading models and the optional update check |

## Installer

1. Download `TypoGrammarTranslate-1.0.0-Setup-x64.exe` and its `.sha256` file from the
   [Releases page](https://github.com/Elomami1976/Typogrammar-Translate/releases).
2. Optional: verify the checksum in PowerShell:
   ```powershell
   (Get-FileHash .\TypoGrammarTranslate-1.0.0-Setup-x64.exe -Algorithm SHA256).Hash
   ```
3. Run the installer:
   - **Install for me only** needs no administrator rights and installs to
     `%LOCALAPPDATA%\Programs\TypoGrammar Translate`.
   - **Install for all users** needs administrator rights and installs to
     `C:\Program Files\TypoGrammar Translate`.
   - Optionally tick **Create a desktop shortcut**.
4. Start the app from the Start menu, then install models from **Language Models**.

### Silent installation (IT administrators)

```powershell
TypoGrammarTranslate-1.0.0-Setup-x64.exe /VERYSILENT /SUPPRESSMSGBOXES /ALLUSERS
TypoGrammarTranslate-1.0.0-Setup-x64.exe /VERYSILENT /CURRENTUSER /TASKS="desktopicon"
```

### SmartScreen and code signing

Release 1.0.0 is **not code-signed**. Windows Defender SmartScreen may warn that the app
is from an unknown publisher. Choose **More info → Run anyway** if you downloaded it from the
official GitHub release and the checksum matches. Signing reduces but does not eliminate
SmartScreen warnings, because reputation also builds over time.

Maintainers who obtain a code-signing certificate can enable signing in the release workflow
by adding two repository secrets:

- `WINDOWS_CERT_PFX_BASE64`: the `.pfx` file, base64-encoded
  (`[Convert]::ToBase64String([IO.File]::ReadAllBytes("cert.pfx"))`).
- `WINDOWS_CERT_PASSWORD`: its password.

The workflow then signs the installer with `signtool` and an RFC 3161 timestamp.
Certificates stored in hardware tokens or cloud HSMs (now common for new certificates)
need a different signing step, for example Azure Trusted Signing.

## Portable ZIP

Extract `TypoGrammarTranslate-v1.0.0-portable-x64.zip` anywhere and run
`TypoGrammarTranslate.exe`. Settings and models are still stored in
`%LOCALAPPDATA%\TypoGrammar\Translate`.

## Uninstalling

Use **Settings → Apps → Installed apps → TypoGrammar Translate → Uninstall**, or the
*Uninstall* shortcut in the Start menu. The uninstaller asks whether to delete your downloaded
models and settings (`%LOCALAPPDATA%\TypoGrammar\Translate`). Choose **No** to keep them for
a later reinstall. A silent uninstall (`/VERYSILENT`) always keeps them. Models stored in a
custom folder chosen in Settings are never deleted by the uninstaller.

## Running from source

See *Building from source* in the [README](../README.md#building-from-source).
