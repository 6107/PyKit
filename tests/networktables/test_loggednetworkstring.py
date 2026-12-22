"""Tests for LoggedNetworkString, backed by real tunables with an in-memory backend."""

import pytest

from pykit.logtable import LogTable
from pykit.networktables.loggednetworkstring import LoggedNetworkString


class TestDefaults:
    def test_default_is_empty_string(self):
        assert LoggedNetworkString("Key").value == ""

    @pytest.mark.parametrize(
        "default", ["", "Idle", "Team 6107 ロボット", "a/b c", "x" * 1000]
    )
    def test_explicit_default(self, default):
        assert LoggedNetworkString("Key", default).value == default

    def test_publishes_as_string(self, tunable_env):
        LoggedNetworkString("Match/GameData", "abc")
        assert tunable_env.backend.get_string("Match/GameData") == "abc"

    def test_leading_slash_removed(self, tunable_env):
        LoggedNetworkString("/Match/GameData", "abc")
        assert tunable_env.backend.get_string("Match/GameData") == "abc"


class TestUpdates:
    def test_setter_writes_through(self, tunable_env):
        text = LoggedNetworkString("Key", "a")
        text.value = "Running"
        assert text.value == "Running"
        assert tunable_env.backend.get_string("Key") == "Running"

    def test_operator_edit_seen_after_periodic(self, tunable_env):
        text = LoggedNetworkString("Key", "a")
        tunable_env.operator_set("Key", "Aggressive")
        assert text.value == "a"
        text.periodic()
        assert text() == "Aggressive"

    def test_unicode_round_trip(self):
        text = LoggedNetworkString("Key")
        text.value = "ロボット🤖"
        assert text.value == "ロボット🤖"


class TestLoggingAndReplay:
    def test_logs_string(self, tunable_env):
        entry = tunable_env.start_logger()
        LoggedNetworkString("Config/Strategy", "Default").periodic()
        assert entry.get("NetworkInputs/Config/Strategy", None) == "Default"

    def test_to_log_custom_prefix(self):
        table = LogTable(0)
        LoggedNetworkString("A", "v").to_log(table, "P")
        assert table.get("P/A", None) == "v"

    def test_replay_value_from_log(self, tunable_env):
        entry = tunable_env.start_logger()
        text = LoggedNetworkString("Key", "default")
        entry.put("NetworkInputs/Key", "from-log")
        tunable_env.enable_replay()
        text.periodic()
        assert text.value == "from-log"

    def test_from_log_missing_uses_default(self):
        text = LoggedNetworkString("Key", "fallback")
        text.value = "changed"
        text.from_log(LogTable(0), "NetworkInputs")
        assert text.value == "fallback"
