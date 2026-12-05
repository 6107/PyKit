"""Shared fixtures for the tunables-backed network input tests."""

import pytest
from tunables import MockTunableBackend, TunableRegistry

from pykit.logger import Logger
from pykit.logtable import LogTable


class FakeReplaySource:
    """Minimal stand-in for a LogReplaySource; only its presence matters to Logger.is_replay()."""


class TunableEnv:
    """Handle on the in-memory tunables backend and the Logger state used by a test."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.backend = MockTunableBackend()
        self._monkeypatch = monkeypatch

    def operator_set(self, name: str, value) -> None:
        """Simulate an operator editing a tunable in Elastic, then run the registry update."""
        if isinstance(value, bool):
            self.backend.set_bool(name, value)
        elif isinstance(value, (int, float)):
            self.backend.set_double(name, value)
        else:
            self.backend.set_string(name, value)
        TunableRegistry.update()

    def start_logger(self) -> LogTable:
        """Make Logger.process_inputs() active against a fresh entry table."""
        entry = LogTable(0)
        self._monkeypatch.setattr(Logger, "entry", entry)
        self._monkeypatch.setattr(Logger, "running", True)
        return entry

    def enable_replay(self) -> None:
        self._monkeypatch.setattr(Logger, "replay_source", FakeReplaySource())


@pytest.fixture(autouse=True)
def tunable_env(monkeypatch):
    TunableRegistry.reset()
    env = TunableEnv(monkeypatch)
    TunableRegistry.register_backend("", env.backend)
    monkeypatch.setattr(Logger, "tunable_inputs", [])
    monkeypatch.setattr(Logger, "replay_source", None)
    monkeypatch.setattr(Logger, "running", False)
    yield env
    TunableRegistry.reset()
