"""Opt-in download of the latest pipeline schemas."""

from __future__ import annotations

from bash2yaml.errors.exceptions import NetworkIssue
from bash2yaml.errors.exit_codes import ExitCode
from bash2yaml.utils.schemas import SCHEMAS, download_schema, schema_dir

__all__ = ["run_update_schemas"]


def run_update_schemas(target: str | None = None, *, reset: bool = False, dry_run: bool = False) -> int:
    """Download schemas for one target or all of them, or go back to the bundled ones.

    Args:
        target: Platform name, or None for every platform.
        reset: Delete downloaded schemas instead of fetching new ones.
        dry_run: Say what would happen without downloading or deleting.
    """
    failures = 0
    for name in [target] if target else sorted(SCHEMAS):
        path = schema_dir() / SCHEMAS[name].filename
        if reset:
            if not path.exists():
                print(f"{name}: already using the bundled schema")
            elif dry_run:
                print(f"{name}: would delete {path}")
            else:
                path.unlink()
                print(f"{name}: back to the bundled schema")
        elif dry_run:
            print(f"{name}: would download {SCHEMAS[name].url} to {path}")
        else:
            try:
                print(f"{name}: saved {download_schema(name)}")
            except NetworkIssue as e:
                print(f"{name}: FAILED. {e}")
                failures += 1
    return int(ExitCode.NETWORK_ERROR) if failures else 0
