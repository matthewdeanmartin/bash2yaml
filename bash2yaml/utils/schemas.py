"""Where pipeline JSON schemas come from.

Schemas ship inside the package, so validation is offline and repeatable. A newer
schema is used only after someone runs ``bash2yaml update-schemas`` on this machine.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from bash2yaml.errors.exceptions import NetworkIssue
from bash2yaml.utils.atomic_io import atomic_write_text
from bash2yaml.utils.state_store import default_state_root

logger = logging.getLogger(__name__)

__all__ = [
    "SCHEMAS",
    "SchemaSource",
    "bundled_schema",
    "download_schema",
    "downloaded_schema",
    "load_schema",
    "schema_dir",
]


@dataclass(frozen=True)
class SchemaSource:
    """A target's bundled file name and its upstream location."""

    filename: str
    url: str


SCHEMAS: dict[str, SchemaSource] = {
    "gitlab": SchemaSource(
        "gitlab_ci_schema.json",
        "https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/assets/javascripts/editor/schema/ci.json",
    ),
    "github": SchemaSource("github_workflow_schema.json", "https://json.schemastore.org/github-workflow.json"),
    "circleci": SchemaSource("circleci_schema.json", "https://json.schemastore.org/circleciconfig.json"),
    "buildspec": SchemaSource("buildspec_schema.json", "https://json.schemastore.org/aws-codebuild-buildspec.json"),
    "bitbucket": SchemaSource(
        "bitbucket_pipelines_schema.json", "https://json.schemastore.org/bitbucket-pipelines.json"
    ),
    "semaphore": SchemaSource(
        "semaphore_schema.json",
        "https://raw.githubusercontent.com/semaphoreci/spec/main/schemas/pipeline.json",
    ),
}


def schema_dir() -> Path:
    """Per-user directory for schemas fetched by ``update-schemas``."""
    return default_state_root() / "schemas"


def bundled_schema(target: str) -> dict[str, Any]:
    """Return the schema shipped with this version of bash2yaml."""
    resource = files("bash2yaml") / "schemas" / SCHEMAS[target].filename
    return json.loads(resource.read_text(encoding="utf-8"))


def downloaded_schema(target: str, directory: Path | None = None) -> dict[str, Any] | None:
    """Return the schema fetched by ``update-schemas``, or None if absent or unreadable."""
    path = (directory or schema_dir()) / SCHEMAS[target].filename
    if not path.is_file():
        return None
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        logger.warning("Ignoring unreadable schema %s: %s", path, e)
        return None
    if not isinstance(schema, dict):
        logger.warning("Ignoring schema %s: not a JSON object", path)
        return None
    return schema


def load_schema(target: str, directory: Path | None = None) -> dict[str, Any]:
    """Return the downloaded schema if there is one, else the bundled schema. Never uses the network."""
    schema = downloaded_schema(target, directory)
    if schema is not None:
        logger.debug("Using the %s schema fetched by update-schemas", target)
        return schema
    return bundled_schema(target)


def download_schema(target: str, directory: Path | None = None, timeout: float = 30.0) -> Path:
    """Fetch the latest upstream schema for *target* and store it for this user."""
    source = SCHEMAS[target]
    try:
        with urllib.request.urlopen(source.url, timeout=timeout) as response:  # nosec - fixed https URLs
            text = response.read().decode("utf-8")
        schema = json.loads(text)
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
        raise NetworkIssue(f"Could not download the {target} schema from {source.url}: {e}") from e
    if not isinstance(schema, dict):
        raise NetworkIssue(f"{source.url} did not return a JSON schema.")
    path = (directory or schema_dir()) / source.filename
    atomic_write_text(path, text)
    return path
