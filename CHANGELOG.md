# Changelog

All notable changes to the **pykit_6107** project will be documented in this file.
This project adheres to [Semantic Versioning](https://semver.org) and formats logs via [Commitizen](https://github.com).

The version format we will use until the first 2027 wpilib release is
`<WPILib version>.postN`: `2027.1.0b1.post1` - `2027.1.0b1.post<#>` is built against, and requires, `wpilib==2027.1.0b1`.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

<!-- cz-countdown-start -->

## v2027.1.0b1.post1 - 12/22/2026

First beta release. Built against, and requires, WPILib `2027.1-1.0-beta` / RobotPy `2027.1.0b1` and
`cpy6107 >= 2027.1.0b1.post1`. Support for the 2027 alpha releases (including `2027.0.0a8`) is dropped.

### Changed

- Version scheme is `<robotpy version>.postN`; project is now classified `Development Status :: 4 - Beta` and lists Python 3.15.
- Raised the lower bound of `wpilib`, `pyntcore`, `robotpy-hal`, `robotpy-wpimath`, `robotpy-wpiutil`, `robotpy-commands-v2` and `cpy6107` to the beta versions.
- `scripts/check_release.py` verifies that the lower bound of every RobotPy core dependency equals the project version without `.postN`.
- `scripts/bump-version.ps1` accepts the three-component `YYYY.MINOR.PATCH[bN][.postN]` version.
- Removed the C++ build tools (`cmake`, `nanobind`, `scikit-build-core`) from the dev group; `cpy6107` is installed as a wheel.
- CI workflows no longer reference the retired `2027-support` branch.
- `LoggedRobot` no longer calls `simulation_init()`; `simulation_start()` is run by the base class.
- `LoggedDriverStation` reads match/robot state from `wpilib.MatchState` and `wpilib.RobotState`.
- `LoggedDashboardChooser` reads the selection with `Selectable.get_selected_name()`.

### Removed

- `LoggedSystemStats` keys `Comments`, `RSLState` and `3v3CurrentVolts` (no longer in `RobotController`).

### Added

- `LoggedSystemStats` keys `CPU/Utilization`, `RAMAvailable`, `StorageAvailable` and `BrownoutCount`.
- Real-API (non-mocked) tests for the driver station, system stats and struct logging.

## v2027.0.0a8 - 12/20/2026

### Changed

n/a

### Added

Everything needed to get where I am at.  See the README.md for more information.
The Changelog going forward will be kept better since we are approaching kickoff in a few weeks. 

## v2027.0.0a8

- Initial changelog; see git history for earlier changes.
