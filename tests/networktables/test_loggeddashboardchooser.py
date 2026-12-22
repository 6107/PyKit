"""Tests for LoggedDashboardChooser, backed by a real tunables Selectable and in-memory backend."""

from enum import Enum

from pykit.logger import Logger
from pykit.logtable import LogTable
from pykit.networktables.loggeddashboardchooser import LoggedDashboardChooser
from pykit.networktables.loggednetworkinput import LoggedNetworkInput


class Mode(Enum):
    NONE = 0
    SCORE = 1
    CROSS = 2


def make_chooser(key="Auto"):
    chooser = LoggedDashboardChooser[Mode](key)
    chooser.set_default_option("None", Mode.NONE)
    chooser.add_option("Score", Mode.SCORE)
    chooser.add_option("Cross", Mode.CROSS)
    return chooser


class TestInitialization:
    def test_is_logged_network_input(self):
        assert isinstance(LoggedDashboardChooser("Auto"), LoggedNetworkInput)

    def test_registers_with_logger(self):
        chooser = LoggedDashboardChooser("Auto")
        assert chooser in Logger.tunable_inputs

    def test_empty_chooser_has_no_selection(self):
        chooser = LoggedDashboardChooser("Auto")
        assert chooser.selected_value == ""
        assert chooser.get_selected() is None

    def test_publishes_selectable_under_key(self, tunable_env):
        make_chooser("Auto")
        assert tunable_env.backend.get_string("Auto/default") == "None"
        assert tunable_env.backend.get_string_vector("Auto/options") == [
            "None",
            "Score",
            "Cross",
        ]


class TestOptions:
    def test_default_option_selected_after_periodic(self):
        chooser = make_chooser()
        chooser.periodic()
        assert chooser.selected_value == "None"
        assert chooser.get_selected() is Mode.NONE

    def test_add_option_stores_value(self):
        chooser = make_chooser()
        assert chooser.options == {
            "None": Mode.NONE,
            "Score": Mode.SCORE,
            "Cross": Mode.CROSS,
        }

    def test_options_published_in_order(self, tunable_env):
        chooser = make_chooser()
        chooser.add_option("Extra", Mode.NONE)
        assert tunable_env.backend.get_string_vector("Auto/options")[-1] == "Extra"

    def test_set_default_option_replaces_default(self, tunable_env):
        chooser = make_chooser()
        chooser.set_default_option("Score", Mode.SCORE)
        chooser.periodic()
        assert chooser.get_selected() is Mode.SCORE
        assert tunable_env.backend.get_string("Auto/default") == "Score"

    def test_options_with_unhashable_free_values(self):
        chooser = LoggedDashboardChooser("Auto")
        chooser.add_option("A", [1, 2])
        chooser.set_default_option("B", {"x": 1})
        chooser.periodic()
        assert chooser.get_selected() == {"x": 1}


class TestSelection:
    def test_operator_selection_seen_after_periodic(self, tunable_env):
        chooser = make_chooser()
        chooser.periodic()
        tunable_env.operator_set("Auto/selected", "Score")
        chooser.periodic()
        assert chooser.get_selected() is Mode.SCORE

    def test_unknown_operator_selection_falls_back_to_default(self, tunable_env):
        chooser = make_chooser()
        tunable_env.operator_set("Auto/selected", "Bogus")
        chooser.periodic()
        assert chooser.get_selected() is Mode.NONE


class TestOnChange:
    def test_callback_fires_once_per_change(self, tunable_env):
        chooser = make_chooser()
        chooser.periodic()
        seen = []
        chooser.on_change(seen.append)
        chooser.periodic()
        assert seen == []
        tunable_env.operator_set("Auto/selected", "Cross")
        chooser.periodic()
        chooser.periodic()
        assert seen == [Mode.CROSS]

    def test_callback_registered_before_first_selection(self):
        chooser = LoggedDashboardChooser[Mode]("Auto")
        seen = []
        chooser.on_change(seen.append)
        chooser.set_default_option("None", Mode.NONE)
        chooser.periodic()
        assert seen == [Mode.NONE]

    def test_no_callback_when_nothing_selected(self):
        chooser = LoggedDashboardChooser("Auto")
        seen = []
        chooser.on_change(seen.append)
        chooser.periodic()
        assert seen == []


class TestLoggingAndReplay:
    def test_to_log_key(self):
        chooser = make_chooser()
        chooser.periodic()
        table = LogTable(0)
        chooser.to_log(table, "NetworkInputs/Tunables")
        assert table.get("NetworkInputs/Tunables/Auto", None) == "None"

    def test_periodic_logs_under_tunables_prefix(self, tunable_env):
        entry = tunable_env.start_logger()
        chooser = make_chooser()
        tunable_env.operator_set("Auto/selected", "Score")
        chooser.periodic()
        assert entry.get("NetworkInputs/Tunables/Auto", None) == "Score"

    def test_replay_restores_selection_from_log(self, tunable_env):
        entry = tunable_env.start_logger()
        chooser = make_chooser()
        entry.put("NetworkInputs/Tunables/Auto", "Cross")
        tunable_env.enable_replay()
        tunable_env.operator_set("Auto/selected", "Score")
        chooser.periodic()
        assert chooser.selected_value == "Cross"
        assert chooser.get_selected() is Mode.CROSS

    def test_replay_fires_callback_on_logged_change(self, tunable_env):
        entry = tunable_env.start_logger()
        chooser = make_chooser()
        seen = []
        chooser.on_change(seen.append)
        tunable_env.enable_replay()
        entry.put("NetworkInputs/Tunables/Auto", "Score")
        chooser.periodic()
        assert seen == [Mode.SCORE]

    def test_from_log_missing_keeps_current_selection(self):
        chooser = make_chooser()
        chooser.periodic()
        chooser.from_log(LogTable(0), "NetworkInputs/Tunables")
        assert chooser.selected_value == "None"
