# pykit-6107

[![CI](https://github.com/6107/pykit/actions/workflows/ci.yml/badge.svg)](https://github.com/6107/pykit/actions/workflows/ci.yml)
[![Code Quality](https://github.com/6107/pykit/actions/workflows/code-quality.yml/badge.svg)](https://github.com/6107/pykit/actions/workflows/code-quality.yml)
[![Security](https://github.com/6107/pykit/actions/workflows/bandit.yml/badge.svg)](https://github.com/6107/pykit/actions/workflows/bandit.yml)
[![Release](https://github.com/6107/pykit/actions/workflows/release.yml/badge.svg)](https://github.com/6107/pykit/actions/workflows/release.yml)
![Coverage gate: >= 90%](https://img.shields.io/badge/coverage%20gate-%E2%89%A590%25-brightgreen)
[![License](https://img.shields.io/github/license/6107/pykit)](LICENSE)
![Python 3.14 | 3.15](https://img.shields.io/badge/python-3.14%20%7C%203.15-blue)
![WPILib 2027.1.0b1](https://img.shields.io/badge/WPILib-2027.1.0b1-green)
![RobotPy 2027.1.0b1](https://img.shields.io/badge/RobotPy-2027.1.0b1-green)
![Platforms: Linux | Windows](https://img.shields.io/badge/platform-linux%20%7C%20windows-lightgrey)
![Status: beta](https://img.shields.io/badge/status-beta-orange)


This current check-in has not been tested on a robot. It has been exercised by the unit test suite (against the
RobotPy 2027.1.0b1 simulation HAL) and by the lib_6107 project (see below). I will remove this note once I have
tested it out under simulation on a robot...

---

This is a fork of the Westwood Robotics pykit project, which is a Pure-Python logging, telemetry,
and replay framework developed by [Team 1757](https://whsrobotics.org) for use on Python robots. 
pykit enables replaying log files to re-simulate robot code based on real data.

During the 2026 season, I ran across a few issues with the original pykit project, and I decided 
to fork it and make some improvements and fixes and unit test coverage. Also a bit of refactoring 
to make it in line with most python coding styles.

Since the 2026 season, AdvantageKit has been updated with improvement and to prepare it for the
2027 season and the changes to the wpilib and/or controller (SystemCore).  The Westwood 
pykit project has not been updated since 2026, and I have decided to continue to maintain this 
fork of the project.

Yesterday (12/19/2026) the first 2027 PR in the Westwood pykit was pushed before I got around
to providing my own PR. I had contacted the author, so hopefully what is here may help. I plan
to continue this project since I am very focused on minimizing logging overhead and sometime
after the game release for 2027, I will try and sync up the API should Westwood move to the
full snake_case calls. When I do, I plan to create a "Differences" section in this document
to help consumers of either library.

## lib_6107
[lib_6107](https://github.com/6107/frclib-6107) is the team's base library for common robot tasks and objects.
It no longer carries its own copy of pykit; it depends on this library, so pykit changes are made here directly.

## Tracking AdvantageKit
The [docs/pykit-akit](docs/pykit-akit) directory holds markdown documents I had github copilot generate to help
track changes in AdvantageKit and WestWood's pykit project. They may be of interest to you if you are trying to
track changes in those projects.

I will try to keep these up to date (perhaps every 3-5 weeks) until build season comes. I think build
season will be pretty busy with SystemCore challenges, so analysis of advantageKit will increase
in frequence for a while, but updates to this project will be less frequent

## Class, Function, and Variable Naming
I am working to get my fork of pykit as close to Python coding standards as possible.  
I have been using the [PEP8](https://peps.python.org/pep-0008/) and ruff to check for these changes.
For Classes & Functions I follow PEP 8 snake_case names. The pre-2027 camelCase names and the misspelled
`pykit.logdatareciever` module are no longer provided; there is no compatibility shim. Use the snake_case API
and `pykit.logdatareceiver`.

## Status and compatibility
This project is in **beta**. Version `2027.1.0b1.post1` tracks WPILib `2027.1-1.0-beta` / RobotPy `2027.1.0b1`
(the version is `<robotpy version>.postN`). The 2027 alpha releases are not supported.

- Python 3.14 or newer (CI also tests 3.15).
- RobotPy `2027.1.0b1` or newer, and [cpy6107](https://pypi.org/project/cpy6107/) `2027.1.0b1.post1` or newer.
- The RobotPy beta native wheels need glibc 2.41 or newer on Linux (for example Debian 13 "trixie"); Ubuntu 24.04
  (glibc 2.39) cannot install them. Windows and SystemCore are not affected.
- Because RobotPy 2027 is still published as pre-releases, use `uv` or `pip install --pre`.
- `LoggedNetworkButton` needs the optional `commands` extra (`pip install --pre robotpy-pykit[commands]`).

# Collaboration

If you are also interested in contributing to this project, please reach out to me at chip@bcsw.net
and I will try and respond as time allows.