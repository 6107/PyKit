import pytest

from pykit.logtable import LogTable
from pykit.wpilog import usbdriveutil
from pykit.wpilog.wpilogwriter import WPILOGWriter
from tests.wpilog.test_wpilogwriter_coverage import (
    make_table,  # noqa: F401  (shared fake log fixtures)
    sim,  # noqa: F401
)


@pytest.mark.parametrize(
    ("real", "path", "expected"),
    [
        (True, "/u/logs", "/U/logs"),
        (True, "/v", "/V"),
        (True, "/U/logs", "/U/logs"),
        (True, "/Users/x", "/Users/x"),
        (True, "/home/x", "/home/x"),
        (False, "/u/logs", "/u/logs"),
    ],
)
def test_normalize_usb_path(monkeypatch, real, path, expected):
    monkeypatch.setattr(usbdriveutil.RobotBase, "is_real", staticmethod(lambda: real))
    assert usbdriveutil.normalize_usb_path(path) == expected


def test_usb_prefix_none_path(monkeypatch):
    monkeypatch.setattr(usbdriveutil.RobotBase, "is_real", staticmethod(lambda: True))
    assert usbdriveutil.get_usb_drive_prefix(None) is None


def test_no_match_text_without_fms(sim, tmp_path):
    w = WPILOGWriter(path=str(tmp_path))
    w.start()
    t = LogTable(1)
    t.put("DriverStation/MatchType", 2)
    t.put("DriverStation/MatchNumber", 5)
    t.put("DriverStation/EventName", "Evt")
    w.put_table(t)
    assert w.log_match_text == ""
    assert w.log_event_text == ""
    assert "evt" not in w.filename


def test_rename_follows_match_changes_after_date_set(sim, tmp_path):
    w = WPILOGWriter(path=str(tmp_path))
    w.start()

    def fms_table(match_type, number):
        t = LogTable(1)
        t.put("DriverStation/FMSAttached", True)
        t.put("DriverStation/EventName", "Evt")
        t.put("DriverStation/MatchType", match_type)
        t.put("DriverStation/MatchNumber", number)
        return t

    w.put_table(fms_table(1, 1))
    w.put_table(fms_table(1, 1))
    assert w.log_date is not None
    assert w.filename.endswith("_evt_p1.wpilog")

    w.put_table(fms_table(2, 3))
    assert w.filename.endswith("_evt_q3.wpilog")


def _as_robot(monkeypatch):
    from pykit.wpilog import wpilogwriter

    monkeypatch.setattr(
        wpilogwriter.RobotBase, "is_simulation", staticmethod(lambda: False)
    )


def test_default_path_robot_used_on_robot(monkeypatch, tmp_path):
    _as_robot(monkeypatch)
    monkeypatch.setattr(WPILOGWriter, "default_path_robot", str(tmp_path / "robot"))
    assert WPILOGWriter().folder == str(tmp_path / "robot")


def test_legacy_default_path_rio_still_honored(monkeypatch, tmp_path):
    _as_robot(monkeypatch)
    monkeypatch.setattr(WPILOGWriter, "default_path_rio", str(tmp_path / "rio"))
    assert WPILOGWriter().folder == str(tmp_path / "rio")


def test_default_path_robot_wins_over_legacy(monkeypatch, tmp_path):
    _as_robot(monkeypatch)
    monkeypatch.setattr(WPILOGWriter, "default_path_robot", str(tmp_path / "robot"))
    monkeypatch.setattr(WPILOGWriter, "default_path_rio", str(tmp_path / "rio"))
    assert WPILOGWriter().folder == str(tmp_path / "robot")
