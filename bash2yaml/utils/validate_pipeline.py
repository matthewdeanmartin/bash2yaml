"""Validate pipeline YAML against a platform's JSON schema."""

from __future__ import annotations

import importlib.util
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bash2yaml.errors.exceptions import MissingExtra
from bash2yaml.utils.gitlab_components import split_component_template, validate_spec_header
from bash2yaml.utils.schemas import load_schema

logger = logging.getLogger(__name__)

__all__ = [
    "GitLabCIValidator",
    "SchemaValidator",
    "ValidationResult",
    "schema_validation_available",
    "validate_gitlab_ci_yaml",
]


def schema_validation_available() -> bool:
    """True when the optional jsonschema package is installed."""
    return importlib.util.find_spec("jsonschema") is not None


class SchemaValidator:
    """Validates one platform's YAML."""

    def __init__(self, target: str, schema_dir: Path | str | None = None):
        """
        Args:
            target: Platform name, such as ``gitlab`` or ``github``.
            schema_dir: Where to look for schemas fetched by ``update-schemas``.
        """
        self.target = target
        self.schema_dir = Path(schema_dir) if schema_dir else None
        self._schema: dict[str, Any] | None = None

    def get_schema(self) -> dict[str, Any]:
        """Return the schema, without network access."""
        if self._schema is None:
            self._schema = load_schema(self.target, self.schema_dir)
        return self._schema

    def validate(self, yaml_content: str) -> tuple[bool, list[str]]:
        """Return ``(is_valid, error_messages)``.

        Raises:
            MissingExtra: jsonschema is not installed.
        """
        lowered = yaml_content.lower()
        if "pragma" in lowered and "do-not-validate-schema" in lowered:
            logger.debug("Skipping validation found do-not-validate-schema Pragma")
            return True, []

        try:
            import jsonschema
            import ruamel.yaml
        except ModuleNotFoundError as e:
            raise MissingExtra("validate", e.name or "jsonschema") from e

        errors: list[str] = []
        if self.target == "gitlab":
            # The `spec:` header is not part of the pipeline schema and would fail it.
            component = split_component_template(yaml_content)
            if component is not None:
                _, errors = validate_spec_header(component.header)
                errors = list(errors)
                yaml_content = component.body

        try:
            document = ruamel.yaml.YAML(typ="rt").load(yaml_content)
            for error in jsonschema.Draft7Validator(self.get_schema()).iter_errors(document):
                location = " -> ".join(str(p) for p in error.absolute_path) if error.absolute_path else "root"
                errors.append(f"Path '{location}': {error.message}")
            return not errors, errors
        except ruamel.yaml.YAMLError as e:
            return False, [f"YAML parsing error: {e}"]
        except Exception as e:
            return False, [f"Validation error: {e}"]


class GitLabCIValidator(SchemaValidator):
    """Validates GitLab CI YAML, including component templates."""

    def __init__(self, schema_dir: Path | str | None = None):
        super().__init__("gitlab", schema_dir)

    def validate_ci_config(self, yaml_content: str) -> tuple[bool, list[str]]:
        """Return ``(is_valid, error_messages)``."""
        return self.validate(yaml_content)


@dataclass
class ValidationResult:
    """Result of validating a single YAML file."""

    file_path: Path
    is_valid: bool
    errors: list[str]

    def __post_init__(self) -> None:
        """Ensure file_path is a Path object."""
        if not isinstance(self.file_path, Path):
            self.file_path = Path(self.file_path)


def validate_gitlab_ci_yaml(yaml_content: str, schema_dir: str | None = None) -> tuple[bool, list[str]]:
    """Validate GitLab CI YAML, returning ``(is_valid, error_messages)``."""
    return GitLabCIValidator(schema_dir).validate_ci_config(yaml_content)
