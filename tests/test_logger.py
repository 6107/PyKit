"""Unit tests for logger module."""

import queue
import sys
import warnings
from unittest.mock import MagicMock, patch

import pytest

from pykit.logger import Logger, _ConsoleRecorder
from pykit.logtable import LogTable

_LOGGER_STATE = [
    "running",
    "replay_source",
    "entry",
    "output_table",
    "metadata",
    "cycle_count",
    "check_console",
    "data_receivers",
    "tunable_inputs",
    "bridge_telemetry",
    "telemetry_backend",
    "_telemetry_registered",
    "_console_queue",
    "_console_wrapped",
    "_orig_stdout",
    "_orig_stderr",
    "_console_recorder_stdout",
    "_console_recorder_stderr",
    "_main_thread_id",
    "_output_queue",
    "off_thread_dropped",
]


@pytest.fixture(autouse=True)
def _reset_logger_state():
    """Give every test a clean Logger and restore the class state afterwards."""
    saved = {name: getattr(Logger, name) for name in _LOGGER_STATE}
    saved_stdout, saved_stderr = sys.stdout, sys.stderr

    Logger.running = False
    Logger.replay_source = None
    Logger.entry = LogTable(0)
    Logger.output_table = Logger.entry.get_sub_table("RealOutputs")
    Logger.metadata = {}
    Logger.cycle_count = 0
    Logger.data_receivers = []
    Logger.tunable_inputs = []
    Logger.bridge_telemetry = False
    Logger.telemetry_backend = None
    Logger._telemetry_registered = False
    Logger._console_queue = queue.SimpleQueue()
    Logger._console_wrapped = False
    Logger._orig_stdout = None
    Logger._orig_stderr = None
    Logger._console_recorder_stdout = None
    Logger._console_recorder_stderr = None
    Logger.check_console = False
    Logger._main_thread_id = None
    Logger._output_queue = queue.Queue(maxsize=Logger.OFF_THREAD_QUEUE_MAX)
    Logger.off_thread_dropped = 0
    try:
        yield
    finally:
        sys.stdout, sys.stderr = saved_stdout, saved_stderr
        for name, value in saved.items():
            setattr(Logger, name, value)


def _drain(q: queue.SimpleQueue) -> list:
    items = []
    while True:
        try:
            items.append(q.get_nowait())
        except queue.Empty:
            return items


class TestConsoleRecorder:
    """Tests for _ConsoleRecorder helper class."""

    def test_console_recorder_initializes_with_original_stream(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        assert recorder.orig is mock_stream

    def test_console_recorder_writes_to_original_stream(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        recorder.write("test message")

        mock_stream.write.assert_called_with("test message")

    def test_console_recorder_flushes_original_stream(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        recorder.write("test")

        mock_stream.flush.assert_called()

    def test_console_recorder_handles_flush_exceptions(self):
        mock_stream = MagicMock()
        mock_stream.flush.side_effect = OSError("Stream error")
        recorder = _ConsoleRecorder(mock_stream)

        recorder.write("test")  # Should not raise

    def test_console_recorder_queues_complete_lines(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        with patch.object(Logger, "queue_console_line") as queue_line:
            recorder.write("line1\n")
            queue_line.assert_called_once_with("line1")

    def test_console_recorder_buffers_incomplete_lines(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        with patch.object(Logger, "queue_console_line") as queue_line:
            recorder.write("in")
            recorder.write("complete")
            queue_line.assert_not_called()
            assert recorder.buffer == "incomplete"

    def test_console_recorder_joins_partial_writes_into_one_line(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        with patch.object(Logger, "queue_console_line") as queue_line:
            recorder.write("in")
            recorder.write("complete\n")
            queue_line.assert_called_once_with("incomplete")

    def test_console_recorder_handles_multiple_newlines(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        with patch.object(Logger, "queue_console_line") as queue_line:
            recorder.write("line1\nline2\nline3\n")
            assert [c.args[0] for c in queue_line.call_args_list] == [
                "line1",
                "line2",
                "line3",
            ]

    def test_console_recorder_flush_method_queues_buffered_content(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        with patch.object(Logger, "queue_console_line") as queue_line:
            recorder.write("buffered")
            recorder.flush()
            queue_line.assert_called_once_with("buffered")
        mock_stream.flush.assert_called()

    def test_console_recorder_clears_buffer_after_flush(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        with patch.object(Logger, "queue_console_line"):
            recorder.write("text")
            recorder.flush()
            assert recorder.buffer == ""

    def test_console_recorder_handles_write_exceptions(self):
        mock_stream = MagicMock()
        mock_stream.write.side_effect = ValueError("Write error")
        recorder = _ConsoleRecorder(mock_stream)

        recorder.write("test")  # Should not raise

    def test_console_recorder_lines_reach_logger_queue_when_running(self):
        Logger.running = True
        recorder = _ConsoleRecorder(MagicMock())

        recorder.write("hello\nworld\n")

        assert _drain(Logger._console_queue) == ["hello", "world"]


class TestLoggerConsoleQueue:
    """Tests for Logger.queue_console_line / drain_console."""

    def test_queue_console_line_dropped_when_not_running(self):
        Logger.running = False

        Logger.queue_console_line("ignored")

        assert Logger._console_queue.empty()

    def test_queue_console_line_enqueues_when_running(self):
        Logger.running = True

        Logger.queue_console_line("line")

        assert _drain(Logger._console_queue) == ["line"]

    def test_drain_console_records_lines_in_order(self):
        Logger.running = True
        Logger.output_table = MagicMock()
        Logger.queue_console_line("a")
        Logger.queue_console_line("b")

        Logger.drain_console()

        keys_values = [c.args[:2] for c in Logger.output_table.put.call_args_list]
        assert keys_values == [("Console", "a"), ("Console", "b")]
        assert Logger._console_queue.empty()

    def test_drain_console_with_empty_queue_is_noop(self):
        Logger.running = True
        Logger.output_table = MagicMock()

        Logger.drain_console()

        Logger.output_table.put.assert_not_called()


class TestLoggerInitialization:
    """Tests for Logger class state and initialization."""

    def test_logger_starts_not_running(self):
        assert Logger.running is False

    def test_logger_has_empty_data_receivers_initially(self):
        assert len(Logger.data_receivers) == 0

    def test_logger_has_empty_tunable_inputs_initially(self):
        assert len(Logger.tunable_inputs) == 0

    def test_logger_replay_source_is_none_initially(self):
        assert Logger.replay_source is None

    def test_logger_cycle_count_starts_at_zero(self):
        assert Logger.cycle_count == 0

    def test_logger_has_no_telemetry_backend_initially(self):
        assert Logger.telemetry_backend is None


class TestLoggerReplayModeDetection:
    """Tests for replay mode detection."""

    def test_is_replay_returns_false_when_replay_source_none(self):
        Logger.replay_source = None
        assert Logger.is_replay() is False

    def test_is_replay_returns_true_when_replay_source_set(self):
        Logger.replay_source = MagicMock()

        assert Logger.is_replay() is True


class TestLoggerSetReplaySource:
    """Tests for Logger.set_replay_source gating (simulation only, before start)."""

    def test_accepted_in_simulation_before_start(self):
        mock_source = MagicMock()

        with patch("pykit.logger.RobotBase.is_simulation", return_value=True):
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                Logger.set_replay_source(mock_source)

        assert Logger.replay_source is mock_source
        assert Logger.is_replay() is True

    def test_ignored_with_warning_when_not_simulation(self):
        mock_source = MagicMock()

        with patch("pykit.logger.RobotBase.is_simulation", return_value=False):
            with pytest.warns(RuntimeWarning, match="set_replay_source ignored"):
                Logger.set_replay_source(mock_source)

        assert Logger.replay_source is None
        assert Logger.is_replay() is False

    def test_ignored_with_warning_when_running(self):
        mock_source = MagicMock()
        Logger.running = True

        with patch("pykit.logger.RobotBase.is_simulation", return_value=True):
            with pytest.warns(RuntimeWarning, match="set_replay_source ignored"):
                Logger.set_replay_source(mock_source)

        assert Logger.replay_source is None

    def test_ignored_request_keeps_existing_source(self):
        existing = MagicMock()
        Logger.replay_source = existing
        Logger.running = True

        with pytest.warns(RuntimeWarning):
            Logger.set_replay_source(MagicMock())

        assert Logger.replay_source is existing

    def test_none_clears_replay_source(self):
        with patch("pykit.logger.RobotBase.is_simulation", return_value=True):
            Logger.set_replay_source(MagicMock())
            Logger.set_replay_source(None)

        assert Logger.replay_source is None
        assert Logger.is_replay() is False


class TestLoggerRecordOutput:
    """Tests for Logger.record_output method."""

    def test_record_output_does_nothing_when_not_running(self):
        Logger.running = False
        Logger.output_table = MagicMock()

        Logger.record_output("test/key", 42)

        Logger.output_table.put.assert_not_called()

    def test_record_output_calls_output_table_put_when_running(self):
        Logger.running = True
        Logger.output_table = MagicMock()

        Logger.record_output("test/key", 42)

        Logger.output_table.put.assert_called_with("test/key", 42, unit=None)

    def test_record_output_with_unit(self):
        Logger.running = True
        Logger.output_table = MagicMock()

        Logger.record_output("speed", 5.0, unit="m/s")

        Logger.output_table.put.assert_called_with("speed", 5.0, unit="m/s")

    def test_record_output_handles_exceptions(self):
        Logger.running = True
        Logger.output_table = MagicMock()
        Logger.output_table.put.side_effect = RuntimeError("Put failed")

        Logger.record_output("test", 42)  # Should not raise

    def test_record_output_writes_to_real_table(self):
        Logger.running = True

        Logger.record_output("Drive/speed", 1.5)

        assert Logger.output_table.get("Drive/speed", None) == 1.5

    @pytest.mark.parametrize(
        "value,unit",
        [
            ("string_value", None),
            (3.14, "radians"),
            (True, None),
            ([1, 2, 3], None),
            (0, "units"),
        ],
    )
    def test_record_output_with_various_types(self, value, unit):
        Logger.running = True
        Logger.output_table = MagicMock()

        Logger.record_output("key", value, unit=unit)

        Logger.output_table.put.assert_called_once()


class TestLoggerRecordMetadata:
    """Tests for Logger.record_metadata method."""

    def test_record_metadata_does_nothing_in_replay_mode(self):
        Logger.replay_source = MagicMock()

        Logger.record_metadata("key", "value")

        assert "key" not in Logger.metadata

    def test_record_metadata_stores_in_normal_mode(self):
        Logger.record_metadata("RobotVersion", "1.0.0")

        assert Logger.metadata["RobotVersion"] == "1.0.0"

    def test_record_metadata_overwrites_existing_key(self):
        Logger.metadata = {"key": "old_value"}

        Logger.record_metadata("key", "new_value")

        assert Logger.metadata["key"] == "new_value"

    @pytest.mark.parametrize(
        "key,value",
        [("Team", "6107"), ("Match", "Q10"), ("Alliance", "Red")],
    )
    def test_record_metadata_with_various_keys(self, key, value):
        Logger.record_metadata(key, value)

        assert Logger.metadata[key] == value


class TestLoggerProcessInputs:
    """Tests for Logger.process_inputs method."""

    def test_process_inputs_calls_to_log_in_normal_mode(self):
        Logger.running = True
        mock_input = MagicMock()
        Logger.entry = MagicMock()

        Logger.process_inputs("/prefix", mock_input)

        mock_input.to_log.assert_called_once()
        mock_input.from_log.assert_not_called()

    def test_process_inputs_calls_from_log_in_replay_mode(self):
        Logger.running = True
        Logger.replay_source = MagicMock()
        mock_input = MagicMock()
        Logger.entry = MagicMock()

        Logger.process_inputs("/prefix", mock_input)

        mock_input.from_log.assert_called_once()
        mock_input.to_log.assert_not_called()

    def test_process_inputs_does_nothing_when_not_running(self):
        mock_input = MagicMock()

        Logger.process_inputs("/prefix", mock_input)

        mock_input.to_log.assert_not_called()
        mock_input.from_log.assert_not_called()

    def test_process_inputs_passes_correct_parameters(self):
        Logger.running = True
        mock_input = MagicMock()
        mock_entry = MagicMock()
        Logger.entry = mock_entry

        Logger.process_inputs("/Subsystem", mock_input)

        mock_input.to_log.assert_called_with(mock_entry, "/Subsystem")


class TestLoggerDataReceivers:
    """Tests for Logger data receiver management."""

    def test_add_data_receiver_appends_to_list(self):
        mock_receiver = MagicMock()

        Logger.add_data_receiver(mock_receiver)

        assert mock_receiver in Logger.data_receivers

    def test_add_data_receiver_preserves_existing_receivers(self):
        mock_receiver1 = MagicMock()
        mock_receiver2 = MagicMock()
        Logger.data_receivers = [mock_receiver1]

        Logger.add_data_receiver(mock_receiver2)

        assert Logger.data_receivers == [mock_receiver1, mock_receiver2]

    def test_add_multiple_data_receivers(self):
        receivers = [MagicMock() for _ in range(3)]

        for receiver in receivers:
            Logger.add_data_receiver(receiver)

        assert Logger.data_receivers == receivers


class TestLoggerTunableInputs:
    """Tests for Logger tunable inputs management."""

    def test_register_tunable_input_appends_to_list(self):
        mock_input = MagicMock()

        Logger.register_tunable_input(mock_input)

        assert mock_input in Logger.tunable_inputs

    def test_register_tunable_input_preserves_existing(self):
        mock_input1 = MagicMock()
        mock_input2 = MagicMock()
        Logger.tunable_inputs = [mock_input1]

        Logger.register_tunable_input(mock_input2)

        assert Logger.tunable_inputs == [mock_input1, mock_input2]

    def test_register_multiple_tunable_inputs(self):
        inputs = [MagicMock() for _ in range(3)]

        for input_item in inputs:
            Logger.register_tunable_input(input_item)

        assert Logger.tunable_inputs == inputs


@pytest.fixture
def mock_entry():
    entry = MagicMock()
    entry.get_sub_table.return_value = MagicMock()
    Logger.entry = entry
    return entry


@patch("pykit.logger.RobotController")
class TestLoggerStart:
    """Tests for Logger.start method."""

    def test_logger_start_sets_running_flag(self, mock_controller, mock_entry):
        Logger.start()

        assert Logger.running is True

    def test_logger_start_increments_cycle_count(self, mock_controller, mock_entry):
        Logger.start()

        assert Logger.cycle_count >= 1

    def test_logger_start_sets_time_source(self, mock_controller, mock_entry):
        Logger.start()

        mock_controller.set_time_source.assert_called_once_with(
            mock_controller.get_monotonic_time
        )

    def test_logger_start_in_normal_mode(self, mock_controller, mock_entry):
        Logger.start()

        mock_entry.get_sub_table.assert_any_call("RealOutputs")
        mock_entry.get_sub_table.assert_any_call("RealMetadata")

    def test_logger_start_records_metadata(self, mock_controller, mock_entry):
        Logger.metadata = {"Team": "6107"}

        Logger.start()

        mock_entry.get_sub_table.return_value.put.assert_any_call("Team", "6107")

    @patch("pykit.logger.LoggedDriverStation")
    def test_logger_start_in_replay_mode(self, mock_ds, mock_controller, mock_entry):
        Logger.replay_source = MagicMock()

        Logger.start()

        mock_entry.get_sub_table.assert_any_call("ReplayOutputs")
        mock_entry.get_sub_table.assert_any_call("ReplayMetadata")
        Logger.replay_source.start.assert_called_once()
        mock_controller.set_time_source.assert_called_once_with(Logger.get_timestamp)

    def test_logger_start_wraps_console_when_enabled(self, mock_controller, mock_entry):
        Logger.check_console = True
        original_stdout = sys.stdout
        original_stderr = sys.stderr

        Logger.start()

        assert Logger._console_wrapped is True
        assert isinstance(sys.stdout, _ConsoleRecorder)
        assert isinstance(sys.stderr, _ConsoleRecorder)
        assert Logger._orig_stdout is original_stdout
        assert Logger._orig_stderr is original_stderr

    def test_logger_start_does_not_wrap_console_when_disabled(
        self, mock_controller, mock_entry
    ):
        Logger.check_console = False
        original_stdout = sys.stdout

        Logger.start()

        assert Logger._console_wrapped is False
        assert sys.stdout is original_stdout

    def test_logger_start_idempotent_when_already_running(
        self, mock_controller, mock_entry
    ):
        Logger.running = True
        Logger.cycle_count = 5

        Logger.start()

        assert Logger.running is True
        assert Logger.cycle_count == 5
        mock_controller.set_time_source.assert_not_called()

    def test_logger_start_registers_buffered_backend_in_normal_mode(
        self, mock_controller, mock_entry
    ):
        Logger.bridge_telemetry = True
        backend = MagicMock()

        with (
            patch("pykit.logger.BufferedPykitBackend", return_value=backend),
            patch("pykit.logger.TelemetryRegistry") as registry,
        ):
            Logger.start()

        registry.register_backend.assert_called_once_with("", backend)
        assert Logger.telemetry_backend is backend
        assert Logger._telemetry_registered is True

    @patch("pykit.logger.LoggedDriverStation")
    def test_logger_start_registers_discard_backend_in_replay_mode(
        self, mock_ds, mock_controller, mock_entry
    ):
        Logger.bridge_telemetry = True
        Logger.replay_source = MagicMock()
        discard = MagicMock()

        with (
            patch("pykit.logger.DiscardTelemetryBackend", return_value=discard),
            patch("pykit.logger.TelemetryRegistry") as registry,
        ):
            Logger.start()

        registry.register_backend.assert_called_once_with("", discard)
        assert Logger.telemetry_backend is None
        assert Logger._telemetry_registered is True

    def test_logger_start_skips_telemetry_when_bridge_disabled(
        self, mock_controller, mock_entry
    ):
        Logger.bridge_telemetry = False

        with patch("pykit.logger.TelemetryRegistry") as registry:
            Logger.start()

        registry.register_backend.assert_not_called()
        assert Logger._telemetry_registered is False


@patch("pykit.logger.RobotController")
class TestLoggerEnd:
    """Tests for Logger.end method."""

    def test_logger_end_sets_running_false(self, mock_controller):
        Logger.running = True

        Logger.end()

        assert Logger.running is False

    def test_logger_end_restores_time_source(self, mock_controller):
        Logger.running = True

        Logger.end()

        mock_controller.set_time_source.assert_called_once_with(
            mock_controller.get_monotonic_time
        )

    def test_logger_end_calls_receiver_end(self, mock_controller):
        mock_receiver1 = MagicMock()
        mock_receiver2 = MagicMock()
        Logger.running = True
        Logger.data_receivers = [mock_receiver1, mock_receiver2]

        Logger.end()

        mock_receiver1.end.assert_called_once()
        mock_receiver2.end.assert_called_once()

    def test_logger_end_restores_console(self, mock_controller):
        original_stdout = sys.stdout
        original_stderr = sys.stderr
        Logger.running = True
        Logger._console_wrapped = True
        Logger._orig_stdout = original_stdout
        Logger._orig_stderr = original_stderr
        sys.stdout = MagicMock()
        sys.stderr = MagicMock()

        Logger.end()

        assert sys.stdout is original_stdout
        assert sys.stderr is original_stderr
        assert Logger._console_wrapped is False
        assert Logger._orig_stdout is None

    def test_logger_end_ends_replay_source(self, mock_controller):
        Logger.running = True
        Logger.replay_source = MagicMock()

        Logger.end()

        Logger.replay_source.end.assert_called_once()

    def test_logger_end_resets_telemetry_registry(self, mock_controller):
        Logger.running = True
        Logger._telemetry_registered = True
        Logger.telemetry_backend = MagicMock()

        with patch("pykit.logger.TelemetryRegistry") as registry:
            Logger.end()

        registry.reset.assert_called_once()
        assert Logger._telemetry_registered is False
        assert Logger.telemetry_backend is None

    def test_logger_end_idempotent_when_not_running(self, mock_controller):
        receiver = MagicMock()
        Logger.data_receivers = [receiver]

        Logger.end()  # Should not raise

        receiver.end.assert_not_called()
        mock_controller.set_time_source.assert_not_called()


@patch("pykit.logger.RobotController")
class TestLoggerTimestamp:
    """Tests for Logger.get_timestamp method."""

    def test_get_timestamp_returns_monotonic_time_in_normal_mode(self, mock_controller):
        mock_controller.get_monotonic_time.return_value = 123456789

        assert Logger.get_timestamp() == 123456789

    def test_get_timestamp_returns_entry_time_in_replay_mode(self, mock_controller):
        Logger.replay_source = MagicMock()
        mock_entry = MagicMock()
        mock_entry.get_timestamp.return_value = 987654321
        Logger.entry = mock_entry

        assert Logger.get_timestamp() == 987654321
        mock_controller.get_monotonic_time.assert_not_called()


@patch("pykit.logger.RobotController")
class TestLoggerPeriodicBeforeUser:
    """Tests for Logger.periodic_before_user method."""

    def test_increments_cycle_count(self, mock_controller):
        Logger.running = True
        Logger.entry = MagicMock()

        Logger.periodic_before_user()

        assert Logger.cycle_count == 1

    def test_sets_timestamp_in_normal_mode(self, mock_controller):
        Logger.running = True
        mock_controller.get_monotonic_time.return_value = 123456789
        Logger.entry = MagicMock()

        Logger.periodic_before_user()

        assert Logger.entry.timestamp == 123456789

    def test_does_nothing_but_count_when_not_running(self, mock_controller):
        Logger.running = False
        tunable = MagicMock()
        Logger.tunable_inputs = [tunable]

        Logger.periodic_before_user()

        tunable.periodic.assert_not_called()
        mock_controller.get_monotonic_time.assert_not_called()

    @patch("pykit.logger.LoggedDriverStation")
    def test_updates_table_from_replay_source_in_replay_mode(
        self, mock_ds, mock_controller
    ):
        replay = MagicMock()
        replay.update_table.return_value = True
        Logger.running = True
        Logger.replay_source = replay
        Logger.entry = MagicMock()

        Logger.periodic_before_user()

        replay.update_table.assert_called_once_with(Logger.entry)
        mock_ds.replay_from_log.assert_called_once()

    def test_calls_tunable_input_periodic(self, mock_controller):
        mock_input1 = MagicMock()
        mock_input2 = MagicMock()
        Logger.running = True
        Logger.tunable_inputs = [mock_input1, mock_input2]
        Logger.entry = MagicMock()

        Logger.periodic_before_user()

        mock_input1.periodic.assert_called_once()
        mock_input2.periodic.assert_called_once()

    def test_records_timing_metrics(self, mock_controller):
        Logger.running = True
        Logger.entry = MagicMock()
        Logger.output_table = MagicMock()
        mock_controller.get_monotonic_time.return_value = 1_000_000

        Logger.periodic_before_user()

        keys = [c.args[0] for c in Logger.output_table.put.call_args_list]
        assert "Logger/EntryUpdateMS" in keys
        assert "Logger/TunableInputsMS" in keys
        assert "Logger/DriverStationMS" not in keys

    @patch("pykit.logger.LoggedDriverStation")
    def test_exits_on_end_of_replay(self, mock_ds, mock_controller):
        replay = MagicMock()
        replay.update_table.return_value = False
        Logger.running = True
        Logger.replay_source = replay
        Logger.cycle_count = 2
        Logger.entry = MagicMock()

        with pytest.raises(SystemExit):
            Logger.periodic_before_user()

        assert Logger.running is False
        replay.end.assert_called_once()

    @patch("pykit.logger.LoggedDriverStation")
    def test_exits_without_ending_when_first_replay_cycle_fails(
        self, mock_ds, mock_controller
    ):
        replay = MagicMock()
        replay.update_table.return_value = False
        Logger.running = True
        Logger.replay_source = replay
        Logger.cycle_count = 0
        Logger.entry = MagicMock()

        with pytest.raises(SystemExit):
            Logger.periodic_before_user()

        assert Logger.running is True


@patch("pykit.logger.LoggedPowerDistribution")
@patch("pykit.logger.LoggedSystemStats")
@patch("pykit.logger.LoggedDriverStation")
@patch("pykit.logger.AutoLogInputManager")
@patch("pykit.logger.AutoLogOutputManager")
@patch("pykit.logger.AlertLogger")
@patch("pykit.logger.RobotController")
class TestLoggerPeriodicAfterUser:
    """Tests for Logger.periodic_after_user method."""

    def test_records_timing_metrics(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        Logger.output_table = MagicMock()
        mock_controller.get_monotonic_time.return_value = 1_000_000
        mock_inputs.get_inputs.return_value = []
        mock_pd.get_instance.return_value = None

        Logger.periodic_after_user(1000, 500)

        keys = [c.args[0] for c in Logger.output_table.put.call_args_list]
        for expected in (
            "Logger/DriverStationMS",
            "Logger/SystemStatsMS",
            "Logger/AutoLogOutputMS",
            "Logger/AlertLoggerMS",
            "LoggedRobot/UserCodeMS",
            "LoggedRobot/LogPeriodicMS",
            "LoggedRobot/FullCycleMS",
        ):
            assert expected in keys

    def test_publishes_to_receivers(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        mock_receiver1 = MagicMock()
        mock_receiver2 = MagicMock()
        Logger.running = True
        Logger.data_receivers = [mock_receiver1, mock_receiver2]
        mock_inputs.get_inputs.return_value = []
        mock_pd.get_instance.return_value = None

        Logger.periodic_after_user(1000, 500)

        mock_receiver1.put_table.assert_called_once()
        mock_receiver2.put_table.assert_called_once()
        assert isinstance(mock_receiver1.put_table.call_args.args[0], LogTable)

    def test_runs_auto_log_and_alerts_with_output_table(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        mock_inputs.get_inputs.return_value = []
        mock_pd.get_instance.return_value = None

        Logger.periodic_after_user(1000, 500)

        mock_auto.publish_all.assert_called_once_with(Logger.output_table)
        mock_alert.periodic.assert_called_once_with(Logger.output_table)

    def test_drains_console_queue(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        mock_inputs.get_inputs.return_value = []
        mock_pd.get_instance.return_value = None
        Logger.queue_console_line("hello")

        Logger.periodic_after_user(1000, 500)

        assert Logger.output_table.get("Console", None) == "hello"
        assert Logger._console_queue.empty()

    def test_drains_telemetry_backend(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        Logger.telemetry_backend = MagicMock()
        mock_inputs.get_inputs.return_value = []
        mock_pd.get_instance.return_value = None

        Logger.periodic_after_user(1000, 500)

        Logger.telemetry_backend.drain_into.assert_called_once()
        assert (
            Logger.telemetry_backend.drain_into.call_args.args[0] is Logger.output_table
        )

    def test_saves_driver_station_and_stats_in_normal_mode(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        mock_inputs.get_inputs.return_value = []
        mock_pd.get_instance.return_value = None

        Logger.periodic_after_user(1000, 500)

        mock_ds.save_to_log.assert_called_once()
        mock_stats.save_to_table.assert_called_once()

    def test_skips_input_saving_in_replay_mode(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        Logger.replay_source = MagicMock()
        Logger.output_table = MagicMock()

        Logger.periodic_after_user(1000, 500)

        mock_ds.save_to_log.assert_not_called()
        mock_stats.save_to_table.assert_not_called()
        mock_inputs.get_inputs.assert_not_called()
        keys = [c.args[0] for c in Logger.output_table.put.call_args_list]
        assert "Logger/DriverStationMS" not in keys

    def test_logs_auto_log_inputs_in_normal_mode(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        Logger.running = True
        logged_input = MagicMock()
        mock_inputs.get_inputs.return_value = [logged_input]
        mock_pd.get_instance.return_value = None

        Logger.periodic_after_user(1000, 500)

        logged_input.to_log.assert_called_once()

    def test_does_nothing_when_not_running(
        self,
        mock_controller,
        mock_alert,
        mock_auto,
        mock_inputs,
        mock_ds,
        mock_stats,
        mock_pd,
    ):
        mock_receiver = MagicMock()
        Logger.running = False
        Logger.data_receivers = [mock_receiver]

        Logger.periodic_after_user(1000, 500)

        mock_receiver.put_table.assert_not_called()
        mock_auto.publish_all.assert_not_called()


class TestLoggerStartReceiver:
    """Tests for Logger.start_receiver method."""

    def test_start_receiver_calls_start_on_all_receivers(self):
        mock_receiver1 = MagicMock()
        mock_receiver2 = MagicMock()
        Logger.data_receivers = [mock_receiver1, mock_receiver2]

        Logger.start_receiver()

        mock_receiver1.start.assert_called_once()
        mock_receiver2.start.assert_called_once()

    def test_start_receiver_handles_exceptions(self):
        mock_receiver_good = MagicMock()
        mock_receiver_bad = MagicMock()
        mock_receiver_bad.start.side_effect = RuntimeError("Start failed")
        Logger.data_receivers = [mock_receiver_good, mock_receiver_bad]

        Logger.start_receiver()  # Should not raise

    def test_start_receiver_continues_after_exception(self):
        mock_receiver1 = MagicMock()
        mock_receiver1.start.side_effect = RuntimeError("Start failed")
        mock_receiver2 = MagicMock()
        Logger.data_receivers = [mock_receiver1, mock_receiver2]

        Logger.start_receiver()

        mock_receiver2.start.assert_called_once()


class TestLoggerEdgeCases:
    """Tests for Logger edge cases and error handling."""

    def test_logger_record_output_with_empty_key(self):
        Logger.running = True
        Logger.output_table = MagicMock()

        Logger.record_output("", 42)

        Logger.output_table.put.assert_called_with("", 42, unit=None)

    def test_logger_record_output_with_special_characters(self):
        Logger.running = True
        Logger.output_table = MagicMock()

        Logger.record_output("Sub/Sys-Item_123", 42)

        Logger.output_table.put.assert_called()

    def test_logger_record_metadata_with_empty_string(self):
        Logger.record_metadata("", "")

        assert "" in Logger.metadata

    def test_logger_rapid_console_writes(self):
        mock_stream = MagicMock()
        recorder = _ConsoleRecorder(mock_stream)

        for i in range(100):
            recorder.write(f"line{i}\n")

        assert mock_stream.write.call_count == 100


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
