# pykit Skeleton Project

This is a skeleton project for a FRC Robot using the pykit framework.

## Basic Usage

Ensure you have [python 3.14+](https://www.python.org/downloads/) and [uv](https://docs.astral.sh/uv/getting-started/installation/) are installed.

```sh
uv sync
```
should deal with all the installation details. This template targets the RobotPy 2027 beta
(`2027.1.0b1`), which is published as pre-releases; the project's `pyproject.toml` already allows them for `uv`.

## Running

To simulate the robot, use the following:

```sh
uv run -- robotpy --main src sim
```

To run back a log file in replay mode, set the `LOG_PATH` environment variable and then run in simulation

An example is to run the following:

```sh
LOG_PATH=/path/to/log/file.wpilog uv run -- robotpy --main src sim
```

## On real hardware

On real hardware, to deploy onto a robot use the following

```sh
uv run -- robotpy --main src deploy
```
