"""Behavior introduced or corrected in 2.0."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from bash2yaml.commands.compile_all import CompileOptions, inline_gitlab_scripts, run_compile_all
from bash2yaml.commands.decompile_all import run_decompile_gitlab_file, run_decompile_gitlab_tree
from bash2yaml.commands.update_schemas import run_update_schemas
from bash2yaml.commands.validate_all import run_validate_all
from bash2yaml.commands.verify import find_problems, run_verify
from bash2yaml.errors.exceptions import Bash2YamlError, CompileError
from bash2yaml.targets import get_target, list_targets
from bash2yaml.utils.gitlab_components import validate_spec_header

BASH = "C:/Program Files/Git/bin/bash.exe" if sys.platform == "win32" else shutil.which("bash")


def compile_text(root: Path, text: str, **kwargs) -> str:
    return inline_gitlab_scripts(text, root, {}, root, allowed_root=root, **kwargs)[1]


def load(text: str):
    return YAML(typ="rt").load(text)


@pytest.fixture
def project(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "a.sh").write_text("#!/bin/bash\necho from-a\nexit 0\n")
    (source / ".gitlab-ci.yml").write_text("job:\n  script:\n    - ./a.sh\n    - echo AFTER\n")
    return source, tmp_path / "out"


# --- isolation ---------------------------------------------------------------


@pytest.mark.skipif(not BASH or not Path(BASH).exists(), reason="needs bash")
@pytest.mark.parametrize(("isolate", "expected"), [(True, ["from-a", "AFTER"]), (False, ["from-a"])])
def test_exit_in_an_executed_script_does_not_end_the_job(project, isolate, expected):
    source, _ = project
    compiled = compile_text(source, (source / ".gitlab-ci.yml").read_text(), isolate=isolate)
    block = "\n".join(load(compiled)["job"]["script"])
    result = subprocess.run([BASH, "-c", block], capture_output=True, text=True, check=True)
    assert result.stdout.split() == expected


@pytest.mark.skipif(not BASH or not Path(BASH).exists(), reason="needs bash")
def test_failure_in_an_executed_script_still_fails_the_job(project):
    source, _ = project
    (source / "a.sh").write_text("exit 3\n")
    block = "\n".join(load(compile_text(source, (source / ".gitlab-ci.yml").read_text()))["job"]["script"])
    result = subprocess.run([BASH, "-c", f"set -eo pipefail\n{block}"], capture_output=True, text=True, check=False)
    assert result.returncode == 3
    assert "AFTER" not in result.stdout


@pytest.mark.parametrize("line", [". ./a.sh", "source a.sh"])
def test_sourced_scripts_share_the_job_shell(project, line):
    source, _ = project
    (source / "a.sh").write_text("export X=1\n")
    script = load(compile_text(source, f"job:\n  script:\n    - {line}\n"))["job"]["script"][0]
    assert "export X=1" in script
    assert "(" not in script.splitlines()


def test_powershell_is_not_wrapped(project):
    source, _ = project
    (source / "a.ps1").write_text("Write-Host hi\n")
    assert "(" not in compile_text(source, "job:\n  script:\n    - ./a.ps1\n").splitlines()


@pytest.mark.parametrize(
    ("text", "warns"),
    [
        ("job:\n  before_script:\n    - ./a.sh\n", True),
        ("job:\n  script:\n    - ./a.sh\n    - env\n", True),
        ("job:\n  script:\n    - ./a.sh\n", False),
        ("job:\n  before_script:\n    - . ./a.sh\n", False),
    ],
)
def test_lost_exports_are_reported(project, caplog, text, warns):
    source, _ = project
    (source / "a.sh").write_text("export X=1\n")
    with caplog.at_level(logging.WARNING):
        compile_text(source, text)
    assert ("exports variables" in caplog.text) is warns


# --- pragma and --strict -----------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "job:\n  script:\n    - ./a.sh # Pragma: do-not-inline\n    - echo hi\n",
        "job:\n  script:\n    - './a.sh # Pragma: do-not-inline'\n",
        "job:\n  script: ./a.sh # Pragma: do-not-inline\n",
        "job:\n  script:\n    - ./a.sh --flag # Pragma: do-not-inline\n",
        "job:\n  script:\n    - ./missing.sh # Pragma: do-not-inline\n",
    ],
)
def test_do_not_inline_works_in_yaml(project, text):
    source, _ = project
    compiled = compile_text(source, text, strict=True)
    assert "from-a" not in compiled
    assert ".sh" in compiled


def test_do_not_inline_works_in_a_github_run_step(project):
    source, _ = project
    text = "on: push\njobs:\n  j:\n    runs-on: x\n    steps:\n      - run: ./a.sh # Pragma: do-not-inline\n"
    assert "from-a" not in compile_text(source, text, target=get_target("github"), strict=True)


@pytest.mark.parametrize("line", ["./a.sh --flag", "./a.sh && echo hi", "FOO=1 ./a.sh", "chmod +x a.sh"])
def test_scripts_left_alone_warn_or_fail(project, caplog, line):
    source, _ = project
    text = f"job:\n  script:\n    - {line}\n"
    with caplog.at_level(logging.WARNING):
        compile_text(source, text)
    assert "was not inlined" in caplog.text
    with pytest.raises(CompileError, match="was not inlined"):
        compile_text(source, text, strict=True)


def test_scripts_that_live_elsewhere_are_not_reported(project):
    source, _ = project
    compile_text(source, "job:\n  script:\n    - ./in-the-consumer-repo.sh --flag\n", strict=True)


# --- GitLab structures that 1.x skipped or damaged ---------------------------


@pytest.mark.parametrize(
    "text",
    [
        ".t: &t\n  script:\n    - ./a.sh\njob:\n  <<: *t\n",
        ".l: &l\n  - ./a.sh\njob:\n  script:\n    - *l\n",
        ".t:\n  script: &s\n    - ./a.sh\njob:\n  script: *s\n",
        "default:\n  before_script:\n    - ./a.sh\njob:\n  script: [echo hi]\n",
        "pages:\n  script:\n    - ./a.sh\n",
    ],
)
def test_common_structures_are_inlined(project, text):
    source, _ = project
    compiled = compile_text(source, text, strict=True)
    assert "./a.sh" not in compiled
    assert "from-a" in compiled
    load(compiled)


def test_aliases_still_point_at_their_anchor(project):
    source, _ = project
    compiled = compile_text(source, ".t: &t\n  script:\n    - ./a.sh\none:\n  <<: *t\ntwo:\n  <<: *t\n")
    assert compiled.count("from-a") == 1
    assert compiled.count("*t") == 2


def test_reference_as_a_whole_script_is_preserved(project):
    source, _ = project
    text = ".t:\n  script:\n    - ./a.sh\njob:\n  script: !reference [.t, script]\n"
    assert "script: !reference [.t, script]" in compile_text(source, text)


@pytest.mark.parametrize(
    ("header", "ok"),
    [
        ("spec:\n  component: [name, sha, version, reference]\n", True),
        ("spec:\n  component: [sah]\n", False),
        ("spec:\n  component: sha\n", False),
    ],
)
def test_component_context_header(header, ok):
    assert validate_spec_header(header)[0] is ok


# --- skip-if-unchanged -------------------------------------------------------


def test_missing_output_is_rebuilt(project):
    source, out = project
    run_compile_all(source, out)
    (out / ".gitlab-ci.yml").unlink()
    shutil.rmtree(out / ".bash2yaml")
    run_compile_all(source, out)
    assert (out / ".gitlab-ci.yml").is_file()


def test_each_output_directory_is_tracked_separately(project, tmp_path):
    """Compiling to `out` must not make a second, older output look current."""
    source, out = project
    other = tmp_path / "other-repo"
    run_compile_all(source, out)
    run_compile_all(source, other)
    (source / "a.sh").write_text("echo changed\n")
    run_compile_all(source, out)
    run_compile_all(source, other)
    assert "echo changed" in (other / ".gitlab-ci.yml").read_text()


def test_unchanged_input_is_skipped(project):
    source, out = project
    run_compile_all(source, out)
    stats: dict = {}
    run_compile_all(source, out, stats=stats)
    assert stats["skipped"] is True


# --- verify ------------------------------------------------------------------


def _edit_source(source, out):
    (source / "a.sh").write_text("echo 'new  spacing'\n")


def _delete_source(source, out):
    (source / "a.sh").unlink()


def _add_source(source, out):
    (source / "new.sh").write_text("echo new\n")


def _edit_output(source, out):
    (out / ".gitlab-ci.yml").write_text("hand: edited\n")


def _delete_output(source, out):
    (out / ".gitlab-ci.yml").unlink()


def _delete_output_and_record(source, out):
    (out / ".gitlab-ci.yml").unlink()
    shutil.rmtree(out / ".bash2yaml" / "output_hashes")


def _delete_manifest(source, out):
    (out / ".bash2yaml" / "manifest.json").unlink()


def _corrupt_manifest(source, out):
    (out / ".bash2yaml" / "manifest.json").write_text("[]")


def test_verify_passes_after_compile_and_in_another_checkout(project, tmp_path):
    source, out = project
    run_compile_all(source, out)
    assert find_problems(source, out) == []
    # A checkout elsewhere, with Windows line endings and without the input-side state.
    clone = tmp_path / "clone"
    shutil.copytree(source, clone / "src", ignore=shutil.ignore_patterns(".bash2yaml"))
    shutil.copytree(out, clone / "out")
    for path in clone.rglob("*"):
        if path.is_file():
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert find_problems(clone / "src", clone / "out") == []


@pytest.mark.parametrize(
    "damage",
    [
        _edit_source,
        _delete_source,
        _add_source,
        _edit_output,
        _delete_output,
        _delete_output_and_record,
        _delete_manifest,
        _corrupt_manifest,
    ],
)
def test_verify_fails(project, damage, capsys):
    source, out = project
    run_compile_all(source, out)
    damage(source, out)
    assert run_verify(source, out, as_json=True) == 1
    assert json.loads(capsys.readouterr().out)["problems"]


def test_verify_tracks_sources_outside_the_input_directory(tmp_path):
    (tmp_path / ".git").mkdir()
    source, out, lib = tmp_path / "src", tmp_path / "out", tmp_path / "lib.sh"
    source.mkdir()
    lib.write_text("echo lib\n")
    (source / "a.sh").write_text("source ../lib.sh\n")
    (source / ".gitlab-ci.yml").write_text("job:\n  script:\n    - ./a.sh\n")
    run_compile_all(source, out)
    assert find_problems(source, out) == []
    lib.write_text("echo changed\n")
    assert find_problems(source, out) == ["input changed since last compile: ../lib.sh"]
    run_compile_all(source, out)
    assert "echo changed" in (out / ".gitlab-ci.yml").read_text()


def test_verify_tracks_outside_sources_from_parallel_workers(tmp_path):
    (tmp_path / ".git").mkdir()
    source, out = tmp_path / "src", tmp_path / "out"
    source.mkdir()
    (tmp_path / "lib.sh").write_text("echo lib\n")
    for n in range(6):
        (source / f"s{n}.sh").write_text("source ../lib.sh\n")
        (source / f"ci{n}.yml").write_text(f"job:\n  script:\n    - ./s{n}.sh\n")
    run_compile_all(source, out, parallelism=2)
    (tmp_path / "lib.sh").write_text("echo changed\n")
    assert find_problems(source, out) == ["input changed since last compile: ../lib.sh"]


# --- bare install ------------------------------------------------------------

BLOCK_THIRD_PARTY = """
import sys
class Block:
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in {'ruamel', 'jsonschema', 'rich', 'tomlkit', 'watchdog', 'rtoml', 'argcomplete',
                                  'rich_argparse', 'totalhelp', 'colorlog', 'urllib3', 'certifi', 'requests'}:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
sys.meta_path.insert(0, Block())
from bash2yaml.__main__ import main
sys.exit(main())
"""


def run_bare(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", BLOCK_THIRD_PARTY, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_verify_runs_without_any_dependency(project):
    source, out = project
    run_compile_all(source, out)
    good = run_bare("verify", "--in", str(source), "--out", str(out), cwd=source.parent)
    assert good.returncode == 0, good.stderr
    _edit_source(source, out)
    assert run_bare("verify", "--in", str(source), "--out", str(out), cwd=source.parent).returncode == 1


@pytest.mark.parametrize(
    ("args", "extra"),
    [
        (("compile", "--in", "src", "--out", "out"), "core"),
        (("decompile", "--in-file", "src/.gitlab-ci.yml", "--out", "x"), "core"),
        (("init",), "all"),
    ],
)
def test_missing_extras_are_named_even_when_not_interactive(project, args, extra):
    result = run_bare(*args, cwd=project[0].parent)
    assert result.returncode == 8
    assert f"bash2yaml[{extra}]" in result.stderr


# --- schemas -----------------------------------------------------------------


def test_update_schemas_reports_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("bash2yaml.utils.schemas.schema_dir", lambda: tmp_path)

    def offline(*_args, **_kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", offline)
    assert run_update_schemas("gitlab") == 5
    assert "FAILED" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("count", [1, 7])
def test_validate_uses_the_requested_target(tmp_path, count):
    """1.x checked everything as GitLab CI once there were more than five files."""
    for n in range(count):
        (tmp_path / f"w{n}.yml").write_text(
            "on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"
        )
    assert run_validate_all(tmp_path, tmp_path, parallelism=2, target=get_target("github")) == 0


# --- decompile ---------------------------------------------------------------


def _scripts_by_job(text: str) -> dict[str, str]:
    return {name: str(job["script"]).strip().removeprefix(". ./") for name, job in load(text).items()}


def test_decompile_keeps_colliding_jobs_apart(tmp_path):
    source = tmp_path / "ci.yml"
    source.write_text(
        "Build:\n  script: [echo one]\nbuild:\n  script: [echo two]\na:b:\n  script: [echo three]\na-b:\n  script: [echo four]\n"
    )
    for _ in range(2):  # names are stable across runs
        _, _, out_yaml = run_decompile_gitlab_file(input_yaml_path=source, output_dir=tmp_path / "out")
        scripts = _scripts_by_job(out_yaml.read_text())
        assert scripts == {"Build": "build.sh", "build": "build-2.sh", "a:b": "a-b.sh", "a-b": "a-b-2.sh"}
    for name, word in [("Build", "one"), ("build", "two"), ("a:b", "three"), ("a-b", "four")]:
        assert f"echo {word}" in (tmp_path / "out" / scripts[name]).read_text()


def test_decompile_keeps_colliding_files_apart(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    for name in ("one", "two"):
        (source / f"{name}.yml").write_text(f"variables:\n  WHO: {name}\nbuild:\n  script: [echo {name}]\n")
    run_decompile_gitlab_tree(input_root=source, output_dir=tmp_path / "out")
    for name in ("one", "two"):
        data = load((tmp_path / "out" / f"{name}.yml").read_text())
        script = (tmp_path / "out" / str(data["build"]["script"]).strip().removeprefix(". ")).read_text()
        assert f"echo {name}" in script
    makefile = (tmp_path / "out" / "Makefile").read_text()
    assert "./build.sh" in makefile
    assert "./build-2.sh" in makefile


def test_decompile_keeps_same_named_github_steps_apart(tmp_path):
    source = tmp_path / "w.yml"
    source.write_text(
        "on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - name: Run\n        run: echo one\n      - name: Run\n        run: echo two\n"
    )
    run_decompile_gitlab_file(input_yaml_path=source, output_dir=tmp_path / "out", target=get_target("github"))
    text = "".join(p.read_text() for p in (tmp_path / "out").glob("j-run*.sh"))
    assert "echo one" in text
    assert "echo two" in text


def test_exports_survive_decompile_then_compile(tmp_path):
    """Extracted lines ran in the job's own shell, so they must not come back isolated."""
    source = tmp_path / "ci.yml"
    source.write_text("job:\n  before_script: [export X=1]\n  script: [echo $X]\n")
    run_decompile_gitlab_file(input_yaml_path=source, output_dir=tmp_path / "src")
    run_compile_all(tmp_path / "src", tmp_path / "out")
    assert "(" not in (tmp_path / "out" / "ci.yml").read_text().splitlines()


def test_strict_reaches_parallel_workers(project):
    source, out = project
    for n in range(6):
        (source / f"ci{n}.yml").write_text("job:\n  script:\n    - ./a.sh --flag\n")
    with pytest.raises(Bash2YamlError):
        run_compile_all(source, out, parallelism=2, options=CompileOptions(strict=True))


def test_removed_commands_are_gone():
    from bash2yaml.__main__ import main

    assert len(list_targets()) == 6
    for command in ("map-deploy", "commit-map", "copy2local", "trigger-pipelines", "upgrade", "check-updates"):
        with pytest.MonkeyPatch.context() as patch, pytest.raises(SystemExit) as error:
            patch.setattr(sys, "argv", ["bash2yaml", command])
            main()
        assert error.value.code == 2
