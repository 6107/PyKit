import dataclasses
import enum

import pytest

from pykit import logfileutil
from pykit.logfileutil import add_path_suffix, find_replay_log
from pykit.logtable import LogTable


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("test.wpilog", "test_sim.wpilog"),
        ("test_sim.wpilog", "test_sim_2.wpilog"),
        ("test_sim_2.wpilog", "test_sim_3.wpilog"),
        ("test_sim_9.wpilog", "test_sim_10.wpilog"),
        ("noextension", "noextension"),
        ("dir.d/test.wpilog", "dir.d/test_sim.wpilog"),
    ],
)
def test_add_path_suffix(path, expected):
    assert add_path_suffix(path, "_sim") == expected


@pytest.fixture
def temp_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(logfileutil.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.delenv(logfileutil.ENVIRONMENT_VARIABLE, raising=False)
    return tmp_path


def test_env_var_has_priority(temp_dir, monkeypatch):
    (temp_dir / logfileutil.ADVANTAGE_SCOPE_FILE_NAME).write_text("scope.wpilog")
    monkeypatch.setenv(logfileutil.ENVIRONMENT_VARIABLE, "env.wpilog")
    assert find_replay_log() == "env.wpilog"


def test_advantage_scope_file(temp_dir):
    (temp_dir / logfileutil.ADVANTAGE_SCOPE_FILE_NAME).write_text(
        "scope.wpilog\nignored\n"
    )
    assert find_replay_log() == "scope.wpilog"


def test_advantage_scope_missing_or_empty(temp_dir):
    assert logfileutil.find_replay_log_advantage_scope() is None
    (temp_dir / logfileutil.ADVANTAGE_SCOPE_FILE_NAME).write_text("")
    assert logfileutil.find_replay_log_advantage_scope() is None


def test_prompt_strips_quotes(temp_dir, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _prompt="": ' "C:\\logs\\a.wpilog" ')
    assert find_replay_log() == "C:\\logs\\a.wpilog"


def test_prompt_plain_path(temp_dir, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _prompt="": "a.wpilog")
    assert find_replay_log() == "a.wpilog"


def test_prompt_without_stdin_raises(temp_dir, monkeypatch):
    def raise_eof(_prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    with pytest.raises(EOFError, match="AKIT_LOG_PATH"):
        find_replay_log()


class _Mode(enum.Enum):
    FAST = 1


@dataclasses.dataclass
class _Inner:
    x: float = 1.5


@dataclasses.dataclass
class _Rec:
    count: int = 3
    name: str = "a"
    mode: _Mode = _Mode.FAST
    inner: _Inner = dataclasses.field(default_factory=_Inner)
    flags: list[bool] = dataclasses.field(default_factory=lambda: [True, False])


def test_put_dataclass_logs_fields():
    table = LogTable(0)
    table.put("Rec", _Rec())
    assert table.get_integer("Rec/count", -1) == 3
    assert table.get_string("Rec/name", "") == "a"
    assert table.get_string("Rec/mode", "") == "FAST"
    assert table.get_double("Rec/inner/x", 0.0) == 1.5
    assert table.get_boolean_array("Rec/flags", []) == [True, False]


def test_put_dataclass_type_is_not_treated_as_record():
    table = LogTable(0)
    table.put("Rec", _Rec)
    assert table.get_integer("Rec/count", -1) == -1


class _Color(enum.Enum):
    RED = 1
    BLUE = 2


def test_enum_logged_by_name_and_read_back():
    table = LogTable(0)
    table.put("c", _Color.BLUE)
    assert table.get_string("c", "") == "BLUE"
    assert table.get_enum("c", _Color.RED) is _Color.BLUE


def test_get_enum_defaults():
    table = LogTable(0)
    assert table.get_enum("missing", _Color.RED) is _Color.RED
    table.put("bad", "GREEN")
    assert table.get_enum("bad", _Color.RED) is _Color.RED


def test_enum_array_round_trip_and_defaults():
    table = LogTable(0)
    table.put("cs", [_Color.BLUE, _Color.RED])
    assert table.get_string_array("cs", []) == ["BLUE", "RED"]
    assert table.get_enum_array("cs", [_Color.RED]) == [_Color.BLUE, _Color.RED]
    assert table.get_enum_array("missing", [_Color.RED]) == [_Color.RED]
    assert table.get_enum_array("cs", []) == []
    table.put("bad", ["GREEN"])
    assert table.get_enum_array("bad", [_Color.RED]) == [_Color.RED]


def test_2d_array_round_trip():
    table = LogTable(0)
    table.put("m", [[1.0, 2.0], [3.0]])
    assert table.get_integer("m/length", -1) == 2
    assert table.get_double_array("m/0", []) == [1.0, 2.0]
    assert table.get_2d_array("m") == [[1.0, 2.0], [3.0]]


def test_2d_array_of_enums_and_strings():
    table = LogTable(0)
    table.put("e", [[_Color.RED], [_Color.BLUE, _Color.RED]])
    table.put("s", (("a", "b"), ("c",)))
    assert table.get_2d_array("e") == [["RED"], ["BLUE", "RED"]]
    assert table.get_2d_array("s") == [["a", "b"], ["c"]]


def test_2d_array_missing_returns_default():
    table = LogTable(0)
    assert table.get_2d_array("nope") is None
    assert table.get_2d_array("nope", [[1]]) == [[1]]


def test_2d_array_in_subtable_uses_prefix():
    table = LogTable(0, "/Sub/")
    table.put("m", [[1], [2]])
    assert table.get_2d_array("m") == [[1], [2]]
