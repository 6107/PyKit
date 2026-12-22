from wpilib import MatchState
from wpilib.simulation import DriverStationSim
from wpimath import Pose2d, Rotation2d, Translation2d

from pykit.inputs.loggableds import LoggedDriverStation
from pykit.inputs.loggablesystemstats import LoggedSystemStats
from pykit.logtable import LogTable


def test_driver_station_round_trips_through_real_sim_api():
    DriverStationSim.set_event_name("Beta Regional")
    DriverStationSim.set_match_number(7)
    DriverStationSim.set_replay_number(2)
    DriverStationSim.set_game_data("ABC")
    DriverStationSim.set_enabled(True)
    DriverStationSim.set_fms_attached(True)
    DriverStationSim.set_ds_attached(True)
    DriverStationSim.notify_new_data()

    table = LogTable(0)
    LoggedDriverStation.save_to_log(table)

    assert table.get("EventName", "") == "Beta Regional"
    assert table.get("MatchNumber", 0) == 7
    assert table.get("ReplayNumber", 0) == 2
    assert table.get("GameSpecificMessage", "") == "ABC"
    assert table.get("Enabled", False) is True
    assert table.get("FMSAttached", False) is True
    assert table.get("DSAttached", False) is True

    DriverStationSim.set_event_name("")
    DriverStationSim.set_match_number(0)
    DriverStationSim.notify_new_data()
    LoggedDriverStation.replay_from_log(table)
    DriverStationSim.notify_new_data()
    assert MatchState.get_event_name() == "Beta Regional"
    assert MatchState.get_match_number() == 7

    DriverStationSim.set_enabled(False)
    DriverStationSim.set_fms_attached(False)
    DriverStationSim.set_ds_attached(False)
    DriverStationSim.set_event_name("")
    DriverStationSim.set_match_number(0)
    DriverStationSim.set_replay_number(0)
    DriverStationSim.set_game_data("")
    DriverStationSim.notify_new_data()


def test_system_stats_use_only_beta_robot_controller_api():
    LoggedSystemStats.save_pass = 0
    LoggedSystemStats.last_nt_remote_ids = set()
    table = LogTable(0)
    LoggedSystemStats.save_to_table(table)

    assert (
        "SerialNumber" in table.get_all(False)
        or table.get("SerialNumber", None) is not None
    )
    assert table.get("BatteryVoltage", None) is not None
    assert table.get("RAMAvailable", None) is not None
    assert table.get("StorageAvailable", None) is not None
    assert table.get("BrownoutCount", None) is not None
    assert table.get("CPU/Utilization", None) is not None
    for removed in ("Comments", "RSLState", "3v3CurrentVolts"):
        assert table.get(removed, None) is None


def test_struct_values_still_log_with_beta_wpistruct():
    table = LogTable(0)
    pose = Pose2d(Translation2d(1.0, 2.0), Rotation2d(0.5))
    table.put("Pose", pose)
    value = table.get("Pose", None)
    assert isinstance(value, bytes)
    assert len(value) == 24
    assert [
        v.custom_type for k, v in table.get_all(False).items() if k.endswith("Pose")
    ] == ["struct:Pose2d"]
