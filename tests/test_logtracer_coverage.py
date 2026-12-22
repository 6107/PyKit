"""LogTracer tests: span timing, nesting and logging keys."""

from unittest.mock import patch

import pytest

from pykit.logtracer import LogTracer


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


@pytest.fixture
def tracer():
    clock = Clock()
    LogTracer.clear()
    LogTracer._prefix = ""
    with (
        patch("pykit.logtracer.RobotController.get_monotonic_time", clock),
        patch("pykit.logtracer.Logger.record_output") as rec,
    ):
        yield clock, rec
    LogTracer.clear()


def outputs(rec):
    return {c.args[0]: c.args[1] for c in rec.call_args_list}


def test_reset_outer_sets_state(tracer):
    clock, _ = tracer
    clock.now = 5_000
    LogTracer.reset_outer("Op")
    assert (LogTracer._prefix, LogTracer._outer_start, LogTracer._inner_start) == (
        "Op",
        5_000,
        5_000,
    )
    assert LogTracer._depth == 1


def test_reset_moves_only_inner_timer(tracer):
    clock, _ = tracer
    LogTracer.reset_outer("Op")
    clock.now = 7_000
    LogTracer.reset()
    assert LogTracer._inner_start == 7_000
    assert LogTracer._outer_start == 0


def test_record_logs_ms_since_last_mark_and_resets_inner(tracer):
    clock, rec = tracer
    LogTracer.reset_outer("Op")
    clock.now = 2_000_000
    LogTracer.record("A")
    clock.now = 5_000_000
    LogTracer.record("B")
    assert outputs(rec) == {"LogTracer/Op/AMS": 2.0, "LogTracer/Op/BMS": 3.0}


def test_record_total_uses_outer_start_and_closes_block(tracer):
    clock, rec = tracer
    LogTracer.reset_outer("Op")
    clock.now = 1_000_000
    LogTracer.record("A")
    clock.now = 4_000_000
    LogTracer.record_total()
    assert outputs(rec)["LogTracer/Op/TotalMS"] == 4.0
    assert LogTracer._depth == 0


def test_nested_blocks_restore_enclosing_state(tracer):
    clock, rec = tracer
    LogTracer.reset_outer("Outer")
    clock.now = 1_000_000
    LogTracer.record("Pre")
    clock.now = 2_000_000
    LogTracer.reset_outer("Inner")
    clock.now = 3_000_000
    LogTracer.record_total()
    assert LogTracer._prefix == "Outer"
    assert LogTracer._depth == 1
    clock.now = 5_000_000
    LogTracer.record("Post")
    LogTracer.record_total()
    out = outputs(rec)
    assert out["LogTracer/Inner/TotalMS"] == 1.0
    assert (
        out["LogTracer/Outer/PostMS"] == 4.0
    )  # inner timer restored to the "Pre" mark
    assert out["LogTracer/Outer/TotalMS"] == 5.0
    assert LogTracer._depth == 0


def test_record_total_without_block_does_not_go_negative(tracer):
    _, rec = tracer
    LogTracer.record_total()
    assert LogTracer._depth == 0
    assert rec.call_count == 1


def test_max_depth_drops_oldest_parent(tracer):
    for i in range(LogTracer.MAX_DEPTH + 5):
        LogTracer.reset_outer(f"P{i}")
    assert len(LogTracer._parents) == LogTracer.MAX_DEPTH
    assert LogTracer._parents[0][0] == "P4"


def test_clear_discards_open_blocks(tracer):
    LogTracer.reset_outer("A")
    LogTracer.reset_outer("B")
    LogTracer.clear()
    assert LogTracer._parents == [] and LogTracer._depth == 0
