"""Additional LogTable tests: typed getters, struct paths, empty arrays, subtables."""

import pytest
from wpimath import Pose2d

from pykit.logtable import LogTable
from pykit.logvalue import LogValue

T = LogValue.LoggableType

# (getter name, put value, forced type, wrong default)
TYPED = [
    ("get_raw", b"\x01", T.Raw, b"d"),
    ("get_boolean", True, T.Boolean, False),
    ("get_integer", 7, T.Integer, -1),
    ("get_float", 1.5, T.Float, -1.0),
    ("get_double", 2.5, T.Double, -1.0),
    ("get_string", "s", T.String, "d"),
    ("get_boolean_array", [True], T.BooleanArray, []),
    ("get_integer_array", [1, 2], T.IntegerArray, []),
    ("get_float_array", [1.5], T.FloatArray, []),
    ("get_double_array", [2.5], T.DoubleArray, []),
    ("get_string_array", ["a"], T.StringArray, []),
]


@pytest.mark.parametrize("getter,value,kind,default", TYPED)
def test_typed_getter_returns_value_when_type_matches(getter, value, kind, default):
    table = LogTable(0)
    table.put_value("k", LogValue.with_type(kind, value))
    assert getattr(table, getter)("k", default) == value


@pytest.mark.parametrize("getter,value,kind,default", TYPED)
def test_typed_getter_returns_default_when_missing(getter, value, kind, default):
    assert getattr(LogTable(0), getter)("missing", default) == default


@pytest.mark.parametrize("getter,value,kind,default", TYPED)
def test_typed_getter_returns_default_on_type_mismatch(getter, value, kind, default):
    table = LogTable(0)
    other = T.Boolean if kind != T.Boolean else T.Integer
    table.put_value("k", LogValue.with_type(other, True if other == T.Boolean else 3))
    assert getattr(table, getter)("k", default) == default


def test_get_returns_raw_value_or_default():
    table = LogTable(0)
    table.put("a", 3)
    assert table.get("a", 0) == 3
    assert table.get("nope", "dflt") == "dflt"


def test_timestamp_accessors():
    table = LogTable(5)
    assert table.get_timestamp() == 5
    table.set_timestamp(9)
    assert table.timestamp == 9


def test_clone_has_independent_dict_but_same_values():
    table = LogTable(3, "/p/")
    table.put("a", 1)
    copy_ = LogTable.clone(table)
    assert (copy_.timestamp, copy_.prefix) == (3, "/p/")
    assert copy_.data == table.data
    copy_.put("b", 2)
    assert "/p/b" not in table.data


def test_write_allowed_new_key():
    assert LogTable(0).write_allowed("k", T.Integer, "")


def test_write_allowed_rejects_type_mismatch(capsys):
    table = LogTable(0)
    table.put("k", 1)
    assert not table.write_allowed("k", T.String, "")
    assert "Failed to write k" in capsys.readouterr().out


def test_write_allowed_rejects_custom_type_mismatch(capsys):
    table = LogTable(0)
    table.put("k", b"x", "struct:A")
    assert not table.write_allowed("k", T.Raw, "struct:B")
    assert table.write_allowed("k", T.Raw, "struct:A")
    assert "struct:B" in capsys.readouterr().out


def test_put_value_rejects_conflicting_type_and_keeps_old(capsys):
    table = LogTable(0)
    table.put("k", 1)
    table.put("k", "text")
    assert table.get_integer("k", 0) == 1
    assert "Failed to insert text" in capsys.readouterr().out


def test_put_swallows_unsupported_values():
    table = LogTable(0)
    table.put("bad", object())
    table.put("none", None)
    assert table.data == {}


def test_empty_array_without_previous_entry_is_dropped():
    table = LogTable(0)
    table.put("arr", [])
    assert "/arr" not in table.data


def test_empty_array_inherits_previous_type_without_mutating_caller():
    table = LogTable(0)
    table.put("arr", [1.0, 2.0])
    empty = LogValue([])
    table.put_value("arr", empty)
    stored = table.data["/arr"]
    assert stored.log_type == T.DoubleArray
    assert stored.value == []
    assert empty.log_type == T.IntegerArray


def test_empty_array_after_struct_array_becomes_empty_bytes():
    table = LogTable(0)
    table.put("poses", [Pose2d(), Pose2d()])
    table.put("poses", [])
    stored = table.data["/poses"]
    assert stored.value == b""
    assert stored.custom_type == "struct:Pose2d[]"


def test_put_struct_records_schema_and_type():
    table = LogTable(0)
    table.put("pose", Pose2d())
    assert table.data["/pose"].log_type == T.Raw
    assert table.data["/pose"].custom_type == "struct:Pose2d"
    schema = table.data["/.schema/struct:Pose2d"]
    assert schema.custom_type == "structschema"
    assert "/.schema/struct:Translation2d" in table.data
    assert "/.schema/struct:Rotation2d" in table.data


def test_put_struct_array_records_array_type():
    table = LogTable(0)
    table.put("poses", [Pose2d(), Pose2d()])
    assert table.data["/poses"].custom_type == "struct:Pose2d[]"
    assert "/.schema/struct:Pose2d" in table.data


def test_add_struct_schema_is_idempotent():
    table = LogTable(0)
    table.add_struct_schema(Pose2d(), set())
    first = table.data["/.schema/struct:Pose2d"]
    seen: set[str] = set()
    table.add_struct_schema(Pose2d(), seen)
    assert table.data["/.schema/struct:Pose2d"] is first
    assert not seen


def test_add_struct_schema_nest_does_not_overwrite():
    table = LogTable(0)
    table.add_struct_schema_nest("struct:X", "int32 a")
    first = table.data["/.schema/struct:X"]
    table.add_struct_schema_nest("struct:X", "int32 b")
    assert table.data["/.schema/struct:X"] is first
    assert first.value == b"int32 a"


def test_put_stores_unit_and_type_str():
    table = LogTable(0)
    table.put("v", 2.0, unit="m")
    table.put("r", b"x", "custom")
    assert table.data["/v"].unit == "m"
    assert table.data["/r"].custom_type == "custom"


def test_sub_table_prefix_depth_and_shared_data():
    root = LogTable(1)
    drive = root.get_sub_table("Drive")
    motor = drive.get_sub_table("Motor")
    motor.put("speed", 5.0)
    assert motor.prefix == "/Drive/Motor/"
    assert (root.depth, drive.depth, motor.depth) == (0, 1, 2)
    assert motor.timestamp == 1
    assert (
        root.get_double("/Drive/Motor/speed", 0.0) == 5.0
        or root.data["/Drive/Motor/speed"].value == 5.0
    )
    assert motor.data is root.data


def test_get_all_full_and_subtable_only():
    root = LogTable(0)
    root.put("a", 1)
    sub = root.get_sub_table("S")
    sub.put("b", 2)
    sub.get_sub_table("T").put("c", 3)
    assert set(root.get_all()) == {"/a", "/S/b", "/S/T/c"}
    assert set(sub.get_all()) == {"/a", "/S/b", "/S/T/c"}
    assert set(sub.get_all(subtable_only=True)) == {"/S/b", "/S/T/c"}
    assert root.get_all() is root.data


def test_subtable_getters_use_prefix():
    root = LogTable(0)
    sub = root.get_sub_table("S")
    sub.put("flag", True)
    assert sub.get_boolean("flag", False) is True
    assert root.get_boolean("flag", False) is False
