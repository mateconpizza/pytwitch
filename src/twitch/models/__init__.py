# twitch/models

from __future__ import annotations

import json
from dataclasses import asdict
from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from collections.abc import Mapping

EXCLUDED_FIELDS = frozenset({'markup', 'ansi', 'local', 'live', 'playable'})


def to_json(items: Mapping[str, Any], *, exclude: type | tuple[type, ...] | None = None) -> str:
    records = [
        {k: v for k, v in asdict(item).items() if k not in EXCLUDED_FIELDS}
        for item in items.values()
        if exclude is None or not isinstance(item, exclude)
    ]
    return json.dumps(records, indent=2, default=str)
