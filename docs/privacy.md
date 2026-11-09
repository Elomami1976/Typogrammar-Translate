# Privacy

TypoGrammar Translate is designed so that your text never leaves your computer.

## What stays on your computer

- All text you type, paste or translate, and every translation result.
- Speech synthesis, which uses the voices installed in Windows.
- Settings, models and logs, stored in `%LOCALAPPDATA%\TypoGrammar\Translate`.

The application contains no telemetry, analytics SDK, crash-report upload, advertising,
background tracking, account system or third-party API key.

Logs (`logs\app.log`, rotated at 512 KB) record only technical events such as errors and
model operations. **Translation text is never logged.**

## Network endpoints

The application makes network requests **only** in these cases, each started by you:

| When | Endpoint | Purpose | Data sent |
|---|---|---|---|
| You click **Check for model updates** | `https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json` | Download the list of available model packages | Standard HTTPS request with User-Agent `TypoGrammar-Translate/1.0.0` |
| You install or update a model | `https://argos-net.com/v1/translate-<from>_<to>-<version>.argosmodel` | Download the model package | Standard HTTPS request with the same User-Agent |
| You enable **Check for new versions** in Settings (off by default), or click **Check now** | `https://api.github.com/repos/Elomami1976/Typogrammar-Translate/releases/latest` | Check for a newer app version | Standard HTTPS request with the same User-Agent |

Links you click (website, GitHub, Windows speech settings) open in your browser or in
Windows Settings and are not network requests made by the app.

Like any HTTPS request, these reveal your IP address to the server (GitHub or
argos-net.com, which is served through Cloudflare). No translation content, identifiers or
usage data are included.

## Verifying offline operation

After installing models you can disconnect from the network, or block the app in Windows
Firewall, and translation and speech keep working. The automated test
`tests/integration/test_real_translation.py::test_offline_translation` blocks all socket
connections and runs a real translation.

## Removing your data

Uninstalling asks whether to delete `%LOCALAPPDATA%\TypoGrammar\Translate`. You can also
delete that folder manually at any time while the app is closed.
