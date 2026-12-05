"""Tests for the deprecated pre-2027 camelCase aliases."""

import importlib
import sys
from unittest.mock import MagicMock, patch

import pytest

import pykit
from pykit._compat import add_aliases, resolve_hook
from pykit.logdatareceiver import LogDataReceiver
from pykit.loggedrobot import LoggedRobot
from pykit.logger import Logger
from pykit.logtable import LogTable


def test_logtable_getters_forward():
    table = LogTable(0)
    table.put("a", 3)
    assert table.getInteger("a", 0) == 3
    assert table.getBoolean("missing", True) is True


def test_classmethod_alias_forwards():
    class Sample:
        @classmethod
        def new_name(cls, value):
            return (cls, value)

    add_aliases(Sample, {"oldName": "new_name"})
    assert Sample.oldName(5) == (Sample, 5)


LOGGER_ALIASES = {
    "startReciever": "start_receiver",
    "setReplaySource": "set_replay_source",
    "isReplay": "is_replay",
    "recordOutput": "record_output",
    "recordMetadata": "record_metadata",
    "processInputs": "process_inputs",
    "addDataReciever": "add_data_receiver",
    "addDataReceiver": "add_data_receiver",
    "registerDashboardInput": "register_tunable_input",
    "getTimestamp": "get_timestamp",
    "periodicBeforeUser": "periodic_before_user",
    "periodicAfterUser": "periodic_after_user",
    "queueConsoleLine": "queue_console_line",
    "drainConsole": "drain_console",
}


@pytest.mark.parametrize(("old", "new"), LOGGER_ALIASES.items())
def test_logger_alias_forwards(old, new):
    with patch.object(Logger, new, return_value="sentinel") as target:
        assert getattr(Logger, old)(1, key="x") == "sentinel"
    target.assert_called_once_with(1, key="x")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("startCompetition", "start_competition"),
        ("endCompetition", "end_competition"),
        ("printOverrunMessage", "report_loop_overrun"),
    ],
)
def test_logged_robot_method_aliases_forward(old, new):
    robot = MagicMock()
    robot_method = getattr(robot, new)
    robot_method.return_value = "sentinel"
    assert LoggedRobot.__dict__[old](robot, 2) == "sentinel"
    robot_method.assert_called_once_with(2)


def test_resolve_hook_prefers_new_name():
    class Both:
        def put_table(self, table):
            return "new"

        def putTable(self, table):  # noqa: N802
            return "old"

    assert resolve_hook(Both(), "put_table", "putTable")(None) == "new"


def test_resolve_hook_falls_back_to_old_name():
    class Old:
        def putTable(self, table):  # noqa: N802
            return "old"

    hook = resolve_hook(Old(), "put_table", "putTable")
    assert hook(None) == "old"


def test_resolve_hook_missing_returns_none():
    assert resolve_hook(object(), "put_table", "putTable") is None


def test_process_inputs_supports_legacy_inputs_class():
    class LegacyInputs:
        def toLog(self, table, prefix):  # noqa: N802
            table.put(f"{prefix}/x", 1)

        def fromLog(self, table, prefix):  # noqa: N802
            pass

    table = LogTable(0)
    saved = (Logger.running, Logger.entry)
    Logger.running, Logger.entry = True, table
    try:
        Logger.process_inputs("/Legacy", LegacyInputs())
    finally:
        Logger.running, Logger.entry = saved
    assert table.get("/Legacy/x", 0) == 1


def test_process_inputs_new_hooks_and_replay_and_missing():
    calls = []

    class NewInputs:
        def to_log(self, table, prefix):
            calls.append(("to", prefix))

        def from_log(self, table, prefix):
            calls.append(("from", prefix))

    saved = (Logger.running, Logger.entry, Logger.replay_source)
    Logger.running, Logger.entry = True, LogTable(0)
    try:
        Logger.process_inputs("/A", NewInputs())
        Logger.replay_source = object()
        Logger.process_inputs("/A", NewInputs())
        with pytest.raises(AttributeError, match="from_log"):
            Logger.process_inputs("/A", object())
        Logger.running = False
        Logger.process_inputs("/A", NewInputs())
    finally:
        Logger.running, Logger.entry, Logger.replay_source = saved
    assert calls == [("to", "/A"), ("from", "/A")]


def test_legacy_receiver_module_alias():
    sys.modules.pop("pykit.logdatareciever", None)
    with pytest.warns(DeprecationWarning, match="logdatareceiver"):
        module = importlib.import_module("pykit.logdatareciever")
    assert module.LogDataReciever is LogDataReceiver


def test_old_mechanism_module_paths_alias_new_package():
    import importlib

    from pykit.mechanism import LoggedMechanism2d, LoggedMechanismRoot2d

    old2d = importlib.import_module("pykit.LoggedMechanism2d")
    assert old2d.LoggedMechanism2d is LoggedMechanism2d
    assert importlib.import_module("pykit.LoggedMechanismRoot2d").LoggedMechanismRoot2d is LoggedMechanismRoot2d
    assert importlib.import_module("pykit.mechanism.LoggedMechanism2d") is old2d


def test_module_alias_finder_ignores_unmapped_names():
    from pykit._compat import install_module_aliases

    finder = install_module_aliases({"pykit_alias_demo": "json"})
    try:
        assert finder.find_spec("something.else") is None
        demo = importlib.import_module("pykit_alias_demo")
        import json

        assert demo is json
    finally:
        sys.meta_path.remove(finder)
        sys.modules.pop("pykit_alias_demo", None)


def test_logged_robot_use_timing_alias():
    from pykit.loggedrobot import LoggedRobot

    assert isinstance(LoggedRobot.__dict__["useTiming"], property)
    assert pykit._legacy is not None


def test_static_alias_forwards_and_add_aliases_does_not_override():
    class Target:
        @staticmethod
        def new_name(x):
            return x + 1

        def old_name(self):
            return "kept"

    add_aliases(Target, {"oldName": "new_name", "old_name": "new_name"})
    assert Target.oldName(1) == 2
    assert Target().old_name() == "kept"


def test_deprecated_property_forwards_reads_and_writes():
    from pykit._compat import deprecated_property

    class Holder:
        new = 1
        old = deprecated_property("old", "new")

    holder = Holder()
    assert holder.old == 1
    holder.old = 7
    assert holder.new == 7
