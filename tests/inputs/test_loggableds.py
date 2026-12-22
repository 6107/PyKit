from contextlib import ExitStack, contextmanager
from unittest.mock import MagicMock, patch

import pytest
from hal import AllianceStationID, RobotMode
from wpilib import Alliance, MatchType, POVDirection

from pykit.inputs import loggableds as mod
from pykit.inputs.loggableds import LoggedDriverStation
from pykit.logtable import LogTable


@contextmanager
def patch_ds(backend):
    # Match/robot state moved off DriverStationBackend in 2027; one mock serves all three.
    with ExitStack() as stack:
        for name in ("DriverStationBackend", "MatchState", "RobotState"):
            stack.enter_context(patch.object(mod, name, backend))
        yield


def make_backend(alliance=Alliance.RED, location=2, robot_mode=RobotMode.TELEOPERATED):
    ds = MagicMock()
    ds.JOYSTICK_PORTS = 2
    ds.get_alliance.return_value = alliance
    ds.get_location.return_value = location
    ds.get_event_name.return_value = "Event"
    ds.get_game_data.return_value = "ABC"
    ds.get_match_number.return_value = 7
    ds.get_replay_number.return_value = 1
    ds.get_match_type.return_value = MatchType.QUALIFICATION
    ds.get_match_time.return_value = 42.5
    ds.get_robot_mode.return_value = robot_mode
    ds.is_enabled.return_value = True
    ds.get_opmode.return_value = 5
    ds.is_e_stopped.return_value = False
    ds.is_fms_attached.return_value = True
    ds.is_ds_attached.return_value = True
    ds.get_joystick_name.return_value = "  Pad  "
    ds.get_joystick_gamepad_type.return_value = 3
    ds.get_joystick_is_gamepad.return_value = True
    ds.get_stick_buttons_available.return_value = 0b111
    ds.get_stick_buttons_maximum_index.return_value = 2
    ds.get_stick_buttons.return_value = 0b101
    ds.get_stick_povs_available.return_value = 1
    ds.get_stick_povs_maximum_index.return_value = 0
    ds.get_stick_pov.return_value = POVDirection.UP
    ds.get_stick_axes_available.return_value = 0b11
    ds.get_stick_axes_maximum_index.return_value = 1
    ds.get_stick_axis.side_effect = lambda i, j: 0.25 * (j + 1)
    return ds


@pytest.mark.parametrize(
    "alliance,location,expected",
    [
        (Alliance.RED, 2, 2),
        (Alliance.BLUE, 2, 5),
        (None, 2, 0),
        (Alliance.RED, None, 0),
    ],
)
def test_save_alliance_station_encoding(alliance, location, expected):
    table = LogTable(0)
    with patch_ds(make_backend(alliance, location)):
        LoggedDriverStation.save_to_log(table)
    assert table.get("AllianceStation", None) == expected


def test_save_match_mode_and_joystick_data():
    table = LogTable(0)
    with patch_ds(make_backend(robot_mode=RobotMode.AUTONOMOUS)):
        LoggedDriverStation.save_to_log(table)

    assert table.get("EventName", None) == "Event"
    assert table.get("GameSpecificMessage", None) == "ABC"
    assert table.get("MatchNumber", None) == 7
    assert table.get("MatchTime", None) == 42.5
    assert table.get("Autonomous", None) is True
    assert table.get("Teleop", None) is False
    assert table.get("Utility", None) is False
    assert table.get("FMSAttached", None) is True
    assert table.get("Joystick0/Name", None) == "Pad"
    assert table.get("Joystick0/ButtonCount", None) == 3
    assert table.get("Joystick0/ButtonValues", None) == 0b101
    assert table.get("Joystick1/POVs", None) == [POVDirection.UP.value]
    assert table.get("Joystick1/AxisValues", None) == [0.25, 0.5]


def test_save_game_data_none_becomes_empty_string():
    backend = make_backend()
    backend.get_game_data.return_value = None
    table = LogTable(0)
    with patch_ds(backend):
        LoggedDriverStation.save_to_log(table)
    assert table.get("GameSpecificMessage", None) == ""


def test_replay_round_trip_restores_sim_state():
    table = LogTable(0)
    backend = make_backend(
        alliance=Alliance.BLUE, location=1, robot_mode=RobotMode.AUTONOMOUS
    )
    with patch_ds(backend):
        LoggedDriverStation.save_to_log(table)

    sim = MagicMock()
    with patch.object(mod, "DriverStationSim", sim), patch_ds(backend):
        LoggedDriverStation.replay_from_log(table)

    sim.set_alliance_station_id.assert_called_once_with(AllianceStationID.BLUE_1)
    sim.set_event_name.assert_called_once_with("Event")
    sim.set_match_type.assert_called_once_with(MatchType.QUALIFICATION)
    sim.set_robot_mode.assert_called_once_with(RobotMode.AUTONOMOUS)
    sim.set_enabled.assert_called_once_with(True)
    sim.set_joystick_buttons_maximum_index.assert_any_call(0, 2)
    sim.set_joystick_button.assert_any_call(0, 0, True)
    sim.set_joystick_button.assert_any_call(0, 1, False)
    sim.set_joystick_button.assert_any_call(0, 2, True)
    sim.set_joystick_pov.assert_any_call(1, 0, POVDirection.UP)
    sim.set_joystick_axis.assert_any_call(1, 1, 0.5)
    sim.notify_new_data.assert_called_once()


def test_replay_defaults_for_empty_table():
    sim = MagicMock()
    with patch.object(mod, "DriverStationSim", sim), patch_ds(make_backend()):
        LoggedDriverStation.replay_from_log(LogTable(0))

    sim.set_alliance_station_id.assert_called_once_with(AllianceStationID.RED_1)
    sim.set_match_time.assert_called_once_with(-1.0)
    sim.set_robot_mode.assert_called_once_with(RobotMode.UNKNOWN)
    sim.set_joystick_buttons_maximum_index.assert_any_call(0, 0)
    sim.set_joystick_button.assert_not_called()
    sim.set_joystick_pov.assert_not_called()
    sim.set_joystick_axis.assert_not_called()
    sim.notify_new_data.assert_not_called()
