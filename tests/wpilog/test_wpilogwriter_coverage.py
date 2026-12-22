"""Coverage-oriented tests for WPILOGWriter using a recording fake log."""

import datetime
import logging
import os
from unittest.mock import patch

import pytest

from pykit.logtable import LogTable
from pykit.logvalue import LogValue
from pykit.wpilog import wpilogwriter as mod
from pykit.wpilog.wpilogwriter import ASCOPE_FILENAME, WPILOGWriter


class FakeLog:
    def __init__(self, *args):
        self.args = args
        self.calls = []
        self.next_id = 1
        self.stopped = False

    def start(self, name, type_str, metadata, ts):
        self.calls.append(("start", name, type_str, metadata, ts))
        self.next_id += 1
        return self.next_id

    def flush(self):
        self.calls.append(("flush",))

    def stop(self):
        self.stopped = True

    def set_filename(self, name):
        self.calls.append(("set_filename", name))

    def set_metadata(self, entry_id, metadata, ts):
        self.calls.append(("set_metadata", entry_id, metadata, ts))

    def __getattr__(self, name):
        if name.startswith("append_"):

            def rec(entry_id, value, ts):
                self.calls.append((name, entry_id, value, ts))

            return rec
        raise AttributeError(name)

    def names(self, prefix):
        return [c for c in self.calls if c[0].startswith(prefix)]


@pytest.fixture
def sim(monkeypatch):
    monkeypatch.setattr(mod.RobotBase, "is_simulation", staticmethod(lambda: True))
    monkeypatch.setattr(mod, "DataLogWriter", FakeLog)
    monkeypatch.setattr(mod, "DataLogBackgroundWriter", FakeLog)


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setattr(mod.RobotBase, "is_simulation", staticmethod(lambda: False))
    monkeypatch.setattr(mod, "DataLogWriter", FakeLog)
    monkeypatch.setattr(mod, "DataLogBackgroundWriter", FakeLog)


def make_table(ts=1000, **values):
    t = LogTable(ts)
    for k, v in values.items():
        t.put(k, v)
    return t


def test_init_default_sim(sim):
    w = WPILOGWriter()
    assert w.folder == os.path.abspath("pyLogs")
    assert w.auto_rename
    assert w.filename == f"pykit_{w.random_identifier}.wpilog"


def test_init_default_real(real):
    w = WPILOGWriter()
    assert w.folder == os.path.abspath("/U/logs")


def test_init_filename_only(sim, tmp_path):
    w = WPILOGWriter(str(tmp_path / "x.wpilog"))
    assert w.folder == str(tmp_path)
    assert w.filename == "x.wpilog"
    assert not w.auto_rename


def test_init_path_only(sim, tmp_path):
    w = WPILOGWriter(path=str(tmp_path))
    assert w.folder == str(tmp_path)
    assert w.auto_rename


def test_init_path_and_filename(sim, tmp_path):
    w = WPILOGWriter(os.path.join("sub", "x.wpilog"), str(tmp_path))
    assert w.folder == str(tmp_path / "sub")
    assert w.filename == "x.wpilog"


def test_start_creates_folder_and_background(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path / "new"))
    w.start()
    assert os.path.isdir(tmp_path / "new")
    assert w.is_open
    assert isinstance(w.log, FakeLog)
    assert w.log.args[:3] == (w.folder, "a.wpilog", mod.DEFAULT_FLUSH_PERIOD)
    assert w.log.calls[0][1] == w.timestamp_key
    assert w.entry_ids == {} and w.log_match_text == "" and w.log_date is None


def test_start_foreground_overwrites_existing(sim, tmp_path, caplog):
    f = tmp_path / "a.wpilog"
    f.write_text("old")
    w = WPILOGWriter(str(f))
    with caplog.at_level(logging.WARNING):
        w.start(background=False)
    assert not f.exists()
    assert "overwriting" in caplog.text
    assert w.log.args[0] == str(f)


def test_start_makedirs_permission_error(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path / "nope"))
    with patch.object(mod.os, "makedirs", side_effect=PermissionError("no")):
        w.start()
    assert not w.is_open


def test_start_open_permission_error(sim, tmp_path, monkeypatch):
    def boom(*a):
        raise PermissionError("no")

    monkeypatch.setattr(mod, "DataLogBackgroundWriter", boom)
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    assert not w.is_open
    monkeypatch.setattr(mod, "DataLogWriter", boom)
    w.start(background=False)
    assert not w.is_open


def test_put_table_when_closed_noop(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.put_table(make_table(x=1))  # no log attribute; must not raise


def test_end_when_closed_noop(sim, tmp_path):
    WPILOGWriter("a.wpilog", str(tmp_path)).end()


def test_end_foreground_stops(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start(background=False)
    log = w.log
    w.end()
    assert log.stopped and not w.is_open


def test_end_background_releases_log(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    w.end()
    assert not hasattr(w, "log") or "log" not in w.__dict__


def test_end_replay_writes_ascope_file(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path / "logs"))
    w.start()
    with (
        patch.object(mod.Logger, "is_replay", return_value=True),
        patch.object(mod, "gettempdir", return_value=str(tmp_path)),
    ):
        w.end()
    content = (tmp_path / ASCOPE_FILENAME).read_text(encoding="utf-8")
    assert content == os.path.abspath(os.path.join(w.folder, "a.wpilog"))


def test_end_replay_missing_tempdir(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    with (
        patch.object(mod.Logger, "is_replay", return_value=True),
        patch.object(mod, "gettempdir", return_value=str(tmp_path / "missing")),
    ):
        w.end()
    assert not w.is_open


ALL_TYPES = [
    ("raw", b"\x01\x02", "append_raw"),
    ("bool", True, "append_boolean"),
    ("int", 5, "append_integer"),
    ("float", 1.5, "append_double"),
    ("str", "hi", "append_string"),
    ("bools", [True, False], "append_boolean_array"),
    ("ints", [1, 2], "append_integer_array"),
    ("doubles", [1.5, 2.5], "append_double_array"),
    ("strs", ["a", "b"], "append_string_array"),
]


@pytest.mark.parametrize("name,value,method", ALL_TYPES)
def test_put_table_writes_each_type(sim, tmp_path, name, value, method):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start(background=False)
    w.put_table(make_table(**{name: value}))
    appended = [c for c in w.log.names(method) if c[1] == w.entry_ids[f"/{name}"]]
    assert len(appended) == 1
    assert appended[0][2] == value
    assert appended[0][1] == w.entry_ids[f"/{name}"]
    assert w.log.names("flush")  # foreground flushes each cycle


def test_put_table_float_type_writes_float(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    t = LogTable(5)
    t.put_value("/f", LogValue.with_type(LogValue.LoggableType.Float, 2.5))
    t.put_value("/fa", LogValue.with_type(LogValue.LoggableType.FloatArray, [1.5]))
    w.put_table(t)
    assert w.log.names("append_float")[0][2] == 2.5
    assert w.log.names("append_float_array")[0][2] == [1.5]
    assert not w.log.names("flush")  # background mode doesn't flush per cycle


def test_put_table_change_detection(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    w.put_table(make_table(1000, a=1, b=2))
    w.put_table(make_table(2000, a=1, b=3))
    ints = [c for c in w.log.names("append_integer") if c[1] == w.entry_ids["/a"]]
    assert len(ints) == 1
    bs = [c for c in w.log.names("append_integer") if c[1] == w.entry_ids["/b"]]
    assert [c[2] for c in bs] == [2, 3]
    assert len(w.log.names("start")) == 3  # timestamp + a + b


def test_put_table_type_change_skipped(sim, tmp_path, caplog):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    w.put_table(make_table(1000, a=1))
    w.entry_types["/a"] = LogValue.LoggableType.Double
    w.last_table = make_table(1000, a=1)
    before = len(w.log.calls)
    with caplog.at_level(logging.WARNING):
        w.put_table(make_table(2000, a=1))
    assert "changed from" in caplog.text
    assert not [
        c
        for c in w.log.calls[before:]
        if c[0] == "append_integer" and c[1] == w.entry_ids["/a"]
    ]


def test_put_table_units(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    t = LogTable(1)
    t.put("v", 1.0, unit="m")
    w.put_table(t)
    assert w.entry_units["/v"] == "m"
    start = [c for c in w.log.names("start") if c[1] == "/v"][0]
    assert "m" in start[3]
    assert not w.log.names("set_metadata")

    t2 = LogTable(2)
    t2.put("v", 2.0, unit="s")
    w.put_table(t2)
    assert w.log.names("set_metadata")
    assert w.entry_units["/v"] == "s"

    t3 = LogTable(3)
    t3.put("v", 3.0, unit="s")
    w.put_table(t3)
    assert len(w.log.names("set_metadata")) == 1


def test_put_table_new_entry_without_unit_keeps_units_empty(sim, tmp_path):
    w = WPILOGWriter("a.wpilog", str(tmp_path))
    w.start()
    w.put_table(make_table(1, a=1))
    assert w.entry_units == {}


def fixed_clock(monkeypatch, values):
    it = iter(values)
    monkeypatch.setattr(
        mod.RobotController, "get_monotonic_time", staticmethod(lambda: next(it))
    )


def test_rename_sim_with_match_and_event(sim, tmp_path, monkeypatch):
    w = WPILOGWriter(path=str(tmp_path))
    w.start()
    fixed_clock(monkeypatch, [1e9, 2e9])
    t = make_table(
        1,
        **{},
    )
    t.put("DriverStation/FMSAttached", True)
    t.put("DriverStation/MatchType", 2)
    t.put("DriverStation/MatchNumber", 42)
    t.put("DriverStation/EventName", "My Event")
    fake_now = datetime.datetime(2026, 1, 2, 3, 4, 5)
    with patch.object(mod.datetime, "datetime") as dt:
        dt.now.return_value = fake_now
        w.put_table(t)  # first call only records the attach time
        assert w.log_date is None
        w.put_table(t)
    assert w.filename == "pykit_20260102_030405_my_event_q42.wpilog"
    assert ("set_filename", w.filename) in w.log.calls
    assert w.log_match_text == "q42"
    # Once log_date is set no further renaming happens
    w.put_table(t)
    assert len(w.log.names("set_filename")) == 2  # random-id name first, then dated


@pytest.mark.parametrize("mtype,prefix", [(1, "p"), (2, "q"), (3, "e")])
def test_match_prefixes(sim, tmp_path, mtype, prefix):
    w = WPILOGWriter(path=str(tmp_path))
    w.start()
    t = LogTable(1)
    t.put("DriverStation/FMSAttached", True)
    t.put("DriverStation/MatchType", mtype)
    t.put("DriverStation/MatchNumber", 7)
    w.put_table(t)
    assert w.log_match_text == f"{prefix}7"


def test_rename_foreground_renames_file(sim, tmp_path, monkeypatch):
    w = WPILOGWriter(path=str(tmp_path))
    w.start(background=False)
    old = tmp_path / w.filename
    old.write_text("x")
    fixed_clock(monkeypatch, [1e9])
    t = LogTable(1)
    t.put("DriverStation/FMSAttached", True)
    t.put("DriverStation/EventName", "Evt")
    w.put_table(t)
    assert not old.exists()
    assert (tmp_path / w.filename).exists()
    assert (
        w.filename.endswith(".wpilog")
        and w.filename != f"pykit_{w.random_identifier}.wpilog"
    )


def test_no_rename_when_filename_given(sim, tmp_path):
    w = WPILOGWriter("fixed.wpilog", str(tmp_path))
    w.start()
    w.put_table(LogTable(1))
    assert w.filename == "fixed.wpilog"
    assert not w.log.names("set_filename")


def test_real_robot_ds_attach_logic(real, tmp_path, monkeypatch):
    w = WPILOGWriter(path=str(tmp_path))
    w.start()
    ident = w.random_identifier
    fixed_clock(monkeypatch, [10e9, 12e9, 16e9])

    def attached(ts):
        t = LogTable(ts)
        t.put("DriverStation/DSAttached", True)
        t.put("SystemStats/EpochTimeValid", True)
        return t

    # First attach records time; log_date stays unset; name uses random id
    w.put_table(attached(1))
    assert w.ds_attached_time == 10
    assert w.log_date is None
    assert w.filename == f"pykit_{ident}.wpilog"
    # Within 5 s: still waiting
    w.put_table(attached(2))
    assert w.log_date is None
    # More than 5 s: date assigned and file renamed
    w.put_table(attached(3))
    assert w.log_date is not None
    assert w.filename.startswith("pykit_2") and w.filename != f"pykit_{ident}.wpilog"

    # Detach resets the timer
    w2 = WPILOGWriter(path=str(tmp_path))
    w2.start()
    w2.ds_attached_time = 5
    w2.put_table(LogTable(1))
    assert w2.ds_attached_time == 0


def test_real_robot_requires_valid_time(real, tmp_path):
    w = WPILOGWriter(path=str(tmp_path))
    w.start()
    t = LogTable(1)
    t.put("DriverStation/DSAttached", True)
    w.put_table(t)
    assert w.ds_attached_time == 0
