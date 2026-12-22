from unittest.mock import MagicMock, patch

import pytest
from wpilib import CANPort, PowerDistribution

from pykit.inputs import loggablepowerdistribution as mod
from pykit.inputs.loggablepowerdistribution import LoggedPowerDistribution
from pykit.logtable import LogTable


@pytest.fixture(autouse=True)
def reset_singleton():
    LoggedPowerDistribution.instance = None
    yield
    LoggedPowerDistribution.instance = None


@pytest.fixture
def fake_pd():
    with patch.object(mod, "PowerDistribution") as cls:
        cls.ModuleType = PowerDistribution.ModuleType
        yield cls


def test_init_stores_config_and_creates_distribution(fake_pd):
    pd = LoggedPowerDistribution(5, PowerDistribution.ModuleType.CTRE, CANPort.CAN_S0)
    assert pd.module_id == 5
    assert pd.module_type == PowerDistribution.ModuleType.CTRE
    assert pd.can_port == CANPort.CAN_S0
    fake_pd.assert_called_once_with(
        CANPort.CAN_S0, 5, PowerDistribution.ModuleType.CTRE
    )
    assert pd.distribution is fake_pd.return_value


def test_get_instance_is_singleton_with_defaults(fake_pd):
    first = LoggedPowerDistribution.get_instance()
    assert LoggedPowerDistribution.get_instance() is first
    assert first.module_id == 1
    assert first.module_type == PowerDistribution.ModuleType.REV
    fake_pd.assert_called_once()


def test_save_to_table_logs_all_values(fake_pd):
    dist = fake_pd.return_value
    dist.get_voltage.return_value = 12.5
    dist.get_total_current.return_value = 30.0
    dist.get_total_power.return_value = 375.0
    dist.get_total_energy.return_value = 10.0
    dist.get_temperature.return_value = 33.0
    dist.get_num_channels.return_value = 3
    dist.get_current.side_effect = [1.0, 2.0, 3.0]

    table = LogTable(0)
    LoggedPowerDistribution().save_to_table(table)

    assert table.get("Voltage", None) == 12.5
    assert table.get("TotalCurrent", None) == 30.0
    assert table.get("TotalPower", None) == 375.0
    assert table.get("TotalEnergy", None) == 10.0
    assert table.get("Temperature", None) == 33.0
    assert table.get("ChannelCurrentsList", None) == [1.0, 2.0, 3.0]
    assert table.get("ChannelCurrentsTotal", None) == 6.0


def test_save_to_table_swallows_hardware_exceptions(fake_pd):
    fake_pd.return_value.get_voltage.side_effect = RuntimeError("FMS")
    table = MagicMock()
    LoggedPowerDistribution().save_to_table(table)
    table.put.assert_not_called()
