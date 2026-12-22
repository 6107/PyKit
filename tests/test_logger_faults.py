from unittest.mock import MagicMock, patch

import pytest

from pykit import _faultalert
from pykit import logger as logger_mod
from pykit._faultalert import FaultAlert
from pykit.logger import Logger
from pykit.wpilog import wpilogwriter as mod
from pykit.wpilog.wpilogwriter import WPILOGWriter
from tests.wpilog.test_wpilogwriter_coverage import sim  # noqa: F401


class TestFaultAlert:
    def test_not_constructed_until_activated(self):
        with patch.object(_faultalert, "Alert") as alert_cls:
            fault = FaultAlert("id", "text")
            fault.set(False)
            alert_cls.assert_not_called()

            fault.set(True)
            alert_cls.assert_called_once_with(
                "pykit", "id", "text", alert_cls.Level.MEDIUM
            )
            alert_cls.return_value.set.assert_called_once_with(True)

            fault.set(False)
            alert_cls.assert_called_once()
            alert_cls.return_value.set.assert_called_with(False)

    def test_construction_failure_is_ignored(self):
        with patch.object(_faultalert, "Alert", side_effect=RuntimeError("no")):
            FaultAlert("id", "text").set(True)

    def test_set_failure_is_ignored(self):
        with patch.object(_faultalert, "Alert") as alert_cls:
            alert_cls.return_value.set.side_effect = RuntimeError("no")
            FaultAlert("id", "text").set(True)


class TestWriterFault:
    def test_fault_set_when_folder_cannot_be_created(self, sim, tmp_path):
        w = WPILOGWriter("a.wpilog", str(tmp_path / "nope"))
        with (
            patch.object(mod.os, "makedirs", side_effect=OSError("no")),
            patch.object(mod, "_FAILED_ALERT") as alert,
        ):
            w.start()
        assert w.get_failed_fault() is True
        alert.set.assert_called_with(True)

    def test_fault_set_when_log_cannot_open_then_cleared(
        self, sim, tmp_path, monkeypatch
    ):
        def boom(*_args):
            raise OSError("no")

        w = WPILOGWriter("a.wpilog", str(tmp_path))
        with patch.object(mod, "_FAILED_ALERT") as alert:
            with monkeypatch.context() as m:
                m.setattr(mod, "DataLogBackgroundWriter", boom)
                w.start()
            assert w.get_failed_fault() is True
            assert not w.is_open

            w.start(background=False)
            assert w.get_failed_fault() is False
            alert.set.assert_called_with(False)
        w.end()


class TestLoggerFaults:
    @pytest.fixture(autouse=True)
    def _reset(self):
        Logger._console_fault = False
        Logger.off_thread_dropped = 0
        yield
        Logger._console_fault = False
        Logger.off_thread_dropped = 0

    def test_output_queue_fault_follows_drop_count(self):
        assert Logger.get_output_queue_fault() is False
        Logger.off_thread_dropped = 2
        assert Logger.get_output_queue_fault() is True

    def test_console_fault_getter(self):
        assert Logger.get_console_fault() is False
        Logger._console_fault = True
        assert Logger.get_console_fault() is True

    def test_overflow_raises_alert(self):
        import queue

        Logger.running = True
        original_queue = Logger._output_queue
        Logger._output_queue = queue.Queue(maxsize=1)
        Logger._main_thread_id = -1  # a thread id that is never the caller's
        try:
            with patch.object(Logger, "_output_queue_alert", MagicMock()) as alert:
                Logger.record_output("a", 1)
                Logger.record_output("b", 2)
                alert.set.assert_called_once_with(True)
        finally:
            Logger.running = False
            Logger._output_queue = original_queue
            Logger._main_thread_id = None

    def test_console_capture_failure_sets_fault(self):
        import sys

        Logger.check_console = True
        Logger._console_wrapped = False
        with (
            patch.object(logger_mod, "_ConsoleRecorder", side_effect=TypeError("no")),
            patch.object(Logger, "_console_alert", MagicMock()) as alert,
        ):
            self._start_logger()
        try:
            assert Logger.get_console_fault() is True
            alert.set.assert_any_call(True)
        finally:
            Logger.end()
            assert sys.stdout is not None

    @staticmethod
    def _start_logger():
        Logger.start()
