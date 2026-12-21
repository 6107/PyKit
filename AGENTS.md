# AGENTS.md – Guide for AI Coding Agents

This document describes how to work on **pykit-6107** (PyPI name `robotpy-pykit`, import name `pykit`), Team
6107's fork of the Westwood Robotics PyKit project: a pure-Python logging, telemetry, and replay framework
for FRC robots (the Python counterpart of AdvantageKit).

## Project Overview

- Python **3.14+**, built with `uv_build`, dependencies managed with `uv` (`pyproject.toml`, `uv.lock`).
- Source in `src/pykit/`, tests in `tests/`, Sphinx docs in `docs/`, sample robots in `template_projects/`.
- Depends on the 2026+ RobotPy stack (`wpilib`, `pyntcore`, `robotpy-wpimath`, `robotpy-hal`, ...).
  `robotpy-commands-v2` is only needed for `LoggedNetworkButton` (the `commands` extra / dev group).

## Relationship to lib_6107 (IMPORTANT)

Most development happens **first** in the sibling project `../lib_6107` (GitHub: `6107/frclib-6107`),
under `src/lib_6107/pykit/`. This repo is periodically synchronized from that directory.

When porting changes from lib_6107:

1. Copy the changed modules from `../lib_6107/src/lib_6107/pykit/` into `src/pykit/`.
2. **Rewrite imports**: `lib_6107.pykit.*` → `pykit.*` (the package is `pykit` here, not `lib_6107.pykit`).
3. Port the matching tests from `../lib_6107/tests/pykit/` into `tests/` (also rewriting imports).
4. Run the test suite (below) before committing.

Do not make bug fixes only here if they belong upstream in lib_6107 — prefer fixing there first, then port,
so the two copies do not diverge. lib_6107 also has docs tracking AdvantageKit/Westwood PyKit changes
(`../lib_6107/docs/pykit-akit`).

## Directory Structure

```
pykit-6107/
├── src/pykit/
│   ├── logger.py            # Logger singleton – telemetry pipeline entry point
│   ├── loggedrobot.py       # LoggedRobot base class (replaces TimedRobot loop)
│   ├── logtable.py, logvalue.py     # Data model for logged values
│   ├── logreplaysource.py, logdatareceiver.py  # Replay input / output sinks (interfaces)
│   ├── logtracer.py         # LogTracer performance profiling spans
│   ├── alertlogger.py, autolog.py   # Alerts, @autolog input/output decorators
│   ├── mechanism/           # LoggedMechanism2d/Root2d/Object2d/Ligament2d
│   ├── LoggedNetworkButton.py
│   ├── inputs/              # Loggable wrappers (DriverStation, PowerDistribution, SystemStats)
│   ├── networktables/       # NT4Publisher and LoggedNetwork*/LoggedDashboardChooser inputs
│   └── wpilog/              # WPILOG reader/writer + constants
├── tests/                   # pytest suite (tests/networktables/ mirrors src layout)
├── docs/                    # Sphinx docs (docs/source, `make html` in docs/)
├── template_projects/       # diff_drive, kitbot_2025, skeleton example robots
├── .github/workflows/       # ci.yml (pytest + coverage on ubuntu/windows, uv build); release.yml (publish)
└── pyproject.toml, .pylintrc, .readthedocs.yaml
```

## Naming

This fork uses PEP 8 naming (snake_case methods/variables, enforced with ruff/pylint). There is no
backward-compatibility layer for the pre-2027 camelCase API or the misspelled `logdatareciever` module; use
the snake_case names and `pykit.logdatareceiver`.

- Mechanism2d classes live in `pykit/mechanism/` (matching AdvantageKit). `LoggedNetworkButton.py` keeps its
  CamelCase filename for upstream/lib_6107 compatibility; do not rename it casually.

## Developer Workflows

Run from the repo root.

```powershell
uv sync --group dev                 # create .venv and install deps (add --extra commands if needed)
uv run python -m pytest             # run tests (pythonpath=src, testpaths=tests)
uv run python -m pytest --cov=pykit # with coverage
uvx ruff check src tests            # lint (ruff is used for PEP 8 naming checks; not a project dependency)
uvx pylint src/pykit                # pylint, config in .pylintrc
uvx mypy src/pykit                  # optional type check, config in pyproject.toml
uv build                            # build sdist/wheel into dist/
```

- Tests must pass without a robot or simulator; they run against the RobotPy simulation HAL.
- `LoggedNetworkButton` tests need `robotpy-commands-v2` (in the dev group).
- Docs: `cd docs; make html` (Sphinx; `docs/source/pykit*.rst` are the module listings).

### Continuous Integration

`.github/workflows/ci.yml` runs pytest with branch coverage on ubuntu and windows (with a `--cov-fail-under`
ratchet and an HTML coverage artifact) and a `uv build` job; raise the threshold as coverage improves (see
`docs/pykit-work-todo.md`, Appendix A). `release.yml` is still inherited from upstream and not yet adapted;
a ruff/pre-commit `code-quality.yml` (modeled on `../lib_6107`) is pending until existing ruff findings are fixed.

## Key Concepts

- **Logger singleton** – all telemetry flows through `Logger` (e.g. `Logger.record_output`), not
  `SmartDashboard`. Modes: REAL, SIM, and REPLAY (driven by a `LogReplaySource`; replay is refused on a real robot).
- **LoggedRobot** – replaces `TimedRobot`; drives the loop, pulls inputs, writes outputs, and can run in
  replay at maximum speed with timing disabled.
- **Receivers/Sources** – `LogDataReceiver` implementations (`NT4Publisher`, `WPILOGWriter`) consume a
  `LogTable`; `WPILOGReader` is a `LogReplaySource`.
- **autolog** – `@autolog` / `@autologgable_output` / `autolog_output` decorators and `AutoLogInputManager` /
  `AutoLogOutputManager` serialize IO objects into a `LogTable`.
- **LogTracer** – span-based profiling that logs timings to the table.
- Compatibility with AdvantageKit/AdvantageScope log formats matters: avoid changing WPILOG or NT4 key
  layouts and `LogValue` type mapping without a strong reason.

## Conventions

- Follow PEP 8, with type hints where practical; match the style of surrounding code.
- Keep the library free of team-specific code — robot-specific helpers belong in lib_6107.
- Add or update tests in `tests/` for every behavior change; follow the `test_<module>.py` naming.
- Keep `README.md` in sync if you change user-facing behavior; `README_legacy.md` is the untouched upstream
  readme and should not be edited.
- Preserve license files (`LICENSE`, `AdvantageKit-License.md`, `WPILib-License.md`) and the
  `template_projects/*` license notices.
- Don't commit `.idea/`, `.venv/`, `dist/`, or coverage output.

## Troubleshooting

1. **`ModuleNotFoundError: pykit`** – run via `uv run` or ensure `src/` is on `PYTHONPATH` (pytest config
   already sets it).
2. **`ModuleNotFoundError: lib_6107.pykit...` after a port** – an import was not rewritten to `pykit.*`.
3. **`ModuleNotFoundError: pykit.logdatareciever` / camelCase name not found** – use the snake_case API and
   `pykit.logdatareceiver`; no compatibility aliases exist.
4. **Replay issues** – confirm the log path and that timing is disabled (`LoggedRobot` replay mode).
