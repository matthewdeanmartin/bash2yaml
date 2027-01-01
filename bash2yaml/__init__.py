"""
A tool for making development of centralized yaml gitlab templates more pleasant.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bash2yaml.__about__ import __version__

# Loaded on first use, so that `import bash2yaml` needs no optional dependency.
_EXPORTS = {
    "run_decompile_gitlab_file": "bash2yaml.commands.decompile_all",
    "run_decompile_gitlab_tree": "bash2yaml.commands.decompile_all",
    "clean_targets": "bash2yaml.commands.clean_all",
    "run_doctor": "bash2yaml.commands.doctor",
    "run_detect_drift": "bash2yaml.commands.detect_drift",
    "run_compile_all": "bash2yaml.commands.compile_all",
    "run_show_config": "bash2yaml.commands.show_config",
    "run_verify": "bash2yaml.commands.verify",
    "run_update_schemas": "bash2yaml.commands.update_schemas",
    "generate_config": "bash2yaml.utils.logging_config",
    "run_init": "bash2yaml.commands.init_project",
    "install": "bash2yaml.commands.precommit",
    "uninstall": "bash2yaml.commands.precommit",
    "PrecommitHookError": "bash2yaml.commands.precommit",
    "lint_output_folder": "bash2yaml.commands.lint_all",
    "summarize_results": "bash2yaml.commands.lint_all",
    "start_watch": "bash2yaml.watch_files",
}

__all__ = ["__version__", "__about__", "config", *_EXPORTS]  # pylint: disable=undefined-all-variable


def __getattr__(name: str) -> Any:
    """Import public names on demand."""
    if name in _EXPORTS:
        return getattr(import_module(_EXPORTS[name]), name)
    if name in ("config", "__about__"):
        return import_module(f"bash2yaml.{name}")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
