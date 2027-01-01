"""Record which inputs produced an output directory. Standard library only.

``compile`` writes ``<out>/.bash2yaml/manifest.json``. ``verify`` and the
skip-if-unchanged check read it. Paths are relative to the input directory, so a
manifest committed on one machine checks out on another.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from bash2yaml.commands.compile_not_bash import _INTERPRETER_EXTS
from bash2yaml.utils.atomic_io import atomic_write_text

__all__ = ["check_inputs", "hash_source", "iter_source_files", "load_manifest", "manifest_path", "write_manifest"]

MANIFEST_VERSION = 1
STATE_DIR_NAME = ".bash2yaml"

# Everything compile can inline. `.txt` is allowed for awk/sed/jq programs but is too
# common to track by suffix; one that is inlined gets recorded explicitly.
SOURCE_SUFFIXES = {".yml", ".yaml", ".sh", ".bash"} | {
    ext.lower() for exts in _INTERPRETER_EXTS.values() for ext in exts if ext != ".txt"
}


def hash_source(path: Path) -> str:
    """Hash a source file, ignoring only line-ending differences between checkouts."""
    data = path.read_bytes()
    if b"\0" not in data:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def iter_source_files(input_dir: Path) -> list[Path]:
    """Every file under *input_dir* whose type compile can read."""
    return sorted(
        path
        for path in input_dir.rglob("*")
        if path.suffix.lower() in SOURCE_SUFFIXES
        and not {STATE_DIR_NAME, ".git"}.intersection(path.relative_to(input_dir).parts)
        and path.is_file()
    )


def manifest_path(output_dir: Path) -> Path:
    """Location of the manifest for an output directory."""
    return output_dir / STATE_DIR_NAME / "manifest.json"


def _relative(path: Path, base: Path) -> str:
    try:
        return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()
    except ValueError:  # another Windows drive
        return path.resolve().as_posix()


def write_manifest(input_dir: Path, output_dir: Path, outputs: Iterable[Path], extra_inputs: Iterable[Path]) -> None:
    """Record the inputs and outputs of a finished compile.

    Args:
        input_dir: Compiled input directory.
        output_dir: Output directory.
        outputs: Files that the compile produced.
        extra_inputs: Files that were read but may sit outside *input_dir* or have an untracked suffix.
    """
    inputs = {*iter_source_files(input_dir), *(p for p in extra_inputs if p.is_file())}
    content = {
        "version": MANIFEST_VERSION,
        "inputs": {_relative(path, input_dir): hash_source(path) for path in inputs},
        "outputs": sorted({_relative(path, output_dir) for path in outputs}),
    }
    atomic_write_text(manifest_path(output_dir), json.dumps(content, indent=2, sort_keys=True) + "\n")


def load_manifest(output_dir: Path) -> dict[str, Any] | None:
    """Return the manifest, or None when it is missing, malformed or from another version."""
    try:
        content = json.loads(manifest_path(output_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (
        not isinstance(content, dict)
        or content.get("version") != MANIFEST_VERSION
        or not isinstance(content.get("inputs"), dict)
        or not isinstance(content.get("outputs"), list)
    ):
        return None
    return content


def check_inputs(input_dir: Path, manifest: dict[str, Any]) -> list[str]:
    """List inputs that were added, changed or deleted since the manifest was written."""
    recorded: dict[str, str] = manifest["inputs"]
    problems = []
    for name, expected in sorted(recorded.items()):
        path = input_dir / name
        if not path.is_file():
            problems.append(f"input deleted since last compile: {name}")
        elif hash_source(path) != expected:
            problems.append(f"input changed since last compile: {name}")
    current = {_relative(path, input_dir) for path in iter_source_files(input_dir)}
    problems.extend(f"input never compiled: {name}" for name in sorted(current - set(recorded)))
    return problems
