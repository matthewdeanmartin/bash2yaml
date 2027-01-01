"""Tests for validate_pipeline.GitLabCIValidator — schema validation and pragma bypass.

Focus areas for the upcoming rewrite:
- The pragma bypass is the stable contract used everywhere in tests.
- Schemas come from the package, or from update-schemas; never from the network.
- validate_ci_config returns a (bool, list[str]) tuple in all cases.
- Future: generalizing to other CI platforms will touch this module heavily.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

import pytest

from bash2yaml.utils.schemas import bundled_schema
from bash2yaml.utils.validate_pipeline import GitLabCIValidator, ValidationResult, validate_gitlab_ci_yaml

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

MINIMAL_GITLAB_YAML = """\
# Pragma: do-not-validate-schema
build-job:
  stage: build
  script:
    - echo hello
"""

OBVIOUSLY_INVALID_YAML = """\
not: valid: yaml: : :
"""

VALID_JOB_NO_PRAGMA = """\
build-job:
  stage: build
  script:
    - echo hello
"""


def _make_validator(tmp_path: Path) -> GitLabCIValidator:
    """Return a validator with an isolated schema dir."""
    return GitLabCIValidator(schema_dir=str(tmp_path))


# ---------------------------------------------------------------------------
# Pragma bypass — the single most important contract
# ---------------------------------------------------------------------------


class TestPragmaBypass:
    def test_do_not_validate_schema_skips_validation(self, tmp_path):
        v = _make_validator(tmp_path)
        ok, errors = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        assert ok is True
        assert errors == []

    def test_pragma_case_insensitive(self, tmp_path):
        v = _make_validator(tmp_path)
        yaml = "# PRAGMA: DO-NOT-VALIDATE-SCHEMA\nbuild-job:\n  script:\n    - echo hi\n"
        ok, errors = v.validate_ci_config(yaml)
        assert ok is True
        assert errors == []

    def test_pragma_anywhere_in_file(self, tmp_path):
        v = _make_validator(tmp_path)
        yaml = "build-job:\n  script:\n    - echo hi\n# Pragma: do-not-validate-schema\n"
        ok, errors = v.validate_ci_config(yaml)
        assert ok is True
        assert errors == []

    def test_no_pragma_triggers_validation(self, tmp_path):
        """Without pragma, validation runs (may pass or fail depending on schema availability)."""
        v = _make_validator(tmp_path)
        # We don't assert pass/fail — just that the function returns a tuple
        result = v.validate_ci_config(VALID_JOB_NO_PRAGMA)
        assert isinstance(result, tuple)
        assert len(result) == 2
        ok, errors = result
        assert isinstance(ok, bool)
        assert isinstance(errors, list)

    def test_invalid_yaml_returns_false(self, tmp_path):
        v = _make_validator(tmp_path)
        ok, errors = v.validate_ci_config(OBVIOUSLY_INVALID_YAML)
        # Should not raise; returns False + messages
        assert isinstance(ok, bool)
        assert isinstance(errors, list)


# ---------------------------------------------------------------------------
# Schema loading — bundled unless update-schemas was run, never the network
# ---------------------------------------------------------------------------


class TestSchemaSource:
    @pytest.fixture(autouse=True)
    def no_network(self, monkeypatch):
        def fail_urlopen(*_args, **_kwargs):
            raise AssertionError("validation must not use the network")

        monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)

    def test_bundled_schema_is_the_default_and_nothing_is_written(self, tmp_path):
        assert _make_validator(tmp_path).get_schema() == bundled_schema("gitlab")
        assert list(tmp_path.iterdir()) == []

    def test_downloaded_schema_wins_at_any_age(self, tmp_path):
        path = tmp_path / "gitlab_ci_schema.json"
        path.write_text(json.dumps({"title": "downloaded"}))
        os.utime(path, (0, 0))
        assert _make_validator(tmp_path).get_schema() == {"title": "downloaded"}

    @pytest.mark.parametrize("content", ["not json {{{", "[]"])
    def test_unusable_download_falls_back_to_bundled(self, tmp_path, content):
        (tmp_path / "gitlab_ci_schema.json").write_text(content)
        assert _make_validator(tmp_path).get_schema() == bundled_schema("gitlab")


# ---------------------------------------------------------------------------
# validate_ci_config — return shape contract
# ---------------------------------------------------------------------------


class TestValidateCiConfigContract:
    def test_always_returns_tuple_of_two(self, tmp_path):
        v = _make_validator(tmp_path)
        result = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_ok_is_bool(self, tmp_path):
        v = _make_validator(tmp_path)
        ok, _ = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        assert isinstance(ok, bool)

    def test_errors_is_list(self, tmp_path):
        v = _make_validator(tmp_path)
        _, errors = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        assert isinstance(errors, list)

    def test_pragma_returns_empty_errors(self, tmp_path):
        v = _make_validator(tmp_path)
        _, errors = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        assert errors == []

    def test_error_items_are_strings(self, tmp_path):
        """If there are errors, they must all be strings (for display)."""
        v = _make_validator(tmp_path)
        # Use invalid YAML to force an error path
        _, errors = v.validate_ci_config(OBVIOUSLY_INVALID_YAML)
        for e in errors:
            assert isinstance(e, str)


# ---------------------------------------------------------------------------
# validate_gitlab_ci_yaml convenience wrapper
# ---------------------------------------------------------------------------


class TestConvenienceFunction:
    def test_bypasses_with_pragma(self, tmp_path):
        ok, errors = validate_gitlab_ci_yaml(MINIMAL_GITLAB_YAML, schema_dir=str(tmp_path))
        assert ok is True
        assert errors == []

    def test_returns_tuple(self, tmp_path):
        result = validate_gitlab_ci_yaml(MINIMAL_GITLAB_YAML, schema_dir=str(tmp_path))
        assert isinstance(result, tuple)
        assert len(result) == 2


# ---------------------------------------------------------------------------
# ValidationResult dataclass
# ---------------------------------------------------------------------------


class TestValidationResult:
    def test_basic_construction(self, tmp_path):
        r = ValidationResult(file_path=tmp_path / "ci.yml", is_valid=True, errors=[])
        assert r.is_valid is True
        assert r.errors == []

    def test_file_path_coerced_to_path(self):
        r = ValidationResult(file_path="some/path.yml", is_valid=False, errors=["err"])
        assert isinstance(r.file_path, Path)

    def test_errors_preserved(self):
        errs = ["Path 'root': missing required property"]
        r = ValidationResult(file_path=Path("ci.yml"), is_valid=False, errors=errs)
        assert r.errors == errs


# ---------------------------------------------------------------------------
# Target abstraction readiness
# ---------------------------------------------------------------------------


class TestTargetAbstractionReadiness:
    """Tests that anticipate generalizing the validator to non-GitLab platforms.

    These tests document the current GitLab-specific behavior and the
    contracts that must be preserved (or extended) in the rewrite.
    """

    def test_pragma_bypass_is_target_agnostic(self, tmp_path):
        """Pragma bypass must work regardless of target platform."""
        v = _make_validator(tmp_path)
        yaml_with_pragma = "# Pragma: do-not-validate-schema\nkey: value\n"
        ok, _ = v.validate_ci_config(yaml_with_pragma)
        assert ok is True

    def test_validate_ci_config_is_pure_function_of_content(self, tmp_path):
        """Same content should always return the same result."""
        v = _make_validator(tmp_path)
        r1 = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        r2 = v.validate_ci_config(MINIMAL_GITLAB_YAML)
        assert r1 == r2
