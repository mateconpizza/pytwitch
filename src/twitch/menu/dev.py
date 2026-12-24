# twitch/menu/dev.py
from __future__ import annotations

import secrets
from dataclasses import dataclass
from dataclasses import field
from datetime import UTC
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Any
from typing import Protocol

from pyselector.colors import ColorName

from twitch import constants
from twitch import models
from twitch.menu import opts

if TYPE_CHECKING:
    from collections.abc import Mapping

    from twitch.menu.opts import Render

LINE_SEP = constants.Icons.LIGHT_HORIZONTAL


class Menu(Protocol):
    def input(self, prompt: str = '> ', **kwargs: Any) -> str | None: ...


class Development(StrEnum):
    SEP = LINE_SEP
    SAVE_JSON = 'save-as-json'
    SAVE_JSON_DATE = 'save-as-json-with-date'
    PRINT_JSON = 'print-as-json'
    PRINT_TYPE = 'print-type'


OPTIONS = (
    opts.Option(
        action=Development.SEP,
        label=Development.SEP,
        label_color=ColorName.GREY,
        desc_color=ColorName.GREY,
    ),
    opts.Option(Development.PRINT_JSON, 'Print', 'Print as JSON', label_color=ColorName.DARK_YELLOW),
    opts.Option(Development.PRINT_TYPE, 'Type', 'Print object type', label_color=ColorName.DARK_YELLOW),
    opts.Option(Development.SAVE_JSON, 'Json', 'Save as JSON', label_color=ColorName.DARK_YELLOW),
    opts.Option(Development.SAVE_JSON_DATE, 'Json', 'Save as JSON with date', label_color=ColorName.DARK_YELLOW),
)

_BY_ACTION = {o.action: o for o in OPTIONS}
_DESC_WIDTH = max(len(o.description) for o in OPTIONS)

# action: (symbol, label, color). The one place that describes each entry.
_DISPLAY: dict[Development, tuple[str, str, ColorName]] = {
    Development.SEP: (LINE_SEP, LINE_SEP * 20, ColorName.GREY),
    Development.SAVE_JSON: ('↓', 'SAVE JSON', ColorName.DARK_CYAN),
    Development.SAVE_JSON_DATE: ('↓', 'SAVE JSON + DATE', ColorName.DARK_CYAN),
    Development.PRINT_JSON: ('≡', 'PRINT JSON', ColorName.GREEN),
    Development.PRINT_TYPE: ('≡', 'PRINT TYPE', ColorName.GREEN),
}


@dataclass(frozen=True, slots=True)
class DevOption(models.Renderable):
    action: Development
    render: Render = field(repr=False)

    @property
    def is_separator(self) -> bool:
        return self.action == LINE_SEP

    def __str__(self) -> str:
        return opts.format_option(
            _BY_ACTION[self.action],
            render=self.render,
            desc_width=_DESC_WIDTH,
        )


def options(render: Render) -> dict[str, DevOption]:
    """Dev entries to merge into any menu's items."""
    return {f'dev:{a}': DevOption(action=a, render=render) for a in Development}


def run(action: Development, menu: Menu, items: Mapping[str, Any]) -> None:
    match action:
        case Development.SAVE_JSON:
            _save(menu, items, dated=False)
        case Development.SAVE_JSON_DATE:
            _save(menu, items, dated=True)
        case Development.PRINT_JSON:
            print(models.to_json(items, exclude=Development))
        case Development.PRINT_TYPE:
            for key, value in items.items():
                kind = type(value)
                print(f'{key:<22}: {kind.__module__}.{kind.__qualname__}')
        case _:  # SEP
            pass


def _save(menu: Menu, items: Mapping[str, Any], *, dated: bool) -> None:
    name = ask_filename(menu)
    if name is None:
        return

    if dated:
        name = f'{datetime.now(UTC):%Y-%m-%d}_{name}_{secrets.token_hex(4)}'
    if not name.endswith('.json'):
        name += '.json'

    path = constants.FIXTURES / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(models.to_json(items, exclude=Development), encoding='utf-8')
    print('saved at:', path)


def ask_filename(menu: Menu) -> str | None:
    answer = menu.input('filename: ', mesg='> save as JSON file')
    if not answer:
        return None
    # keep the file inside FIXTURES: no directories, no "../"
    return Path(answer.replace(' ', '-')).name or None
