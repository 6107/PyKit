"""Tests for the telemetry -> LogTable bridge (buffered backend and entries)."""

from unittest.mock import MagicMock

import pytest

from pykit.logtable import LogTable
from pykit.logvalue import LogValue
from pykit.telemetry_bridge import (
    BufferedPykitBackend,
    BufferedPykitEntry,
    log_table_to_telemetry,
)

T = LogValue.LoggableType


def drain_pending(backend):
    items = []
    while not backend.pending.empty():
        items.append(backend.pending.get_nowait())
    return items


@pytest.fixture
def backend():
    return BufferedPykitBackend()


@pytest.mark.parametrize(
    "method,value,kind,expected",
    [
        ("log_boolean", 1, T.Boolean, True),
        ("log_int8", 3.0, T.Integer, 3),
        ("log_int16", 4, T.Integer, 4),
        ("log_int32", 5, T.Integer, 5),
        ("log_int64", 6, T.Integer, 6),
        ("log_float", 1, T.Float, 1.0),
        ("log_double", 2, T.Double, 2.0),
    ],
)
def test_scalar_entries_queue_converted_values(backend, method, value, kind, expected):
    entry = backend.get_entry("/Some/key")
    getattr(entry, method)(value)
    (item,) = drain_pending(backend)
    assert item == ("Some/key", kind, expected, "", None)
    assert type(item[2]) is type(expected)


@pytest.mark.parametrize(
    "method,kind,conv_in,expected",
    [
        ("log_boolean_array", T.BooleanArray, [0, 1], [False, True]),
        ("log_int8_array", T.IntegerArray, [1.0], [1]),
        ("log_int16_array", T.IntegerArray, [2], [2]),
        ("log_int32_array", T.IntegerArray, [3], [3]),
        ("log_int64_array", T.IntegerArray, [4], [4]),
        ("log_float_array", T.FloatArray, [1], [1.0]),
        ("log_double_array", T.DoubleArray, [2], [2.0]),
        ("log_string_array", T.StringArray, [1, "a"], ["1", "a"]),
    ],
)
def test_array_entries_copy_and_convert(backend, method, kind, conv_in, expected):
    entry = backend.get_entry("k")
    getattr(entry, method)(conv_in)
    (item,) = drain_pending(backend)
    assert item[1] == kind and item[2] == expected
    assert item[2] is not conv_in


def test_string_and_raw_entries(backend):
    entry = backend.get_entry("k")
    entry.log_string(5)
    entry.log_raw(bytearray(b"ab"))
    entry.log_raw(b"c", "struct:Foo")
    s, r1, r2 = drain_pending(backend)
    assert s == ("k", T.String, "5", "", None)
    assert r1 == ("k", T.Raw, b"ab", "", None)
    assert r2 == ("k", T.Raw, b"c", "struct:Foo", None)


def test_set_property_unit_json_and_fallback(backend):
    entry = BufferedPykitEntry(backend, "k")
    entry.set_property("unit", '"meters"')
    entry.log_double(1.0)
    entry.set_property("unit", "not json{")
    entry.log_double(1.0)
    entry.set_property("other", '"x"')
    entry.log_double(1.0)
    units = [i[4] for i in drain_pending(backend)]
    assert units == ["meters", "not json{", "not json{"]


def test_set_property_non_string_value_falls_back_to_str(backend):
    entry = BufferedPykitEntry(backend, "k")
    entry.set_property("unit", 5)  # json.loads(5) raises TypeError
    entry.log_double(1.0)
    assert drain_pending(backend)[0][4] == "5"


def test_remove_entry_is_noop(backend):
    assert backend.remove_entry("k") is None


def test_add_schema_queues_once_and_tracks(backend):
    assert not backend.has_schema("struct:A")
    backend.add_schema("struct:A", "struct", "int32 x")
    backend.add_schema("struct:A", "struct", "other")
    backend.add_schema("struct:B", "struct", memoryview(b"\x01\x02"))
    assert backend.has_schema("struct:A") and backend.has_schema("struct:B")
    items = drain_pending(backend)
    assert items == [
        (".schema/struct:A", T.Raw, b"int32 x", "structschema", None),
        (".schema/struct:B", T.Raw, b"\x01\x02", "structschema", None),
    ]


def test_drain_into_empty_returns_zero(backend):
    assert backend.drain_into(LogTable(0)) == 0


def test_drain_into_last_value_wins_and_routes_schema(backend):
    entry = backend.get_entry("Speed")
    entry.log_double(1.0)
    entry.log_double(2.0)
    backend.add_schema("struct:A", "struct", "int32 x")
    outputs, root = LogTable(0, "/RealOutputs/"), LogTable(0)
    assert backend.drain_into(outputs, root) == 3
    assert outputs.get_double("Speed", 0.0) == 2.0
    assert root.data["/.schema/struct:A"].custom_type == "structschema"
    assert not any(".schema" in k for k in outputs.data)


def test_drain_into_without_root_puts_schema_in_outputs(backend):
    backend.add_schema("struct:A", "struct", "x")
    outputs = LogTable(0)
    backend.drain_into(outputs)
    assert "/.schema/struct:A" in outputs.data


def test_drain_applies_unit(backend):
    entry = BufferedPykitEntry(backend, "d")
    entry.set_property("unit", '"m"')
    entry.log_double(1.0)
    outputs = LogTable(0)
    backend.drain_into(outputs)
    assert outputs.data["/d"].unit == "m"


def test_log_table_to_telemetry_dispatch():
    source = LogTable(0)
    source.put("x", 1.5)
    source.put("flags", [True, False])
    source.put("ints", [1, 2])
    source.put("floats", [1.5])
    source.put("names", ["a"])
    source.put("raw", b"\x01", "custom")
    source.put("sub/y", 3)
    source.put(".type", "Foo")
    source.put("sub/.type", "Bar")
    source.put_value("fl", LogValue.with_type(T.FloatArray, [0.5]))
    source.put_value("dbl", LogValue.with_type(T.DoubleArray, [0.5]))
    table = MagicMock()
    log_table_to_telemetry(source, table)
    calls = {c.args[0]: (c.args[1:], c.kwargs) for c in table.log.call_args_list}
    assert calls["x"] == ((1.5,), {})
    assert calls["flags"] == (([True, False],), {"element_type": bool})
    assert calls["ints"] == (([1, 2],), {"element_type": int})
    assert calls["floats"] == (([1.5],), {"element_type": float})
    assert calls["names"] == ((["a"],), {"element_type": str})
    assert calls["raw"] == ((b"\x01",), {"type_string": "custom"})
    assert calls["sub/y"] == ((3,), {})
    assert calls["fl"][1] == {"element_type": float}
    assert calls["dbl"][1] == {"element_type": float}
    assert ".type" not in calls and "sub/.type" not in calls
