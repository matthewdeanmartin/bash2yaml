"""The small subset of JSON this project needs, with ``dumps`` returning UTF-8 bytes."""

from __future__ import annotations

import json as _json
from typing import Any


class _JsonCompat:
    """Expose bytes-oriented JSON helpers under the name ``json``."""

    JSONDecodeError = _json.JSONDecodeError

    @staticmethod
    def dumps(value: Any) -> bytes:
        return _json.dumps(value, ensure_ascii=False).encode("utf-8")

    @staticmethod
    def loads(value: str | bytes | bytearray) -> Any:
        return _json.loads(value)


json = _JsonCompat()
