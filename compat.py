"""Will a catalog plugin install and run here? Two facts from the catalog decide it.

- requires_hermes: Hermes refuses to install or load a plugin whose range leaves out the running
  version. A range can set a floor (">=0.23.0") and, since Hermes 1.0, often a ceiling too
  (">=0.23.0,<0.24.0"). `hermes plugins update` keeps the old version until Hermes fits.
- platforms: the operating systems a plugin supports (an empty list means all of them).

Scout drops picks that fail either check, and says when an update waits on a newer Hermes.
When the Hermes version or the system cannot be read, nothing is dropped.
"""

from __future__ import annotations

import re
import sys
from typing import Any, Optional

_NUM = re.compile(r"(\d{1,6})(?:\.(\d{1,6}))?(?:\.(\d{1,6}))?")
# One clause of a range, as Hermes reads it (hermes_cli.plugins_manifest.version_satisfies):
# >=, >, <=, <, == or !=, then a version; a bare version means >=. Clauses are joined by commas.
_CLAUSE = re.compile(r"\s*(>=|<=|==|!=|>|<)?\s*v?(\d{1,6}(?:\.\d{1,6}){0,2})\s*")
_OS = {"linux": "linux", "darwin": "macos", "win32": "windows", "cygwin": "windows"}


def version_tuple(text: Any) -> Optional[tuple[int, int, int]]:
    """(0, 23, 6) for '0.23.6', 'v0.23.6' or '0.23.6+canary.2026...'; None otherwise."""
    m = _NUM.match(str(text or "").strip().lstrip("v"))
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())  # type: ignore[return-value]


def clauses(requirement: Any) -> Optional[list[tuple[str, tuple[int, int, int]]]]:
    """[('>=', (0, 23, 0)), ('<', (0, 24, 0))] for '>=0.23.0,<0.24.0'; None for any odd text."""
    text = str(requirement or "").strip()
    if not text:
        return None
    out = []
    for part in text.split(","):
        m = _CLAUSE.fullmatch(part)
        if not m:
            return None  # odd text: never filter on it
        out.append((m.group(1) or ">=", version_tuple(m.group(2))))
    return out


def minimum(requirement: Any) -> Optional[tuple[int, int, int]]:
    """The lowest Hermes version a requirement allows; None if it sets no floor."""
    floors = [v for op, v in clauses(requirement) or [] if op in (">=", "==")]
    return max(floors) if floors else None


_OPS = {">=": lambda a, b: a >= b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b,
        "<": lambda a, b: a < b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b}


def satisfies(requirement: Any, version: Optional[tuple[int, int, int]]) -> bool:
    """Does this Hermes fit the range? Unknown versions and odd text count as yes, as in Hermes."""
    found = clauses(requirement)
    if not version or not found:
        return True
    return all(_OPS[op](version, want) for op, want in found)


def too_new(entry: dict[str, Any], version: Optional[tuple[int, int, int]]) -> Optional[str]:
    """The plugin's own range when this Hermes is past its ceiling (it will not load), else None."""
    req = entry.get("requires_hermes")
    if not version or satisfies(req, version) or needs_newer(entry, version):
        return None
    return str(req).strip()


def hermes_version() -> Optional[tuple[int, int, int]]:
    """The running Hermes version, or None when it cannot be read (then nothing is filtered)."""
    # hermes_user_agent is the documented way for a plugin to read the version ("x/1.0.4").
    try:
        from hermes_cli.version_info import hermes_user_agent  # type: ignore
        running = hermes_user_agent("scout").partition("/")[2]
    except Exception:
        return None
    found = version_tuple(running)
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
    if version and need and version < need and not satisfies(entry.get("requires_hermes"), version):
        return ".".join(str(n) for n in need)
    return None


def os_mismatch(entry: dict[str, Any], system: Optional[str]) -> bool:
    allowed = entry.get("platforms") or []
    return bool(system and allowed and system not in allowed)


def unfit(entries: list[dict[str, Any]], version: Optional[tuple[int, int, int]] = None,
          system: Optional[str] = None) -> set[str]:
    """Names of plugins that would not install here: outside this Hermes's range, or another system only."""
    return {e["name"] for e in entries
            if not satisfies(e.get("requires_hermes"), version) or os_mismatch(e, system)}
