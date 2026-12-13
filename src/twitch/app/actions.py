from __future__ import annotations

import json
import logging
import webbrowser
from dataclasses import asdict
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch._exceptions import ChannelOfflineError
from twitch.options import MenuNavigation
from twitch.player import Player
from twitch.player import play_stream

if TYPE_CHECKING:
    from twitch.app.content import Content

log = logging.getLogger(__name__)

T = TypeVar('T')


class Actions:
    """Things done with a selected item."""

    def __init__(self, content: Content, player_args: str) -> None:
        self.content = content
        self.player_args = player_args

    async def play(self, item):
        play_stream(item.url, Player.MPV, extra_args=self.player_args)
        return MenuNavigation.BACK

    async def open_chat(self, item):
        if not item.live:
            err = f'item {item.name!s} must be online'
            raise ChannelOfflineError(err)
        log.debug(f'opening chat for {item.name}')
        webbrowser.open_new_tab(item.chat)
        return MenuNavigation.BACK

    async def open_channel(self, item):
        webbrowser.open_new_tab(item.url)
        return MenuNavigation.BACK

    async def save(self, item):
        await self.content.save_local(item)
        return MenuNavigation.BACK

    async def remove(self, item):
        await self.content.remove_local(item)
        return MenuNavigation.BACK

    async def print_item(self, item):
        print(json.dumps(asdict(item), indent=2, sort_keys=True, ensure_ascii=False))  # noqa: T201
        return MenuNavigation.BACK
