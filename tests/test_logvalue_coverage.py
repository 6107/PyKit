"""Additional LogValue tests: inference, explicit types, type string conversions."""

import pytest

from pykit.logvalue import LogValue

T = LogValue.LoggableType


@pytest.mark.parametrize(
    "value,expected",
    [
        (True, T.Boolean),
        (3, T.Integer),
        (1.5, T.Double),
        ("s", T.String),
        (b"b", T.Raw),
        ([], T.IntegerArray),
        ([True, False], T.BooleanArray),
        ([1, 2], T.IntegerArray),
        ([1.0, 2.0], T.DoubleArray),
        (["a"], T.StringArray),
    ],
)
def test_type_inference(value, expected):
    assert LogValue(value).log_type == expected


@pytest.mark.parametrize("bad", [[1, "a"], [1, 2.0], [None], [[1]]])
def test_mixed_list_raises(bad):
    with pytest.raises(TypeError, match="Unsupported list type"):
        LogValue(bad)


@pytest.mark.parametrize("bad", [None, {}, (1, 2), object()])
def test_unsupported_type_raises(bad):
    with pytest.raises(TypeError, match="Unsupported type"):
        LogValue(bad)


def test_list_values_are_copied():
    src = [1, 2]
    lv = LogValue(src)
    src.append(3)
    assert lv.value == [1, 2]


def test_with_type_copies_lists_and_sets_metadata():
    src = [1.0]
    lv = LogValue.with_type(T.FloatArray, src, "ct", "m")
    src.append(2.0)
    assert (lv.log_type, lv.value, lv.custom_type, lv.unit) == (
        T.FloatArray,
        [1.0],
        "ct",
        "m",
    )


def test_with_type_scalar_passthrough():
    lv = LogValue.with_type(T.Double, 42)
    assert lv.log_type == T.Double and lv.value == 42 and lv.unit is None


def test_equality_and_inequality():
    assert LogValue(1) == LogValue(1)
    assert LogValue(1) != LogValue(2)
    assert LogValue(1.0, unit="m") != LogValue(1.0)
    assert LogValue(b"x", "a") != LogValue(b"x", "b")
    assert LogValue.with_type(T.Float, 1.0) != LogValue(1.0)


def test_type_string_prefers_custom_type():
    lv = LogValue(b"x", "struct:Pose2d")
    assert lv.get_wpilog_type() == "struct:Pose2d"
    assert lv.get_nt4_type() == "struct:Pose2d"


@pytest.mark.parametrize(
    "kind,wpilog,nt4",
    [
        (T.Raw, "raw", "raw"),
        (T.Boolean, "boolean", "boolean"),
        (T.Integer, "int64", "int"),
        (T.Float, "float", "float"),
        (T.Double, "double", "double"),
        (T.String, "string", "string"),
        (T.BooleanArray, "boolean[]", "boolean[]"),
        (T.IntegerArray, "int64[]", "int[]"),
        (T.FloatArray, "float[]", "float[]"),
        (T.DoubleArray, "double[]", "double[]"),
        (T.StringArray, "string[]", "string[]"),
    ],
)
def test_enum_type_strings_roundtrip(kind, wpilog, nt4):
    assert kind.get_wpilog_type() == wpilog
    assert kind.get_nt4_type() == nt4
    assert T.from_wpilog_type(wpilog) == kind
    assert T.from_nt4_type(nt4) == kind
    plain = LogValue.with_type(kind, None)
    assert plain.get_wpilog_type() == wpilog
    assert plain.get_nt4_type() == nt4


def test_unknown_type_strings_default_to_raw():
    assert T.from_wpilog_type("struct:Foo") == T.Raw
    assert T.from_nt4_type("int64") == T.Raw
    assert T.from_nt4_type("") == T.Raw
