"""Check committed output without compiling. Standard library only.

This is the command for build servers: it needs no YAML parser, so a plain
``pip install bash2yaml`` with no extras can run it.

It catches forgetting to compile and editing generated files by hand. It does not
recompile, so it cannot notice that a newer bash2yaml would generate something else,
and anyone who can rewrite the output can rewrite the records next to it.
"""

from __future__ import annotations

import json
from pathlib import Path

from bash2yaml.commands.detect_drift import decode_hash_content
from bash2yaml.commands.hash_path_helpers import find_hash_file
from bash2yaml.utils.manifest import check_inputs, load_manifest, manifest_path
from bash2yaml.utils.utils import short_path

__all__ = ["find_problems", "run_verify"]


def find_problems(input_dir: Path, output_dir: Path) -> list[str]:
    """Return every reason the output may not match the input; empty means verified."""
    if not input_dir.is_dir():
        return [f"input directory does not exist: {short_path(input_dir)}"]
    if not output_dir.is_dir():
        return [f"output directory does not exist: {short_path(output_dir)}"]

    manifest = load_manifest(output_dir)
    if manifest is None:
        return [
            f"no usable manifest at {short_path(manifest_path(output_dir))}; "
            "run `bash2yaml compile` and commit the output directory's .bash2yaml folder"
        ]

    problems = check_inputs(input_dir, manifest)
    if (input_dir / ".bash2yaml" / "compilation.pending").exists():
        problems.append("the last compile did not finish")
    for name in manifest["outputs"]:
        output_file = output_dir / name
        hash_file = find_hash_file(output_file, output_dir)
        if not output_file.is_file():
            problems.append(f"output missing: {name}")
        elif hash_file is None:
            problems.append(f"output has no integrity record: {name}")
        elif decode_hash_content(hash_file) != output_file.read_text(encoding="utf-8"):
            problems.append(f"output edited by hand: {name}")
    return problems


def run_verify(input_dir: Path, output_dir: Path, as_json: bool = False) -> int:
    """Report whether the output is current and unedited. Returns 0 if so, else 1."""
    problems = find_problems(input_dir, output_dir)
    if as_json:
        print(json.dumps({"command": "verify", "ok": not problems, "problems": problems}))
    elif problems:
        print(f"FAILED: {short_path(output_dir)} does not match {short_path(input_dir)}")
        for problem in problems:
            print(f"  - {problem}")
        print("Run `bash2yaml compile` and commit the result.")
    else:
        print(f"OK: {short_path(output_dir)} is up to date with {short_path(input_dir)}")
    return 1 if problems else 0
