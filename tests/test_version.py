import importlib.metadata

from pykit import version


def test_known_distribution(monkeypatch):
    monkeypatch.setattr(importlib.metadata, "version", lambda name: f"1.2.3-{name}")
    assert version.pykit_version() == "1.2.3-robotpy-pykit"
    assert version.wpilib_version() == "1.2.3-wpilib"


def test_missing_distribution_is_dev(monkeypatch):
    def missing(_name):
        raise importlib.metadata.PackageNotFoundError

    monkeypatch.setattr(importlib.metadata, "version", missing)
    assert version.pykit_version() == "dev"
    assert version.wpilib_version() == "dev"
