from __future__ import annotations

import functools
import logging
from typing import TYPE_CHECKING
from typing import Any
from typing import TypeVar

from twitch.constants import ActionAborted
from twitch.menu import dev
from twitch.menu import opts

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Mapping

    from pyselector.interfaces import MenuInterface

log = logging.getLogger(__name__)

T = TypeVar('T')

logging.getLogger('pyselector').setLevel(logging.CRITICAL + 1)


class Prompt:
    """Thin wrapper around the menu."""

    def __init__(self, menu: MenuInterface, render: opts.Render, dev: bool) -> None:
        self.menu = menu
        self.render = render
        self.dev = dev

    def select(
        self,
        items: Mapping[str, T],
        mesg: str = '',
        preprocessor: Callable[[T], str] = str,
        selected_index: int = 0,
    ) -> tuple[T | None, int]:
        if not items:
            log.warning('prompt.select called with empty items; mesg=%r', mesg)
            self.menu.select(items=['err: no items'], mesg=mesg, markup=False)
            return None, ActionAborted(130)

        log.debug(
            'prompt.select menu=%s count=%d markup=%s ansi=%s mesg=%r',
            getattr(self.menu, 'name', type(self.menu).__name__),
            len(items),
            self.render.markup,
            self.render.ansi,
            mesg,
        )
        result = self.menu.select(
            items=list(items.values()),
            mesg=mesg,
            markup=self.render.markup,
            ansi=self.render.ansi,
            preprocessor=preprocessor,
            selected_index=selected_index,
        )
        selected, code = result
        log.debug('prompt.select returned code=%r selected=%r', code, selected)
        return result

    def take_input(self, mesg: str = '', prompt: str = 'Query>') -> str:
        return (self.menu.input(prompt=prompt, mesg=mesg) or '').strip()

    def formatter(self, options: Mapping[str, opts.Option] | None = None) -> Callable[[opts.Option], str]:
        kwargs: dict[str, Any] = {'render': self.render}
        real = [o for o in (options or {}).values() if not o.is_separator]
        if real:
            kwargs['padding'] = max(len(o.label) for o in real)
            kwargs['desc_width'] = max(len(o.description) for o in real)
        return functools.partial(opts.format_option, **kwargs)

    def with_dev_opts(self, data: Mapping[str, T]) -> dict[str, Any]:
        if not data or not self.dev:
            return dict(data)

        return {**data, **dev.options(self.render)}
