# AGENTS.md – Guide for AI Coding Agents

This document describes how to work on **pykit-6107** (PyPI name `robotpy-pykit`, import name `pykit`), Team
6107's fork of the Westwood Robotics pykit project: a pure-Python logging, telemetry, and replay framework
for FRC robots (the Python counterpart of AdvantageKit).

## Project Overview

- Python **3.14+** (CI also runs 3.15), built with `uv_build`, dependencies managed with `uv` (`pyproject.toml`, `uv.lock`).
- Source in `src/pykit/`, tests in `tests/`, Sphinx docs in `docs/`, sample robots in `template_projects/`.
- Depends on the 2027 beta RobotPy stack (`2027.1.0b1`; no 2027 alpha support) (`wpilib`, `pyntcore`, `robotpy-wpimath`, `robotpy-hal`, ...).
  `robotpy-commands-v2` is only needed for `LoggedNetworkButton` (the `commands` extra / dev group).

## Relationship to lib_6107

lib_6107 (sibling project `../lib_6107`, GitHub `6107/frclib-6107`) no longer contains its own copy of pykit; it
depends on this library (locally through an editable `../pykit-6107` uv source). Develop and fix pykit here
directly; there is no porting step and no import rewriting. When you change public API, check how lib_6107
uses it. AdvantageKit/Westwood pykit tracking docs live in `docs/pykit-akit`.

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

`.github/workflows/ci.yml` runs pytest with branch coverage on ubuntu and windows (Python 3.14 and 3.15; Linux jobs run in a `debian:trixie` container because the beta wheels need glibc >= 2.41) with a
`--cov-fail-under` ratchet and an HTML coverage artifact, plus a `uv build` job; raise the threshold as coverage improves (see
`docs/pykit-work-todo.md`, Appendix A). `release.yml` is tag-driven (verify, test, build, wheel smoke test, TestPyPI, PyPI, GitHub Release; see
`docs/RELEASING.md`). `code-quality.yml` and `bandit.yml` run on `main`.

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
2. **`ModuleNotFoundError: pykit.logdatareciever` / camelCase name not found** – use the snake_case API and
   `pykit.logdatareceiver`; no compatibility aliases exist.
3. **Replay issues** – confirm the log path and that timing is disabled (`LoggedRobot` replay mode).
