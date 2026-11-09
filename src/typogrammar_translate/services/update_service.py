"""Optional, user-enabled software update check.

Only performed when the user enables it in Settings or clicks
"Check now". It sends a single anonymous HTTPS GET to the GitHub Releases API
and transmits no translation text, identifiers, or usage data.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass

from .. import __version__

RELEASES_API = "https://api.github.com/repos/Elomami1976/Typogrammar-Translate/releases/latest"
RELEASES_PAGE = "https://github.com/Elomami1976/Typogrammar-Translate/releases"
USER_AGENT = f"TypoGrammar-Translate/{__version__}"
MAX_RESPONSE_BYTES = 1_000_000


@dataclass(frozen=True)
class UpdateInfo:
    current: str
    latest: str
    url: str

    @property
    def update_available(self) -> bool:
        return parse_version(self.latest) > parse_version(self.current)


def parse_version(text: str) -> tuple[int, ...]:
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)", text or "")
    if not m:
        return (0,)
    return tuple(int(p) for p in m.group(1).split("."))


def parse_release(payload: dict, current: str = __version__) -> UpdateInfo:
    tag = str(payload.get("tag_name") or "")
    url = str(payload.get("html_url") or RELEASES_PAGE)
    if not url.startswith("https://github.com/"):
        url = RELEASES_PAGE
    return UpdateInfo(current=current, latest=tag.lstrip("v") or current, url=url)


def check_for_update(timeout: float = 10.0) -> UpdateInfo:
    req = urllib.request.Request(
        RELEASES_API,
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed https URL
        data = resp.read(MAX_RESPONSE_BYTES + 1)
    if len(data) > MAX_RESPONSE_BYTES:
        raise ValueError("Update response too large.")
    payload = json.loads(data.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Unexpected update response.")
    return parse_release(payload)
