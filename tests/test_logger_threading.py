"""Tests for Logger thread safety (P1-2): off-thread record_output queueing and process_inputs rules."""

import queue
import threading
import warnings
from unittest.mock import MagicMock, patch

import pytest

from pykit.logger import Logger
from pykit.logtable import LogTable


@pytest.fixture(autouse=True)
def _logger_state():
    saved = {
        n: getattr(Logger, n)
        for n in (
            "running",
            "replay_source",
            "entry",
            "output_table",
            "_main_thread_id",
            "_output_queue",
            "off_thread_dropped",
            "OFF_THREAD_QUEUE_MAX",
        )
    }
    Logger.running = True
    Logger.replay_source = None
    Logger.entry = LogTable(0)
    Logger.output_table = Logger.entry.get_sub_table("RealOutputs")
    Logger._main_thread_id = threading.get_ident()
    Logger._output_queue = queue.Queue(maxsize=Logger.OFF_THREAD_QUEUE_MAX)
    Logger.off_thread_dropped = 0
    try:
        yield
    finally:
        for name, value in saved.items():
            setattr(Logger, name, value)


def _in_thread(fn):
    errors = []

    def runner():
        try:
            fn()
        except Exception as exc:  # surfaced to the test thread
            errors.append(exc)

    t = threading.Thread(target=runner)
    t.start()
    t.join(5)
    assert not t.is_alive()
    assert not errors, errors


def test_main_thread_record_output_writes_immediately():
    Logger.record_output("A", 1)
    assert Logger.output_table.get_integer("A", 0) == 1
    assert Logger._output_queue.empty()


def test_off_thread_record_output_is_queued_not_written():
    _in_thread(lambda: Logger.record_output("A", 7, unit="m"))

    assert Logger.output_table.get_integer("A", -1) == -1
    assert Logger._output_queue.qsize() == 1


def test_drain_output_queue_applies_in_order_last_wins():
    def work():
        Logger.record_output("A", 1)
        Logger.record_output("A", 2)
        Logger.record_output("B", "x")

    _in_thread(work)
    Logger.drain_output_queue()

    assert Logger.output_table.get_integer("A", 0) == 2
    assert Logger.output_table.get_string("B", "") == "x"
    assert Logger._output_queue.empty()


def test_drain_swallows_bad_values():
    _in_thread(lambda: Logger.record_output("A", object()))
    Logger.drain_output_queue()  # must not raise


def test_queue_overflow_drops_and_counts():
    Logger._output_queue = queue.Queue(maxsize=2)

    def work():
        for i in range(5):
            Logger.record_output("A", i)

    _in_thread(work)

    assert Logger._output_queue.qsize() == 2
    assert Logger.off_thread_dropped == 3
    Logger.drain_output_queue()
    assert Logger.output_table.get_integer("Logger/OffThreadOutputsDropped", 0) == 3


def test_no_drop_key_when_nothing_dropped():
    _in_thread(lambda: Logger.record_output("A", 1))
    Logger.drain_output_queue()
    assert Logger.output_table.get_integer("Logger/OffThreadOutputsDropped", -1) == -1


def test_off_thread_record_ignored_when_not_running():
    Logger.running = False
    _in_thread(lambda: Logger.record_output("A", 1))
    assert Logger._output_queue.empty()


def test_before_start_everything_counts_as_main_thread():
    Logger._main_thread_id = None
    _in_thread(lambda: Logger.record_output("A", 3))
    assert Logger.output_table.get_integer("A", 0) == 3


def test_process_inputs_off_thread_warns_and_does_nothing():
    inputs = MagicMock()

    def work():
        with pytest.warns(RuntimeWarning, match="robot thread"):
            Logger.process_inputs("/X", inputs)

    _in_thread(work)
    inputs.to_log.assert_not_called()


def test_process_inputs_on_main_thread_still_works():
    inputs = MagicMock()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        Logger.process_inputs("/X", inputs)
    inputs.to_log.assert_called_once_with(Logger.entry, "/X")


@patch("pykit.logger.RobotController")
def test_start_records_main_thread_and_end_clears_queue(mock_controller):
    Logger.running = False
    Logger.entry = MagicMock()
    Logger._output_queue.put(("stale", 1, None))
    Logger._main_thread_id = None

    Logger.start()
    assert Logger._main_thread_id == threading.get_ident()
    assert Logger._output_queue.empty()
    assert Logger.off_thread_dropped == 0

    Logger._output_queue.put(("late", 1, None))
    Logger.end()
    assert Logger._output_queue.empty()
    assert Logger._main_thread_id is None


@patch("pykit.logger.RobotController")
def test_periodic_after_user_drains_off_thread_outputs(mock_controller):
    mock_controller.get_monotonic_time.return_value = 0
    _in_thread(lambda: Logger.record_output("Worker/Value", 42))

    with (
        patch("pykit.logger.LoggedDriverStation"),
        patch("pykit.logger.LoggedSystemStats"),
        patch("pykit.logger.LoggedPowerDistribution") as pd,
        patch("pykit.logger.AutoLogOutputManager"),
        patch("pykit.logger.AutoLogInputManager") as inputs,
        patch("pykit.logger.AlertLogger"),
    ):
        pd.get_instance.return_value = None
        inputs.get_inputs.return_value = []
        Logger.periodic_after_user(0, 0)

    assert Logger.output_table.get_integer("Worker/Value", 0) == 42
