from __future__ import annotations

import asyncio
import functools
import logging
from collections.abc import Callable
from collections.abc import Mapping
from typing import TYPE_CHECKING
from typing import Any
from typing import TypeVar

from twitch import clipboard
from twitch.constants import ActionAborted
from twitch.menu import action
from twitch.menu import dev
from twitch.menu import opts

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from collections.abc import Callable

    from pyselector.interfaces import MenuInterface

log = logging.getLogger(__name__)

T = TypeVar('T')
Options = Mapping[Any, Any]

logging.getLogger('pyselector').setLevel(logging.CRITICAL + 1)


def _formatter(prompt, options):
    format_opt = prompt.formatter({k: o for k, o in options.items() if isinstance(o, opts.Option)})
    return lambda item: format_opt(item) if isinstance(item, opts.Option) else str(item)


class Prompt:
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
            'prompt.select menu=%s count=%d color_mode=%s mesg=%r',
            getattr(self.menu, 'name', type(self.menu).__name__),
            len(items),
            self.render.mode,
            mesg,
        )
        result = self.menu.select(
            items=list(items.values()),
            mesg=mesg,
            markup=self.render.color,
            preprocessor=preprocessor,
            selected_index=selected_index,
        )
        selected, code = result
        log.debug('prompt.select returned code=%r selected=%r', code, selected)
        return result

    def input(self, mesg: str = '', prompt: str = 'Query>') -> str:
        return (self.menu.input(prompt=prompt, mesg=mesg) or '').strip()

    def formatter(self, options: Mapping[str, opts.Option] | None = None) -> Callable[[opts.Option], str]:
        kwargs: dict[str, Any] = {'render': self.render}
        real = [o for o in (options or {}).values() if not o.is_separator]
        if real:
            kwargs['padding'] = max(len(o.label) for o in real)
            kwargs['desc_width'] = max(len(o.description) for o in real)
        return functools.partial(opts.format_option, **kwargs)

    def confirm(self, question: str) -> bool:
        return self.menu.confirm(question=question)

    def with_dev(self, data: Mapping[str, T]) -> dict[str, Any]:
        if not data or not self.dev:
            return dict(data)
        return {**data, **dev.options()}

    def with_nav(self, items) -> dict:
        if not items:
            return {}
        return {**items, **{o.action.value: o for o in opts._NAVIGATION}}

    async def clipboard(self, rows, title: str):
        mesg = f'{title}\n> Hit enter to copy'

        async def copy(opt):
            nonlocal mesg
            clipboard.copy(opt.description)
            mesg = f"{title}\n> Copied '{opt.label}' to clipboard"
            return action.Signal.BACK

        return await self.loop(options=rows, on_pick=copy, mesg=lambda: mesg)

    async def loop(
        self,
        *,
        options: Options | Callable[[], Awaitable[Options]],
        on_pick: Callable[[Any], Awaitable[action.Result]],
        mesg: str | Callable[[], str] | None = None,
        on_cancel: Callable[[int], action.Result] | None = None,
        dev_items: Any = None,
    ):
        """
        options: a dict, or an async function returning one (rebuilt on each pass)
        mesg: a str, or a function returning one
        on_cancel: gets the keycode and returns the menu's result (default: BACK)
        """
        selected = 0

        while True:
            current = options if isinstance(options, Mapping) else await options()
            kwargs: dict[str, Any] = {'selected_index': selected, 'preprocessor': _formatter(self, current)}
            if mesg is not None:
                kwargs['mesg'] = mesg if isinstance(mesg, str) else mesg()

            opt, keycode = await asyncio.to_thread(
                self.select,
                current,
                **kwargs,
            )

            if opt is None:
                return on_cancel(keycode) if on_cancel else action.Signal.BACK

            selected = opts.index_of(
                current.values(),
                opt,
                default=selected,
            )

            if isinstance(opt, opts.Option):
                if opt.action == action.Navigation.BACK:
                    return action.Signal.BACK
                if opt.action == action.Navigation.QUIT:
                    return action.Signal.QUIT
                if opt.is_separator:
                    continue

            if dev_items is not None and isinstance(opt, dev.DevOption):
                dev.run(opt.action, self.menu, dev_items)
                continue

            result = await on_pick(opt)
            # BACK from a child menu means "return to this one"
            if result not in (action.Signal.STAY, action.Signal.BACK):
                return result

    async def choose(self, item, options, handlers, mesg: str) -> action.Result:
        async def pick(event):
            handler = handlers.get(event.action)
            return await handler(item=item) if handler else action.Signal.STAY

        return await self.loop(
            options=options,
            on_pick=pick,
            mesg=mesg,
            dev_items={item.id: item},
        )
