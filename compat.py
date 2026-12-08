"""Will a catalog plugin install and run here? Two facts from the catalog decide it.

- requires_hermes: Hermes refuses to install a plugin that needs a newer Hermes, and
  `hermes plugins update` keeps the old version until Hermes itself is updated.
- platforms: the operating systems a plugin supports (an empty list means all of them).

Scout drops picks that fail either check, and says when an update waits on a newer Hermes.
When the Hermes version or the system cannot be read, nothing is dropped.
"""

from __future__ import annotations

import re
import sys
from typing import Any, Optional

_NUM = re.compile(r"(\d{1,6})(?:\.(\d{1,6}))?(?:\.(\d{1,6}))?")
_REQ = re.compile(r"\s*>=?\s*v?(\d{1,6}(?:\.\d{1,6}){0,2})\s*")
_OS = {"linux": "linux", "darwin": "macos", "win32": "windows", "cygwin": "windows"}


def version_tuple(text: Any) -> Optional[tuple[int, int, int]]:
    """(0, 23, 6) for '0.23.6', 'v0.23.6' or '0.23.6+canary.2026...'; None otherwise."""
    m = _NUM.match(str(text or "").strip().lstrip("v"))
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())  # type: ignore[return-value]


def minimum(requirement: Any) -> Optional[tuple[int, int, int]]:
    """The lowest Hermes version a '>=0.23' style requirement allows; None if it is not that shape."""
    m = _REQ.fullmatch(str(requirement or ""))
    return version_tuple(m.group(1)) if m else None


def hermes_version() -> Optional[tuple[int, int, int]]:
    """The running Hermes version, or None when it cannot be read (then nothing is filtered)."""
    try:
        from hermes_cli import __version__  # type: ignore
    except Exception:
        return None
    found = version_tuple(__version__)
    return found if found and found > (0, 0, 0) else None  # 0.0.0 is a checkout without a stamp


def this_os() -> Optional[str]:
    """'linux', 'macos' or 'windows' for the computer Hermes runs on (where plugins install)."""
    for prefix, name in _OS.items():
        if sys.platform.startswith(prefix):
            return name
    return None


def needs_newer(entry: dict[str, Any], version: Optional[tuple[int, int, int]]) -> Optional[str]:
    """The version a plugin needs when this Hermes is too old for it, else None."""
    need = minimum(entry.get("requires_hermes"))
    if version and need and version < need:
        return ".".join(str(n) for n in need)
    return None


def os_mismatch(entry: dict[str, Any], system: Optional[str]) -> bool:
    allowed = entry.get("platforms") or []
    return bool(system and allowed and system not in allowed)


def unfit(entries: list[dict[str, Any]], version: Optional[tuple[int, int, int]] = None,
          system: Optional[str] = None) -> set[str]:
    """Names of plugins that would not install here: too new for this Hermes, or another system only."""
    return {e["name"] for e in entries if needs_newer(e, version) or os_mismatch(e, system)}
