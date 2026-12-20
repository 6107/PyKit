"""Tests for LoggedNetworkValue shared behavior, using real tunables with an in-memory backend."""

import pytest

from pykit.logger import Logger
from pykit.logtable import LogTable
from pykit.networktables.loggednetworkinput import LoggedNetworkInput
from pykit.networktables.loggednetworknumber import LoggedNetworkNumber
from pykit.networktables.loggednetworkvalue import LoggedNetworkValue


class TestInitialization:
    def test_base_class_requires_publish_override(self):
        with pytest.raises(NotImplementedError):
            LoggedNetworkValue("Key", 1)

    def test_is_logged_network_input(self):
        assert isinstance(LoggedNetworkNumber("Key"), LoggedNetworkInput)

    def test_registers_with_logger(self):
        value = LoggedNetworkNumber("Key")
        assert value in Logger.tunable_inputs

    def test_initial_value_is_default(self):
        assert LoggedNetworkNumber("Key", 4.5).value == 4.5

    def test_publishes_default_to_backend(self, tunable_env):
        LoggedNetworkNumber("Shooter/Speed", 4.5)
        assert tunable_env.backend.get_double("Shooter/Speed") == 4.5

    def test_leading_slash_is_removed_from_published_name(self, tunable_env):
        LoggedNetworkNumber("/Shooter/Speed", 2.0)
        assert tunable_env.backend.get_double("Shooter/Speed") == 2.0


class TestAccess:
    def test_call_returns_value(self):
        value = LoggedNetworkNumber("Key", 3.0)
        assert value() == 3.0

    def test_setter_updates_cached_value_and_tunable(self, tunable_env):
        value = LoggedNetworkNumber("Key", 1.0)
        value.value = 9.0
        assert value.value == 9.0
        assert tunable_env.backend.get_double("Key") == 9.0

    def test_set_default_does_not_change_current_value(self):
        value = LoggedNetworkNumber("Key", 1.0)
        value.set_default(5.0)
        assert value.value == 1.0

    def test_set_default_is_used_when_log_entry_missing(self):
        value = LoggedNetworkNumber("Key", 1.0)
        value.set_default(5.0)
        value.from_log(LogTable(0), "NetworkInputs")
        assert value.value == 5.0


class TestPeriodic:
    def test_picks_up_operator_edit(self, tunable_env):
        value = LoggedNetworkNumber("Key", 1.0)
        tunable_env.operator_set("Key", 7.5)
        assert value.value == 1.0  # not visible until periodic()
        value.periodic()
        assert value.value == 7.5

    def test_logs_value_under_prefix_when_running(self, tunable_env):
        entry = tunable_env.start_logger()
        value = LoggedNetworkNumber("Drive/MaxSpeed", 2.0)
        value.periodic()
        assert entry.get("NetworkInputs/Drive/MaxSpeed", None) == 2.0

    def test_does_not_log_when_logger_not_running(self):
        value = LoggedNetworkNumber("Key", 2.0)
        value.periodic()  # must not raise
        assert Logger.entry.get("NetworkInputs/Key", None) is None

    def test_replay_restores_value_from_log_and_ignores_tunable(self, tunable_env):
        entry = tunable_env.start_logger()
        value = LoggedNetworkNumber("Key", 1.0)
        entry.put("NetworkInputs/Key", 12.0)
        tunable_env.enable_replay()
        tunable_env.operator_set("Key", 99.0)
        value.periodic()
        assert value.value == 12.0

    def test_replay_missing_entry_falls_back_to_default(self, tunable_env):
        tunable_env.start_logger()
        value = LoggedNetworkNumber("Key", 1.5)
        tunable_env.enable_replay()
        value.periodic()
        assert value.value == 1.5


class TestLogging:
    def test_to_log_uses_prefix_and_key(self):
        table = LogTable(0)
        LoggedNetworkNumber("A/B", 3.0).to_log(table, "Custom")
        assert table.get("Custom/A/B", None) == 3.0

    def test_to_log_strips_leading_slash_from_key(self):
        table = LogTable(0)
        LoggedNetworkNumber("/A/B", 3.0).to_log(table, "NetworkInputs")
        assert table.get("NetworkInputs/A/B", None) == 3.0

    def test_from_log_reads_value(self):
        table = LogTable(0)
        table.put("NetworkInputs/A", 8.0)
        value = LoggedNetworkNumber("A", 1.0)
        value.from_log(table, "NetworkInputs")
        assert value.value == 8.0

    def test_instance_prefix_override_is_used_by_periodic(self, tunable_env):
        entry = tunable_env.start_logger()
        value = LoggedNetworkNumber("A", 1.0)
        value.prefix = "Other"
        value.periodic()
        assert entry.get("Other/A", None) == 1.0
