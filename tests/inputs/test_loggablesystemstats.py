from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from pykit.inputs import loggablesystemstats as mod
from pykit.inputs.loggablesystemstats import LoggedSystemStats
from pykit.logtable import LogTable


@pytest.fixture(autouse=True)
def reset_state():
    LoggedSystemStats.save_pass = 0
    LoggedSystemStats.last_nt_remote_ids = set()
    yield
    LoggedSystemStats.save_pass = 0
    LoggedSystemStats.last_nt_remote_ids = set()


@pytest.fixture
def controller():
    with patch.object(mod, "RobotController") as rc:
        rc.get_serial_number.return_value = "ABC123"
        rc.get_comments.return_value = "hello"
        rc.get_team_number.return_value = 6107
        rc.is_sys_active.return_value = True
        rc.get_battery_voltage.return_value = 12.0
        rc.is_browned_out.return_value = False
        rc.get_comms_disable_count.return_value = 2
        rc.get_rsl_state.return_value = True
        rc.is_system_time_valid.return_value = True
        rc.get_cpu_temp.return_value = 40.0
        rc.get_enabled_3v3.return_value = True
        rc.get_voltage_3v3.return_value = 3.3
        rc.get_current_3v3.return_value = 0.5
        rc.get_fault_count_3v3.return_value = 0
        yield rc


@pytest.fixture
def nt():
    with patch.object(mod, "NetworkTableInstance") as inst:
        inst.get_default.return_value.get_connections.return_value = []
        yield inst.get_default.return_value


def conn(remote_id):
    return SimpleNamespace(remote_id=remote_id, remote_ip="10.0.0.2", remote_port=5810, protocol_version=0x0401)


def test_first_pass_logs_static_info_health_and_nt(controller, nt):
    table = LogTable(0)
    LoggedSystemStats.save_to_table(table)

    assert table.get("SerialNumber", None) == "ABC123"
    assert table.get("Comments", None) == "hello"
    assert table.get("TeamNumber", None) == 6107
    assert table.get("SystemActive", None) is True
    assert table.get("BatteryVoltage", None) == 12.0
    assert table.get("CommsDisabledCount", None) == 2
    assert table.get("CPU/Temperature", None) == 40.0
    assert table.get("3v3FaultCount", None) == 0
    assert table.get("Versions/PyKit", None)
    assert table.get("Versions/WPILib", None)
    nt.get_connections.assert_called_once()
    assert LoggedSystemStats.save_pass == 1


def test_intermediate_pass_logs_nothing(controller, nt):
    LoggedSystemStats.save_pass = 1
    table = MagicMock()
    LoggedSystemStats.save_to_table(table)
    table.put.assert_not_called()
    assert LoggedSystemStats.save_pass == 2


def test_health_sampled_on_199_but_static_info_not_repeated(controller, nt):
    LoggedSystemStats.save_pass = 199
    table = MagicMock()
    LoggedSystemStats.save_to_table(table)
    keys = [c.args[0] for c in table.put.call_args_list]
    assert "SystemActive" in keys
    assert "SerialNumber" not in keys
    nt.get_connections.assert_not_called()


def test_nt_connections_connect_then_disconnect(controller, nt):
    nt.get_connections.return_value = [conn("a"), conn("b")]
    table = LogTable(0)
    LoggedSystemStats.save_to_table(table)
    assert LoggedSystemStats.last_nt_remote_ids == {"a", "b"}
    assert table.get("NTClients/a/Connected", None) is True
    assert table.get("NTClients/a/IPAddress", None) == "10.0.0.2"
    assert table.get("NTClients/b/RemotePort", None) == 5810

    # next NT sample: "b" is gone, "a" is still there
    LoggedSystemStats.save_pass = 499
    nt.get_connections.return_value = [conn("a")]
    table2 = LogTable(1)
    LoggedSystemStats.save_to_table(table2)
    assert table2.get("NTClients/b/Connected", None) is False
    assert LoggedSystemStats.last_nt_remote_ids == {"a"}
