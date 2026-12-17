from __future__ import annotations

import functools
import logging
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch.constants import ActionAborted
from twitch.options import Dev
from twitch.options import FollowAction
from twitch.options import FollowMenuOption
from twitch.options import format_option

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Mapping

    from pyselector.interfaces import MenuInterface

log = logging.getLogger(__name__)

T = TypeVar('T')


class Prompt:
    """Thin wrapper around the menu."""

    def __init__(self, menu: MenuInterface, markup: bool, ansi: bool, dev: bool) -> None:
        self.menu = menu
        self.markup = markup
        self.ansi = ansi
        self.dev = dev

    def select(
        self,
        items: Mapping[str, T],
        mesg: str = '',
        preprocessor: Callable[[T], str] = str,
    ) -> tuple[T | None, int]:
        if not items:
            self.menu.select(items=['err: no items'], mesg=mesg, markup=False)
            return None, ActionAborted(130)

        return self.menu.select(
            items=list(items.values()),
            mesg=mesg,
            markup=self.markup,
            ansi=self.ansi,
            preprocessor=preprocessor,
        )

    def take_input(self, mesg: str = '', prompt: str = 'Query>') -> str:
        return (self.menu.input(prompt=prompt, mesg=mesg) or '').strip()

    def formatter(self, options: Mapping | None = None) -> Callable:
        """Preprocessor for MenuOption lists. Pass options to align labels."""
        kwargs = {'markup': self.markup, 'ansi': self.ansi}
        if options:
            kwargs['padding'] = max(len(o.label) for o in options.values())
        return functools.partial(format_option, **kwargs)

    def with_dev_opts(self, data: Mapping[str, T]) -> dict:
        items = {}
        if len(data) == 0:
            return items

        items.update(data)
        if self.dev:
            items.update(Dev(self.markup, self.ansi))
        return items

    def with_follow_unfollow_opts(self, data: Mapping[str, T], b: bool) -> dict:
        items = {}
        if len(data) == 0:
            return items

        items.update(data)
        if b:
            items.update({FollowAction.UNFOLLOW: FollowMenuOption(FollowAction.UNFOLLOW, self.markup, self.ansi)})
        else:
            items.update({FollowAction.FOLLOW: FollowMenuOption(FollowAction.FOLLOW, self.markup, self.ansi)})
        return items
