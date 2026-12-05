"""Tests for LoggedNetworkBoolean, backed by real tunables with an in-memory backend."""

import pytest

from pykit.logtable import LogTable
from pykit.networktables.loggednetworkboolean import LoggedNetworkBoolean


class TestDefaults:
    def test_default_is_false(self):
        assert LoggedNetworkBoolean("Key").value is False

    @pytest.mark.parametrize("default", [True, False])
    def test_explicit_default(self, default):
        assert LoggedNetworkBoolean("Key", default).value is default

    def test_publishes_as_boolean(self, tunable_env):
        LoggedNetworkBoolean("Intake/Enabled", True)
        assert tunable_env.backend.get_bool("Intake/Enabled") is True

    def test_leading_slash_removed(self, tunable_env):
        LoggedNetworkBoolean("/Intake/Enabled", True)
        assert tunable_env.backend.get_bool("Intake/Enabled") is True


class TestUpdates:
    def test_setter_writes_through(self, tunable_env):
        flag = LoggedNetworkBoolean("Key", False)
        flag.value = True
        assert flag.value is True
        assert tunable_env.backend.get_bool("Key") is True

    def test_operator_toggle_seen_after_periodic(self, tunable_env):
        flag = LoggedNetworkBoolean("Key", False)
        tunable_env.operator_set("Key", True)
        assert flag.value is False
        flag.periodic()
        assert flag() is True

    def test_call_matches_value(self):
        flag = LoggedNetworkBoolean("Key", True)
        assert flag() == flag.value


class TestLoggingAndReplay:
    def test_logs_boolean(self, tunable_env):
        entry = tunable_env.start_logger()
        LoggedNetworkBoolean("Debug/Enabled", True).periodic()
        assert entry.get("NetworkInputs/Debug/Enabled", None) is True

    def test_to_log_custom_prefix(self):
        table = LogTable(0)
        LoggedNetworkBoolean("A", True).to_log(table, "P")
        assert table.get("P/A", None) is True

    def test_replay_value_from_log_overrides_tunable(self, tunable_env):
        entry = tunable_env.start_logger()
        flag = LoggedNetworkBoolean("Key", False)
        entry.put("NetworkInputs/Key", True)
        tunable_env.enable_replay()
        tunable_env.operator_set("Key", False)
        flag.periodic()
        assert flag.value is True

    def test_from_log_missing_uses_default(self):
        flag = LoggedNetworkBoolean("Key", True)
        flag.value = False
        flag.from_log(LogTable(0), "NetworkInputs")
        assert flag.value is True
