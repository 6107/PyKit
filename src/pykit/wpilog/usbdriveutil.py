"""USB drive path helpers for Systemcore (port of AdvantageKit's ``USBDriveUtil``)."""

from wpilib import RobotBase

USB_DRIVE_PREFIXES = ("/U", "/V", "/W", "/X", "/Y", "/Z")


def get_usb_drive_prefix(path: str | None) -> str | None:
    """
    Return the uppercase USB prefix if ``path`` is on a Systemcore USB drive (real robot only).

    Paths like ``/u/logs`` and ``/U`` match; ``/Users`` does not.
    """
    if path is None or not RobotBase.is_real():
        return None
    upper = path.upper()
    for prefix in USB_DRIVE_PREFIXES:
        if upper == prefix or upper.startswith(prefix + "/"):
            return prefix
    return None


def normalize_usb_path(path: str) -> str:
    """Use the uppercase (non-symlink) USB prefix, e.g. ``/u/logs`` -> ``/U/logs``."""
    prefix = get_usb_drive_prefix(path)
    if prefix is None:
        return path
    return prefix + path[len(prefix) :]
