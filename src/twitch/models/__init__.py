# twitch/models

from __future__ import annotations

import json
from dataclasses import asdict
from typing import TYPE_CHECKING
from typing import Any
from typing import Protocol
from typing import cast

from pyselector.markup import PangoSpan

if TYPE_CHECKING:
    from collections.abc import Mapping

    from twitch.options import RenderOpts

EXCLUDED_FIELDS = frozenset({'markup', 'ansi', 'local', 'live', 'playable'})


def to_json(items: Mapping[str, Any], *, exclude: type | tuple[type, ...] | None = None) -> str:
    records = [
        {k: v for k, v in asdict(item).items() if k not in EXCLUDED_FIELDS}
        for item in items.values()
        if exclude is None or not isinstance(item, exclude)
    ]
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
