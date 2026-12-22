#!/usr/bin/env python3
"""Fail unless the git tag, project version and CHANGELOG agree.

The tag must be ``v<version>`` where ``<version>`` is ``[project].version`` in ``pyproject.toml``.

The version scheme is ``<robotpy version>.postN`` (``2027.1.0b1.post1`` is built against, and requires,
``wpilib>=2027.1.0b1``), so the lower bound of every RobotPy core dependency must equal the version with
``.postN`` stripped.

    python scripts/check_release.py v2027.1.0b1.post1
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# YYYY.MINOR.PATCH with optional PEP 440 pre/post suffix (a1, b2, rc1, .post3)
VERSION_FORMAT = re.compile(r"\d{4}\.\d+\.\d+(?:(?:a|b|rc)\d+)?(?:\.post\d+)?")
# RobotPy packages released in lock-step with wpilib; their lower bound must track the project version.
ROBOTPY_CORE = {
    "wpilib",
    "pyntcore",
    "robotpy-hal",
    "robotpy-wpimath",
    "robotpy-wpiutil",
    "robotpy-commands-v2",
}
REQUIREMENT = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9._-]+)\s*(?:\[[^\]]*\])?\s*(?P<spec>[^;]*)"
)


def check_wpilib_bounds(data: dict, version: str) -> list[str]:
    """Return errors for RobotPy core requirements whose lower bound is not ``version`` minus ``.postN``."""
    base = re.sub(r"\.post\d+$", "", version)
    project = data["project"]
    groups = {
        "[project] dependencies": project.get("dependencies", []),
        **{
            f"[project.optional-dependencies] {k}": v
            for k, v in project.get("optional-dependencies", {}).items()
        },
        **{
            f"[dependency-groups] {k}": [r for r in v if isinstance(r, str)]
            for k, v in data.get("dependency-groups", {}).items()
        },
    }
    errors: list[str] = []
    found_wpilib = False
    for section, requirements in groups.items():
        for requirement in requirements:
            match = REQUIREMENT.match(requirement)
            if not match or match["name"].lower() not in ROBOTPY_CORE:
                continue
            name = match["name"].lower()
            found_wpilib = found_wpilib or name == "wpilib"
            expected = f">={base}"
            if match["spec"].replace(" ", "") != expected:
                errors.append(
                    f"{section}: {name} must be '{expected}' (version {version}), found {requirement.strip()!r}"
                )
    if not found_wpilib:
        errors.append("no 'wpilib' requirement found in [project] dependencies")
    return errors


def check(tag: str | None) -> list[str]:
    """Return a list of consistency errors (empty when the release is consistent)."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version: str = data["project"]["version"]
    errors: list[str] = []

    if not VERSION_FORMAT.fullmatch(version):
        errors.append(
            f"version {version!r} is not 'YYYY.MINOR.PATCH[aN|bN|rcN][.postN]'"
        )
    if tag is not None and tag != f"v{version}":
        errors.append(
            f"tag {tag!r} does not match version {version!r} (expected v{version})"
        )

    errors.extend(check_wpilib_bounds(data, version))

    cz_version = data.get("tool", {}).get("commitizen", {}).get("version")
    if cz_version != version:
        errors.append(
            f"[tool.commitizen] version {cz_version!r} != project version {version!r}"
        )

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if not re.search(
        rf"^## v?{re.escape(version)}(?:[\s\-].*)?$", changelog, re.MULTILINE
    ):
        errors.append(f"CHANGELOG.md has no '## v{version}' section")
    return errors


def main() -> int:
    """Run the check; tag is optional first argument."""
    tag = sys.argv[1] if len(sys.argv) > 1 else None
    errors = check(tag)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if not errors:
        print("release check OK")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
