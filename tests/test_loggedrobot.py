from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from commands2 import CommandScheduler

from pykit import loggedrobot as mod
from pykit.loggedrobot import LoggedRobot

TimedCommandRobot = mod.TimedCommandRobot


def make_robot(**kwargs):
    return LoggedRobot(**kwargs)


@pytest.fixture(scope="module")
def _shared_robot():
    # Constructing many native robot objects in one process can hang, so build one and reset per test.
    return make_robot(period=0.02)


@pytest.fixture
def robot(_shared_robot):
    r = _shared_robot
    r._overrun_count = 0
    r._init_end = 0
    r._is_simulation = True
    r._scheduler = CommandScheduler.get_instance()
    return r


@pytest.fixture
def logger_mock():
    with patch.object(mod, "Logger") as lg:
        yield lg


@pytest.fixture
def base_start():
    with patch.object(TimedCommandRobot, "start_competition") as start:
        yield start


def test_period_and_defaults(robot):
    assert robot.period == 0.02
    assert robot._watchdog_timeout == pytest.approx(0.04)
    assert robot._overrun_count == 0


def test_watchdog_timeout_never_below_period():
    r = make_robot(period=0.05, watchdog_timeout=0.01)
    assert r._watchdog_timeout == 0.05
    r = make_robot(period=0.05, watchdog_timeout=0.2)
    assert r._watchdog_timeout == 0.2


def test_robot_init_default_is_noop(robot):
    assert robot.robot_init() is None


def test_start_competition_success_path(robot, logger_mock, base_start):
    calls = []
    robot.robot_init = lambda: calls.append("init")
    robot._is_simulation = True
    robot.simulation_init = lambda: calls.append("sim")
    logger_mock.start_receiver.side_effect = lambda: calls.append("receiver")
    base_start.side_effect = lambda: calls.append("loop")

    with patch.object(mod.RobotController, "get_monotonic_time", return_value=1234):
        robot.start_competition()

    assert calls == ["init", "sim", "receiver", "loop"]
    assert robot._init_end == 1234
    logger_mock.periodic_after_user.assert_called_once_with(1234, 0)
    logger_mock.end.assert_not_called()


def test_start_competition_skips_simulation_init_on_real_robot(robot, logger_mock, base_start):
    robot._is_simulation = False
    robot.simulation_init = MagicMock()
    robot.start_competition()
    robot.simulation_init.assert_not_called()
    base_start.assert_called_once()


def test_start_competition_loop_exception_is_logged_and_reraised(robot, logger_mock, base_start):
    base_start.side_effect = RuntimeError("loop boom")
    with pytest.raises(RuntimeError, match="loop boom"):
        robot.start_competition()
    logger_mock.periodic_after_user.assert_called_with(0, 0)
    logger_mock.end.assert_called_once()


def test_start_competition_init_exception_is_reraised(robot, logger_mock, base_start):
    robot.robot_init = MagicMock(side_effect=ValueError("init boom"))
    with pytest.raises(ValueError, match="init boom"):
        robot.start_competition()
    base_start.assert_not_called()
    logger_mock.start_receiver.assert_not_called()
    logger_mock.end.assert_called_once()


def test_end_competition_clears_scheduler(robot):
    robot.clear_scheduler = MagicMock()
    with patch.object(TimedCommandRobot, "end_competition") as base_end:
        robot.end_competition()
    robot.clear_scheduler.assert_called_once()
    base_end.assert_called_once()


def test_before_user_loop_clears_tracer_then_logs(robot, logger_mock):
    order = []
    with patch.object(mod.LogTracer, "clear", side_effect=lambda: order.append("clear")):
        logger_mock.periodic_before_user.side_effect = lambda: order.append("before")
        robot.before_user_loop()
    assert order == ["clear", "before"]


def test_after_user_loop_converts_timing_to_microseconds(robot, logger_mock):
    robot.after_user_loop(SimpleNamespace(user_time=0.003, pre_user_time=0.001))
    logger_mock.periodic_after_user.assert_called_once_with(3000, 1000)


def test_after_user_loop_suppresses_exceptions(robot, logger_mock):
    logger_mock.periodic_after_user.side_effect = RuntimeError("fms")
    robot.after_user_loop(SimpleNamespace(user_time=0.003, pre_user_time=0.001))


def test_overrun_callback_counts_and_report_is_noop(robot):
    robot._overrun_callback(MagicMock())
    robot._overrun_callback(MagicMock(), 1, key=2)
    assert robot._overrun_count == 2
    assert robot.report_loop_overrun(1, 2, x=3) is None


def test_run_command_scheduler_profiles_and_runs(robot):
    robot._scheduler = MagicMock()
    with patch.object(mod.LogTracer, "reset_outer") as reset, patch.object(mod.LogTracer, "record_total") as total:
        robot._run_command_scheduler()
    reset.assert_called_once_with("CommandScheduler")
    robot._scheduler.run.assert_called_once()
    total.assert_called_once()


def test_run_command_scheduler_records_total_on_exception(robot):
    robot._scheduler = MagicMock()
    robot._scheduler.run.side_effect = RuntimeError("cmd")
    with patch.object(mod.LogTracer, "reset_outer"), patch.object(mod.LogTracer, "record_total") as total:
        with pytest.raises(RuntimeError):
            robot._run_command_scheduler()
    total.assert_called_once()
