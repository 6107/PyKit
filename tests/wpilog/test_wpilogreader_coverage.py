"""Additional WPILOGReader.update_table tests using fake DataLogRecords."""

from unittest.mock import MagicMock

import pytest

from pykit.logtable import LogTable
from pykit.logvalue import LogValue
from pykit.wpilog.wpilogreader import WPILOGReader

T = LogValue.LoggableType


def start_rec(entry, name, type_str):
    rec = MagicMock()
    rec.is_control.return_value = True
    rec.is_start.return_value = True
    rec.get_start_data.return_value = MagicMock(entry=entry, name=name, type=type_str)
    rec.get_start_data.return_value.name = name
    return rec


def data_rec(entry, **getters):
    rec = MagicMock()
    rec.is_control.return_value = False
    rec.get_entry.return_value = entry
    for name, value in getters.items():
        getattr(rec, name).return_value = value
    return rec


def other_control_rec():
    rec = MagicMock()
    rec.is_control.return_value = True
    rec.is_start.return_value = False
    return rec


def make_reader(records):
    reader = WPILOGReader("x.wpilog")
    reader._is_valid = True
    reader.timestamp = None
    reader._records = iter(records)
    return reader


CASES = [
    ("raw", "get_raw", b"\x01", T.Raw),
    ("boolean", "get_boolean", True, T.Boolean),
    ("int64", "get_integer", 9, T.Integer),
    ("float", "get_float", 1.5, T.Float),
    ("double", "get_double", 2.5, T.Double),
    ("string", "get_string", "hi", T.String),
    ("boolean[]", "get_boolean_array", [True], T.BooleanArray),
    ("int64[]", "get_integer_array", [1, 2], T.IntegerArray),
    ("float[]", "get_float_array", [1.5], T.FloatArray),
    ("double[]", "get_double_array", [2.5], T.DoubleArray),
    ("string[]", "get_string_array", ["a"], T.StringArray),
]


@pytest.mark.parametrize("type_str,getter,value,kind", CASES)
def test_every_entry_type_is_replayed(type_str, getter, value, kind):
    reader = make_reader(
        [
            start_rec(1, "/Timestamp", "int64"),
            start_rec(2, "/data", type_str),
            data_rec(1, get_integer=100),
            data_rec(2, **{getter: value}),
        ]
    )
    table = LogTable(0)
    assert reader.update_table(table) is False  # log ended; nothing further
    assert table.timestamp == 100
    stored = table.data["/data"]
    assert stored.log_type == kind
    assert stored.value == value


def test_struct_and_schema_custom_types_are_preserved():
    reader = make_reader(
        [
            start_rec(1, "/Timestamp", "int64"),
            start_rec(2, "/p", "struct:Pose2d"),
            start_rec(3, "/.schema/struct:Pose2d", "structschema"),
            data_rec(1, get_integer=1),
            data_rec(2, get_raw=b"\x00"),
            data_rec(3, get_raw=b"schema"),
        ]
    )
    table = LogTable(0)
    reader.update_table(table)
    assert table.data["/p"].custom_type == "struct:Pose2d"
    assert table.data["/.schema/struct:Pose2d"].custom_type == "structschema"


def test_unknown_entries_and_other_control_records_are_ignored():
    reader = make_reader(
        [
            other_control_rec(),
            start_rec(1, "/Timestamp", "int64"),
            data_rec(99, get_integer=5),  # never started
            data_rec(1, get_integer=10),
        ]
    )
    table = LogTable(0)
    reader.update_table(table)
    assert table.timestamp == 10
    assert table.data == {}


def test_data_before_first_timestamp_is_skipped():
    reader = make_reader(
        [
            start_rec(1, "/Timestamp", "int64"),
            start_rec(2, "/early", "double"),
            data_rec(2, get_double=1.0),
            data_rec(1, get_integer=10),
        ]
    )
    table = LogTable(0)
    reader.update_table(table)
    assert "/early" not in table.data


def test_second_timestamp_ends_cycle_and_keeps_going():
    reader = make_reader(
        [
            start_rec(1, "/Timestamp", "int64"),
            start_rec(2, "/v", "int64"),
            data_rec(1, get_integer=10),
            data_rec(2, get_integer=1),
            data_rec(1, get_integer=20),
            data_rec(2, get_integer=2),
        ]
    )
    first, second = LogTable(0), LogTable(0)
    assert reader.update_table(first) is True
    assert (first.timestamp, first.get_integer("v", 0)) == (10, 1)
    assert reader.update_table(second) is False
    assert (second.timestamp, second.get_integer("v", 0)) == (20, 2)


def test_entry_without_known_type_is_not_stored():
    reader = make_reader(
        [start_rec(1, "/Timestamp", "int64"), data_rec(1, get_integer=1), data_rec(5)]
    )
    reader._entry_ids[5] = "/weird"
    table = LogTable(0)
    reader.update_table(table)
    assert table.data == {}


def test_replay_outputs_are_skipped():
    reader = make_reader(
        [
            start_rec(1, "/Timestamp", "int64"),
            start_rec(2, "/ReplayOutputs/x", "double"),
            data_rec(1, get_integer=1),
            data_rec(2, get_double=1.0),
        ]
    )
    table = LogTable(0)
    reader.update_table(table)
    assert table.data == {}
