"""Validate the built distributions and smoke-test the wheel in clean environments.

Usage:
    python scripts/validate_distribution.py dist --python 3.12 --python 3.15
"""

from __future__ import annotations

import argparse
import email
import email.message
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DEPENDENCIES = {"structlog", "tenacity"}
DEVELOPMENT_DIRECTORIES = {
    ".github",
    "benchmarks",
    "docs",
    "examples",
    "refresh-engine-skills",
    "scripts",
    "tests",
}

SMOKE_TEST = """
import asyncio
import sys
from importlib.util import find_spec

import refresh_engine
from refresh_engine import (
    DiscoveryResult,
    RefreshEngine,
    RefreshEngineConfig,
    RefreshRequest,
    Resource,
    ResourceSnapshot,
    ResourceSource,
)


class Source(ResourceSource):
    async def discover(self):
        return DiscoveryResult([Resource("smoke")])

    async def snapshot(self, resource, /):
        return ResourceSnapshot(resource.resource_id, content="ok")


async def operation(context, /):
    assert context.snapshot.resource_id == context.resource.resource_id


async def main():
    config = RefreshEngineConfig(source=Source(), operation=operation)
    async with RefreshEngine(config) as engine:
        result = await engine.refresh(RefreshRequest())
    assert result.refreshed_count == 1, result


asyncio.run(main())
assert refresh_engine.__version__ == sys.argv[1], refresh_engine.__version__
assert "refresh_engine.otel" not in sys.modules
assert find_spec("opentelemetry") is None
print("smoke test passed on Python", sys.version.split()[0])
"""


def fail(message: str) -> NoReturn:
    raise SystemExit(f"distribution validation failed: {message}")


def project_version() -> str:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    return project["version"]


def requirement_name(requirement: str) -> str:
    match = re.match(r"[A-Za-z0-9._-]+", requirement)
    if match is None:
        fail(f"unparsable requirement: {requirement!r}")
    return match.group(0).lower().replace("_", "-")


def validate_wheel(wheel: Path, version: str, requires_python: str) -> None:
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata_files = [
            name for name in names if name.endswith(".dist-info/METADATA")
        ]
        if len(metadata_files) != 1:
            fail("the wheel must contain exactly one METADATA file")
        metadata = email.message_from_bytes(archive.read(metadata_files[0]))
    if "refresh_engine/py.typed" not in names:
        fail("the wheel does not contain the py.typed marker")
    if any(DEVELOPMENT_DIRECTORIES.intersection(name.split("/")) for name in names):
        fail("the wheel contains development-only files")
    if not any(name.endswith(".dist-info/licenses/LICENSE") for name in names):
        fail("the wheel does not contain the license file")
    validate_metadata(metadata, version, requires_python)


def specifiers(value: str | None) -> set[str]:
    return {item.strip() for item in (value or "").split(",") if item.strip()}


def validate_metadata(
    metadata: email.message.Message, version: str, requires_python: str
) -> None:
    expected = {
        "Name": "refresh-engine",
        "Version": version,
        "License-Expression": "Apache-2.0",
        "Description-Content-Type": "text/markdown",
    }
    for field, value in expected.items():
        if metadata[field] != value:
            fail(f"{field} is {metadata[field]!r}, expected {value!r}")
    if specifiers(metadata["Requires-Python"]) != specifiers(requires_python):
        fail(f"Requires-Python is {metadata['Requires-Python']!r}")
    dependencies = {
        requirement_name(requirement)
        for requirement in metadata.get_all("Requires-Dist", [])
        if "extra ==" not in requirement
    }
    if dependencies != RUNTIME_DEPENDENCIES:
        fail(f"runtime dependencies are {sorted(dependencies)}")
    urls = {url.split(",", 1)[0] for url in metadata.get_all("Project-URL", [])}
    if not {"Homepage", "Documentation", "Repository", "Issues", "Changelog"} <= urls:
        fail(f"project URLs are incomplete: {sorted(urls)}")
    if "Typing :: Typed" not in metadata.get_all("Classifier", []):
        fail("the Typing :: Typed classifier is missing")
    if "otel" not in metadata.get_all("Provides-Extra", []):
        fail("the optional otel extra is missing")


def validate_sdist(sdist: Path) -> None:
    with tarfile.open(sdist, "r:gz") as archive:
        names = [name.split("/", 1)[1] for name in archive.getnames() if "/" in name]
    required = {
        "LICENSE",
        "README.md",
        "pyproject.toml",
        "src/refresh_engine/__init__.py",
        "src/refresh_engine/py.typed",
    }
    missing = required - set(names)
    if missing:
        fail(f"the sdist is missing {sorted(missing)}")
    unexpected = [
        name
        for name in names
        if name.startswith(
            (
                ".github/",
                "benchmarks/",
                "docs/",
                "examples/",
                "refresh-engine-skills/",
                "scripts/",
            )
        )
    ]
    if unexpected:
        fail(f"the sdist contains unexpected files: {unexpected[:5]}")


def smoke_test(distribution: Path, version: str, python: str) -> None:
    with tempfile.TemporaryDirectory(prefix="refresh-engine-smoke-") as directory:
        venv = Path(directory) / "venv"
        subprocess.run(
            ["uv", "venv", "--quiet", "--python", python, str(venv)], check=True
        )
        executable = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        install = ["uv", "pip", "install", "--quiet", "--python", str(executable)]
        subprocess.run([*install, str(distribution)], check=True)
        subprocess.run(
            [str(executable), "-W", "error", "-c", SMOKE_TEST, version],
            check=True,
            cwd=directory,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate built distributions.")
    parser.add_argument("dist", nargs="?", default="dist", type=Path)
    parser.add_argument(
        "--python",
        action="append",
        dest="pythons",
        help="Python version for the wheel smoke test; may be repeated",
    )
    arguments = parser.parse_args()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    version = project_version()
    wheels = sorted(arguments.dist.glob("refresh_engine-*.whl"))
    sdists = sorted(arguments.dist.glob("refresh_engine-*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        fail("expected exactly one wheel and one sdist")
    validate_wheel(wheels[0], version, project["requires-python"])
    validate_sdist(sdists[0])
    pythons = arguments.pythons or ["3.12"]
    for python in pythons:
        smoke_test(wheels[0].resolve(), version, python)
    print("smoke-testing the sdist", flush=True)
    smoke_test(sdists[0].resolve(), version, pythons[0])
    print("distribution validation passed")


if __name__ == "__main__":
    sys.exit(main())
