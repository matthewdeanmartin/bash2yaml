"""Exceptions shared across entire library"""


class Bash2YamlError(Exception):
    """Base error for all errors defined in bash2yaml"""


class NotFound(Bash2YamlError):
    """Requested resource or file does not exist."""


class ConfigInvalid(Bash2YamlError):
    """Configuration file is malformed or invalid."""


class PermissionDenied(Bash2YamlError):
    """Insufficient permissions to access resource."""


class NetworkIssue(Bash2YamlError):
    """Network error occurred during remote operation."""


class ValidationFailed(Bash2YamlError):
    """YAML or schema validation failed."""


class CompileError(Bash2YamlError):
    """Error occurred during compilation process."""


class MissingExtra(Bash2YamlError):
    """A command needs an optional dependency that is not installed."""

    def __init__(self, extra: str, module: str):
        super().__init__(
            f"This command needs '{module}', which is not installed. Run: pip install \"bash2yaml[{extra}]\""
        )
        self.extra = extra
        self.module = module


class CompilationNeeded(Bash2YamlError):
    """Detected uncompiled changes requiring compilation."""
