from __future__ import annotations

import logging
import webbrowser
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch._exceptions import ChannelOfflineError
from twitch.opts import Dev
from twitch.opts import DevAction
from twitch.opts import MenuNavigation
from twitch.opts import MenuResult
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

    async def play(self, item) -> MenuResult:
        log.debug(
            'Playing stream item=%r url=%r player=%s extra_args=%r',
            getattr(item, 'name', item),
            item.url,
            Player.MPV,
            self.player_args,
        )
        play_stream(item.url, Player.MPV, extra_args=self.player_args)
        return MenuNavigation.BACK

    async def open_chat(self, item) -> MenuResult:
        if not item.live:
            err = f'item {item.name!s} must be online'
            raise ChannelOfflineError(err)
        log.debug(f'opening chat for {item.name}')
        webbrowser.open_new_tab(item.chat)
        return MenuNavigation.BACK

    async def open_channel(self, item) -> MenuResult:
        webbrowser.open_new_tab(item.url)
        return MenuNavigation.BACK

    async def follow_channel(self, item) -> MenuResult:
        await self.content.local.channels.follow(item)
        return MenuNavigation.BACK

    async def unfollow_channel(self, item) -> MenuResult:
        self.content.local.channels.unfollow(item.user_id)
        return MenuNavigation.BACK

    async def follow_game(self, item) -> MenuResult:
        self.content.local.games.follow(item)
        return MenuNavigation.BACK

    async def unfollow_game(self, game_id: str) -> MenuResult:
        self.content.local.games.unfollow(game_id)
        return MenuNavigation.BACK

    async def print_item(self, item) -> MenuResult:
        Dev.run(DevAction.PRINT_JSON, {item.name: item})
        return MenuNavigation.BACK

    async def print_type(self, item) -> MenuResult:
        Dev.run(DevAction.PRINT_TYPE, {item.name: item})
        return MenuNavigation.BACK

    async def save_as_json(self, item) -> MenuResult:
        Dev.run(DevAction.SAVE_JSON, {item.name: item})
        return MenuNavigation.BACK

    async def save_as_json_with_date(self, item) -> MenuResult:
        Dev.run(DevAction.SAVE_JSON_DATE, {item.name: item})
        return MenuNavigation.BACK

    async def set_reminder(self, item) -> MenuResult:
        raise NotImplementedError

    async def remove_reminder(self, item) -> MenuResult:
        raise NotImplementedError
