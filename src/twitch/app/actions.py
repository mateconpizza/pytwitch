from __future__ import annotations

import logging
import webbrowser
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch._exceptions import ChannelOfflineError
from twitch.menu import action
from twitch.menu import dev
from twitch.player import Player
from twitch.player import play_stream

if TYPE_CHECKING:
    from twitch.app.content import Content

log = logging.getLogger(__name__)

T = TypeVar('T')


class Actions:
    """Things done with a selected item."""

    def __init__(self, content: Content, menu: dev.Menu, player_args: str) -> None:
        self.content = content
        self.menu = menu
        self.player_args = player_args

    async def play(self, item) -> action.Result:
        log.debug(
            'Playing stream item=%r url=%r player=%s extra_args=%r',
            getattr(item, 'name', item),
            item.url,
            Player.MPV,
            self.player_args,
        )
        play_stream(item.url, Player.MPV, extra_args=self.player_args)
        return action.Signal.BACK

    async def open_chat(self, item) -> action.Result:
        if not item.live:
            err = f'item {item.name!s} must be online'
            raise ChannelOfflineError(err)
        log.debug(f'opening chat for {item.name}')
        webbrowser.open_new_tab(item.chat)
        return action.Signal.BACK

    async def open_channel(self, item) -> action.Result:
        webbrowser.open_new_tab(item.url)
        return action.Signal.BACK

    async def follow_channel(self, item) -> action.Result:
        await self.content.local.channels.follow(item)
        return action.Signal.BACK

    async def unfollow_channel(self, item) -> action.Result:
        self.content.local.channels.unfollow(item.user_id)
        return action.Signal.BACK

    async def follow_game(self, item) -> action.Result:
        self.content.local.games.follow(item)
        return action.Signal.BACK

    async def unfollow_game(self, game_id: str) -> action.Result:
        self.content.local.games.unfollow(game_id)
        return action.Signal.BACK

    async def print_item(self, item) -> action.Result:
        dev.run(dev.Development.PRINT_JSON, self.menu, {item.name: item})
        return action.Signal.BACK

    async def print_type(self, item) -> action.Result:
        dev.run(dev.Development.PRINT_TYPE, self.menu, {item.name: item})
        return action.Signal.BACK

    async def save_as_json(self, item) -> action.Result:
        dev.run(dev.Development.SAVE_JSON, self.menu, {item.name: item})
        return action.Signal.BACK

    async def save_as_json_with_date(self, item) -> action.Result:
        dev.run(dev.Development.SAVE_JSON_DATE, self.menu, {item.name: item})
        return action.Signal.BACK

    async def set_reminder(self, item) -> action.Result:
        raise NotImplementedError

    async def remove_reminder(self, item) -> action.Result:
        raise NotImplementedError
