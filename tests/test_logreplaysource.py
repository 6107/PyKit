"""Tests for the abstract LogReplaySource interface."""

import pytest

from pykit.logreplaysource import LogReplaySource
from pykit.logtable import LogTable


def test_timestamp_key_default():
    assert LogReplaySource.timestampKey == "/Timestamp"


def test_start_must_be_implemented():
    with pytest.raises(NotImplementedError):
        LogReplaySource().start()


def test_update_table_must_be_implemented():
    with pytest.raises(NotImplementedError):
        LogReplaySource().update_table(LogTable(0))


def test_end_is_a_noop():
    assert LogReplaySource().end() is None


def test_subclass_can_drive_table():
    class Source(LogReplaySource):
        def __init__(self):
            self.n = 0

        def start(self):
            self.n = 0

        def update_table(self, _table):
            self.n += 1
            _table.timestamp = self.n
            return self.n < 3

    src, table = Source(), LogTable(0)
    src.start()
    results = [src.update_table(table) for _ in range(3)]
    assert results == [True, True, False]
    assert table.timestamp == 3
