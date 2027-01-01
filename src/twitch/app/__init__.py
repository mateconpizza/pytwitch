# twitch/app

from __future__ import annotations

from typing import TYPE_CHECKING

from twitch.app.actions import Actions
from twitch.app.content import Content
from twitch.app.prompt import Prompt
from twitch.app.views import Views
from twitch.menu import action
from twitch.menu import opts

if TYPE_CHECKING:
    from pyselector.interfaces import MenuInterface

    from twitch.client import Fetcher


class App:
    def __init__(
        self,
        fetcher: Fetcher,
        selector: MenuInterface,
        player_args: str,
        render: opts.Render,
        dev: bool = False,
    ) -> None:
        self.content = Content(fetcher, render)
        self.prompt = Prompt(selector, render, dev)
        self.views = Views(self.content, self.prompt, Actions(self.content, selector, player_args))

    async def close(self) -> None:
        return await self.content.close()

    async def browse(self) -> action.Result:
        options = {f'{o.action.value}:{i}' if o.is_separator else o.action.value: o for i, o in enumerate(opts.BROWSE)}
        handlers = {
            action.Browse.STREAMS: self.views.streams,
            action.Browse.CHANNELS: self.views.channels,
            action.Browse.GAMES: self.views.local_games_fast,
            action.Browse.STREAMS_AND_LOCAL: self.views.all_streams,
            action.Browse.UPCOMING_STREAMS: self.views.all_upcoming_events,
            action.Browse.LOCAL_CHANNELS: self.views.local_channels,
            action.Browse.TOP_STREAMS: self.views.top_streams,
            action.Browse.TOP_GAMES: self.views.top_games,
            action.Browse.QUERY_CHANNEL: self.views.by_channel_query,
            action.Browse.QUERY_GAME: self.views.by_game_query,
            action.Browse.ACCOUNT: self.views.account,
        }
        preprocessor = self.prompt.formatter(options)
        selected_index = 0
        while True:
            opt, keycode = self.prompt.select(
                options,
                preprocessor=preprocessor,
                selected_index=selected_index,
            )
            if opt is None:
                return keycode

            selected_index = opts.index_of(
                options.values(),
                opt,
                default=selected_index,
            )

            if opt.action == action.Navigation.BACK:
                return 0

            if handler := handlers.get(opt.action):
                result = await handler()
                if result is action.Signal.QUIT:
                    return 0
                if result is not action.Signal.BACK:
                    return result
