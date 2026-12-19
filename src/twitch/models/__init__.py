# twitch/models

from __future__ import annotations

import json
from dataclasses import asdict
from dataclasses import is_dataclass
from typing import TYPE_CHECKING
from typing import Any
from typing import Protocol
from typing import cast

from pydantic import BaseModel
from pyselector.markup import PangoSpan

if TYPE_CHECKING:
    from collections.abc import Mapping

    from twitch.options import RenderOpts

EXCLUDED_FIELDS = frozenset({'markup', 'ansi', 'local', 'live', 'playable'})


def to_json(items: Mapping[str, Any], *, exclude: type | tuple[type, ...] | None = None) -> str:
    records = []

    for item in items.values():
        if exclude is not None and isinstance(item, exclude):
            continue

        if isinstance(item, BaseModel):
            record = item.model_dump(exclude=set(EXCLUDED_FIELDS))
        elif is_dataclass(item) and not isinstance(item, type):
            record = {key: value for key, value in asdict(item).items() if key not in EXCLUDED_FIELDS}
        else:
            err = 'expected a dataclass or pydantic model instance'
            raise TypeError(err)

        records.append(record)

    return json.dumps(records, indent=2, default=str)


class _HasRender(Protocol):
    @property
    def render(self) -> RenderOpts: ...


class Renderable:
    def _span(self, text: str, **attrs: Any) -> str:
        render = cast('_HasRender', self).render

        return str(
            PangoSpan(
                text,
                markup=render.markup,
                ansi=render.ansi,
                **attrs,
            )
        )
