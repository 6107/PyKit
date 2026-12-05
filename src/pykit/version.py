"""Version lookups used for logging (AdvantageKit's ``AdvantageKitVersion`` / ``WPILibVersion``)."""

import importlib.metadata

UNKNOWN_VERSION = "dev"


def _dist_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return UNKNOWN_VERSION


def pykit_version() -> str:
    """Installed pykit version, or "dev" when running from an uninstalled source tree."""
    return _dist_version("robotpy-pykit")


def wpilib_version() -> str:
    """Installed WPILib (RobotPy) version, or "dev" if it cannot be determined."""
    return _dist_version("wpilib")
