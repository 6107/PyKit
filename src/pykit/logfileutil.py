"""
Helpers for locating and naming log files (port of AdvantageKit's ``LogFileUtil``).

``find_replay_log`` resolves a replay log using, in priority order:

1. the ``AKIT_LOG_PATH`` environment variable
2. the log currently open in AdvantageScope (``akit-log-path.txt`` in the temp directory)
3. a prompt on standard input
"""

import os
import re
import tempfile
from pathlib import Path

ENVIRONMENT_VARIABLE = "AKIT_LOG_PATH"
ADVANTAGE_SCOPE_FILE_NAME = "akit-log-path.txt"


def add_path_suffix(path: str, suffix: str) -> str:
    """
    Add a suffix to a path ("test.wpilog" -> "test_sim.wpilog"). If the basename already ends with
    the suffix, an index is added instead ("test_sim.wpilog" -> "test_sim_2.wpilog"). Paths with no
    extension are returned unchanged.
    """
    dot_index = path.rfind(".")
    if dot_index == -1:
        return path
    basename, extension = path[:dot_index], path[dot_index:]
    if basename.endswith(suffix):
        return f"{basename}_2{extension}"
    if re.fullmatch(f".+{suffix}_[0-9]+", basename):
        split_index = basename.rfind("_")
        index = int(basename[split_index + 1 :])
        return f"{basename[:split_index]}_{index + 1}{extension}"
    return f"{basename}{suffix}{extension}"


def find_replay_log_env_var() -> str | None:
    """Return the log path from ``AKIT_LOG_PATH``, or None if unset."""
    return os.environ.get(ENVIRONMENT_VARIABLE)


def find_replay_log_advantage_scope() -> str | None:
    """Return the path of the log open in AdvantageScope, or None if unavailable."""
    try:
        with (Path(tempfile.gettempdir()) / ADVANTAGE_SCOPE_FILE_NAME).open(
            encoding="utf-8"
        ) as file:
            return file.readline().rstrip("\r\n") or None
    except OSError:
        return None


def find_replay_log_user() -> str:
    """Prompt for a log path on standard input."""
    try:
        return input("[pykit] Enter path to log file: ")
    except EOFError as error:
        raise EOFError(
            f"Standard input is unavailable. Provide a log path via the {ENVIRONMENT_VARIABLE} environment "
            "variable or open a log in AdvantageScope."
        ) from error


def find_replay_log() -> str:
    """Find a replay log: environment variable, then AdvantageScope, then a stdin prompt."""
    env_path = find_replay_log_env_var()
    if env_path:
        print(
            f'[pykit] Replaying log from {ENVIRONMENT_VARIABLE} environment variable: "{env_path}"'
        )
        return env_path

    scope_path = find_replay_log_advantage_scope()
    if scope_path:
        print(f'[pykit] Replaying log from AdvantageScope: "{scope_path}"')
        return scope_path

    print(
        f"[pykit] No log provided with the {ENVIRONMENT_VARIABLE} environment variable or through AdvantageScope."
    )
    filename = find_replay_log_user().strip()
    if len(filename) >= 2 and filename[0] in "'\"" and filename[-1] == filename[0]:
        filename = filename[1:-1]
    return filename
