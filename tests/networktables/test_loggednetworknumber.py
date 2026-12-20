"""Tests for LoggedNetworkNumber, backed by real tunables with an in-memory backend."""

import math

import pytest

from pykit.logtable import LogTable
from pykit.networktables.loggednetworknumber import LoggedNetworkNumber


class TestDefaults:
    def test_default_is_zero(self):
        assert LoggedNetworkNumber("Key").value == 0.0

    @pytest.mark.parametrize("default", [0.0, 1.5, -3.25, 1e9, -1e-9])
    def test_explicit_default(self, default):
        assert LoggedNetworkNumber("Key", default).value == default

    def test_integer_default_is_coerced_to_float(self, tunable_env):
        number = LoggedNetworkNumber("Key", 3)
        assert isinstance(number.value, float)
        assert tunable_env.backend.get_double("Key") == 3.0

    def test_publishes_as_double(self, tunable_env):
        LoggedNetworkNumber("Key", 2.5)
        assert tunable_env.backend.get_value("Key") == 2.5


class TestUpdates:
    def test_setter_coerces_int(self):
        number = LoggedNetworkNumber("Key")
        number.value = 4
        assert number.value == 4.0
        assert isinstance(number.value, float)

    def test_setter_writes_through(self, tunable_env):
        number = LoggedNetworkNumber("Key")
        number.value = -8.5
        assert tunable_env.backend.get_double("Key") == -8.5

    def test_operator_edit_seen_after_periodic(self, tunable_env):
        number = LoggedNetworkNumber("Key", 1.0)
        tunable_env.operator_set("Key", 6.0)
        number.periodic()
        assert number() == 6.0

    def test_nan_and_infinity_round_trip(self):
        number = LoggedNetworkNumber("Key")
        number.value = math.inf
        assert number.value == math.inf
        number.value = math.nan
        assert math.isnan(number.value)

    def test_duplicate_key_does_not_raise(self):
        first = LoggedNetworkNumber("Key", 1.0)
        second = LoggedNetworkNumber("Key", 2.0)
        assert first.value == 1.0
        assert second.value == 2.0


class TestLoggingAndReplay:
    def test_logs_float(self, tunable_env):
        entry = tunable_env.start_logger()
        number = LoggedNetworkNumber("Arm/Angle", 30.0)
        number.periodic()
        assert entry.get("NetworkInputs/Arm/Angle", None) == 30.0

    def test_slash_key_logs_without_double_slash(self, tunable_env):
        entry = tunable_env.start_logger()
        LoggedNetworkNumber("/Arm/Angle", 30.0).periodic()
        assert entry.get("NetworkInputs/Arm/Angle", None) == 30.0

    def test_replay_value_from_log(self, tunable_env):
        entry = tunable_env.start_logger()
        number = LoggedNetworkNumber("Arm/Angle", 30.0)
        entry.put("NetworkInputs/Arm/Angle", 45.0)
        tunable_env.enable_replay()
        number.periodic()
        assert number.value == 45.0

    def test_from_log_missing_uses_default(self):
        number = LoggedNetworkNumber("Key", 2.0)
        number.from_log(LogTable(0), "NetworkInputs")
        assert number.value == 2.0
