"""Session history is read through Hermes's storage interface, with hermes_state only as a fallback.

Hermes 1.0 keeps hermes_state.SessionDB as a deprecated stand-in that any release may drop, so Scout
reads through persistence_assembly. These stubs stand in for both, so the test needs no Hermes.
"""

import enum
import sys
import time
import types
import unittest
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_hostile import _load_plugin_package  # noqa: E402

NOW = time.time()
ROWS = [
    {"id": "fresh", "source": "cli", "message_count": 2, "last_active": NOW - 60},
    {"id": "empty", "source": "cli", "message_count": 0, "last_active": NOW - 60},
    {"id": "old", "source": "cli", "message_count": 3, "last_active": NOW - 90 * 86400},
]
MESSAGES = {"fresh": [{"role": "user", "content": "find a security plugin"}, {"role": "assistant", "content": "ok"}]}


class _Entry:
    def __init__(self, row):
        self.row = row

    def as_list_row(self):
        return dict(self.row)


class _Message:
    def __init__(self, msg):
        self.msg = msg

    def as_wire_row(self):
        return dict(self.msg)


class _Store:
    def __init__(self, calls):
        self.calls = calls
        self.sessions = types.SimpleNamespace(list_sessions=self.list_sessions)
        self.messages = types.SimpleNamespace(read_transcript=self.read_transcript)

    def list_sessions(self, query, window, **kw):
        self.calls.append(("list", query.order, window.limit, kw))
        return tuple(_Entry(r) for r in ROWS)

    def read_transcript(self, session_id):
        self.calls.append(("read", session_id))
        return tuple(_Message(m) for m in MESSAGES.get(session_id, []))


def _storage_modules(calls):
    class SessionOrder(enum.Enum):
        STARTED_AT = "started_at"
        LAST_ACTIVE = "last_active"

    sessions = types.ModuleType("persistence.conversation.sessions")
    sessions.SessionOrder = SessionOrder
    sessions.SessionQuery = lambda order=SessionOrder.STARTED_AT: types.SimpleNamespace(order=order)
    sessions.SessionWindow = lambda limit, offset=0: types.SimpleNamespace(limit=limit, offset=offset)

    @contextmanager
    def open_persistence_reader(target):
        calls.append(("open", target))
        yield _Store(calls)
        calls.append(("closed",))

    assembly = types.ModuleType("persistence_assembly")
    assembly.open_persistence_reader = open_persistence_reader
    assembly.profile_scope = lambda: types.SimpleNamespace(profile_dir=Path("/home/me/.hermes"))
    return {"persistence": types.ModuleType("persistence"),
            "persistence.conversation": types.ModuleType("persistence.conversation"),
            "persistence.conversation.sessions": sessions, "persistence_assembly": assembly}


class StorageInterface(unittest.TestCase):
    def setUp(self):
        self.saved = {k: sys.modules.get(k) for k in
                      ("persistence", "persistence.conversation", "persistence.conversation.sessions",
                       "persistence_assembly", "hermes_state")}

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_reads_recent_sessions_through_the_storage_interface(self):
        calls = []
        sys.modules.update(_storage_modules(calls))
        sys.modules["hermes_state"] = None  # must not be touched when the interface exists
        scout = _load_plugin_package()
        pairs = list(scout._recent_sessions())
        self.assertEqual([row["id"] for row, _ in pairs], ["fresh"])
        self.assertEqual(pairs[0][1][0]["role"], "user")
        listed = next(c for c in calls if c[0] == "list")
        self.assertEqual(listed[1].value, "last_active")
        self.assertEqual(listed[2], scout.MAX_SESSIONS)
        self.assertEqual(listed[3], {"include_preview": False})
        self.assertEqual(calls[-1], ("closed",))  # the read-only handle is released

    def test_falls_back_to_hermes_state_on_an_older_hermes(self):
        for k in ("persistence", "persistence.conversation", "persistence.conversation.sessions",
                  "persistence_assembly"):
            sys.modules[k] = None  # not installed
        closed = []

        class SessionDB:
            def __init__(self, read_only=False):
                assert read_only

            def list_sessions_rich(self, limit, order_by_last_active):
                return [dict(r) for r in ROWS]

            def get_messages(self, session_id):
                return MESSAGES.get(session_id, [])

            def close(self):
                closed.append(True)

        legacy = types.ModuleType("hermes_state")
        legacy.SessionDB = SessionDB
        sys.modules["hermes_state"] = legacy
        scout = _load_plugin_package()
        self.assertEqual([row["id"] for row, _ in scout._recent_sessions()], ["fresh"])
        self.assertEqual(closed, [True])


if __name__ == "__main__":
    unittest.main()
