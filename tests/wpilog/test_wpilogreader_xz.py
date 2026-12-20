import lzma

from wpilog import DataLogWriter

from pykit.wpilog import wpilogconstants
from pykit.wpilog.wpilogreader import WPILOGReader


def _write_log(path):
    writer = DataLogWriter(str(path), wpilogconstants.extraHeader)
    entry = writer.start("/Timestamp", "int64", wpilogconstants.entryMetadata, 0)
    writer.append_integer(entry, 5, 0)
    writer.flush()
    writer.stop()
    del writer


def test_wpilogxz_is_decompressed_and_read(tmp_path):
    plain = tmp_path / "a.wpilog"
    _write_log(plain)
    xz = tmp_path / "a.wpilogxz"
    xz.write_bytes(lzma.compress(plain.read_bytes()))

    reader = WPILOGReader(str(xz))
    reader.start()

    assert reader._is_valid is True


def test_plain_wpilog_still_read_from_path(tmp_path):
    plain = tmp_path / "a.wpilog"
    _write_log(plain)

    reader = WPILOGReader(str(plain))
    reader.start()

    assert reader._is_valid is True
    assert reader._data is None
