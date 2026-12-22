"""Unit tests for wpilogreader module."""

from unittest.mock import MagicMock, patch

from pykit.logtable import LogTable
from pykit.wpilog.wpilogreader import WPILOGReader, safeNext

# ============================================================================
# Tests for safeNext utility function
# ============================================================================


def test_safenext_returns_value_from_iterator():
    """Verify safeNext returns value from iterator."""
    values = iter([1, 2, 3])
    assert safeNext(values) == 1
    assert safeNext(values) == 2


def test_safenext_returns_none_when_exhausted():
    """Verify safeNext returns None when iterator exhausted."""
    values = iter([])
    assert safeNext(values) is None


def test_safenext_handles_none_values():
    """Verify safeNext distinguishes None from StopIteration."""
    values = iter([1, None, 3])
    assert safeNext(values) == 1
    assert safeNext(values) is None  # Actual None
    assert safeNext(values) == 3


# ============================================================================
# Tests for WPILOGReader initialization
# ============================================================================


def test_wpilogreader_init_stores_filename():
    """Verify WPILOGReader stores filename."""
    reader = WPILOGReader("test.wpilog")
    assert reader._filename == "test.wpilog"


def test_wpilogreader_init_initializes_is_valid_false():
    """Verify WPILOGReader initializes is_valid as False."""
    reader = WPILOGReader("test.wpilog")
    assert reader._is_valid is False


def test_wpilogreader_init_creates_empty_dicts():
    """Verify WPILOGReader initializes empty entry dictionaries."""
    reader = WPILOGReader("test.wpilog")
    assert isinstance(reader._entry_ids, dict)
    assert isinstance(reader._entry_types, dict)
    assert isinstance(reader._entry_custom_types, dict)
    assert len(reader._entry_ids) == 0
    assert len(reader._entry_types) == 0
    assert len(reader._entry_custom_types) == 0


def test_wpilogreader_init_reader_none():
    """Verify WPILOGReader initializes reader as None."""
    reader = WPILOGReader("test.wpilog")
    assert reader._reader is None


# ============================================================================
# Helpers: a fake DataLogReader fed with fake records
# ============================================================================


class FakeStartData:
    def __init__(self, entry, name, type_):
        self.entry, self.name, self.type = entry, name, type_


class FakeRecord:
    """Minimal stand-in for wpilog.DataLogRecord."""

    def __init__(self, entry, timestamp, value=None, start=None):
        self._entry, self._timestamp, self._value, self._start = (
            entry,
            timestamp,
            value,
            start,
        )

    def is_control(self):
        return self._start is not None

    def is_start(self):
        return self._start is not None

    def get_start_data(self):
        return self._start

    def get_entry(self):
        return self._entry

    def get_timestamp(self):
        return self._timestamp

    def get_integer(self):
        return self._value

    def get_double(self):
        return self._value

    def get_string(self):
        return self._value

    def get_boolean(self):
        return self._value


def make_reader(records, *, valid=True, header="pykit"):
    with patch("pykit.wpilog.wpilogreader.DataLogReader") as reader_class:
        fake = MagicMock()
        fake.is_valid.return_value = valid
        fake.get_extra_header.return_value = header
        fake.__iter__.return_value = iter(records)
        reader_class.return_value = fake
        reader = WPILOGReader("test.wpilog")
        reader.start()
    return reader


def cycle_records(ts_values, *, record_timestamp=lambda ts: ts):
    """Start records for /Timestamp (id 1) and /Value (id 2), then one value per cycle."""
    records = [
        FakeRecord(1, 0, start=FakeStartData(1, "/Timestamp", "int64")),
        FakeRecord(2, 0, start=FakeStartData(2, "/Value", "double")),
    ]
    for ts in ts_values:
        records.append(FakeRecord(1, record_timestamp(ts), value=ts))
        records.append(FakeRecord(2, record_timestamp(ts), value=float(ts) / 10))
    return records


# ============================================================================
# Tests for WPILOGReader start method
# ============================================================================


def test_wpilogreader_start_valid_file():
    reader = make_reader([])
    assert reader._is_valid is True


def test_wpilogreader_start_invalid_reader():
    reader = make_reader([], valid=False)
    assert reader._is_valid is False


def test_wpilogreader_start_header_mismatch(capsys):
    reader = make_reader([], header="WrongHeader")
    assert reader._is_valid is False
    assert "invalid data log" in capsys.readouterr().out


def test_wpilogreader_start_resets_state():
    with patch("pykit.wpilog.wpilogreader.DataLogReader") as reader_class:
        fake = MagicMock()
        fake.is_valid.return_value = True
        fake.get_extra_header.return_value = "pykit"
        fake.__iter__.return_value = iter([])
        reader_class.return_value = fake
        reader = WPILOGReader("test.wpilog")
        reader.timestamp = 12345
        reader._entry_ids = {1: "old"}
        reader._entry_types = {1: "int"}
        reader.start()
    assert reader.timestamp is None
    assert reader._entry_ids == {}
    assert reader._entry_types == {}
    assert reader._entry_custom_types == {}


# ============================================================================
# Tests for WPILOGReader update_table
# ============================================================================


def test_update_table_returns_false_when_invalid():
    reader = make_reader([], valid=False)
    assert reader.update_table(LogTable(0)) is False


def test_update_table_returns_false_when_no_records():
    reader = make_reader([])
    assert reader.update_table(LogTable(0)) is False


def test_update_table_sets_timestamp_when_known():
    reader = make_reader([])
    reader.timestamp = 999999
    table = LogTable(0)
    reader.update_table(table)
    assert table.timestamp == 999999


def test_update_table_reads_each_cycle():
    reader = make_reader(cycle_records([100, 200, 300]))
    seen = []
    while True:
        table = LogTable(0)
        more = reader.update_table(table)
        seen.append((table.timestamp, table.get("Value", -1.0)))
        if not more:
            break
    assert [ts for ts, _ in seen] == [100, 200, 300]
    assert [v for _, v in seen] == [10.0, 20.0, 30.0]


def test_update_table_ignores_replay_outputs():
    records = [
        FakeRecord(1, 0, start=FakeStartData(1, "/Timestamp", "int64")),
        FakeRecord(2, 0, start=FakeStartData(2, "/ReplayOutputs/Value", "double")),
        FakeRecord(1, 5, value=5),
        FakeRecord(2, 5, value=1.5),
    ]
    reader = make_reader(records)
    table = LogTable(0)
    reader.update_table(table)
    assert table.get("ReplayOutputs/Value", None) is None


def test_update_table_nanosecond_record_timestamps_still_replay():
    """AKit #278: record timestamps (ns) never equal the microsecond /Timestamp value."""
    reader = make_reader(
        cycle_records([100, 200], record_timestamp=lambda ts: ts * 1000)
    )
    table = LogTable(0)
    reader.update_table(table)
    assert table.timestamp == 100
    assert table.get("Value", -1.0) == 10.0


def test_update_table_tracks_struct_custom_type():
    records = [
        FakeRecord(1, 0, start=FakeStartData(1, "/Timestamp", "int64")),
        FakeRecord(2, 0, start=FakeStartData(2, "/Pose", "struct:Pose2d")),
    ]
    reader = make_reader(records)
    reader.update_table(LogTable(0))
    assert reader._entry_custom_types[2] == "struct:Pose2d"
