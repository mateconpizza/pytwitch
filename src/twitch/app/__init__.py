# twitch/app

from __future__ import annotations

from typing import TYPE_CHECKING

from twitch import opts
from twitch.app.account import AccountMenu
from twitch.app.actions import Actions
from twitch.app.content import Content
from twitch.app.prompt import Prompt
from twitch.app.views import Views

if TYPE_CHECKING:
    from pyselector.interfaces import MenuInterface

    from twitch.client import Fetcher


class App:
    def __init__(
        self,
        fetcher: Fetcher,
        menu: MenuInterface,
        player_args: str,
        render: opts.RenderOpts,
        dev: bool = False,
    ) -> None:
        self.content = Content(fetcher, render)
        self.prompt = Prompt(menu, render, dev)
        self.views = Views(self.content, self.prompt, Actions(self.content, player_args))
        self.account = AccountMenu(self.content, self.prompt)

    @property
    def is_logged_in(self) -> bool:
        return self.account.is_authenticated

    def refresh(self) -> None:
        self.content.cache.clear()

    async def browse(self) -> int:
        options = {
            f'{o.action.value}:{i}' if o.is_separator else o.action.value: o for i, o in enumerate(opts.BROWSE_OPTIONS)
        }
        views = self.views
        handlers = {
            opts.BrowseAction.STREAMS: views.show_streams,
            opts.BrowseAction.CHANNELS: views.show_channels,
            opts.BrowseAction.GAMES: views.show_local_games_fast,
            opts.BrowseAction.CHANNELS_AND_STREAMS: views.show_streams_and_channels_back,
            opts.BrowseAction.UPCOMING_STREAMS: views.show_all_upcoming_events,
            opts.BrowseAction.LOCAL_CHANNELS: views.show_local_channels,
            opts.BrowseAction.TOP_STREAMS: views.show_top_streams,
            opts.BrowseAction.TOP_GAMES: views.show_top_games,
            opts.BrowseAction.QUERY_CHANNEL: views.show_by_channel_query,
            opts.BrowseAction.QUERY_GAME: views.show_by_game_query,
            opts.BrowseAction.ACCOUNT: self.account.show,
        }
        preprocessor = self.prompt.formatter(options)

        while True:
            opt, keycode = self.prompt.select(options, preprocessor=preprocessor)
            if opt is None:
                return keycode
            if opt.action == opts.NavigationAction.BACK:
                return 0

            if handler := handlers.get(opt.action):
                result = await handler()
                if result is opts.MenuNavigation.QUIT:
                    return 0
                if result is not opts.MenuNavigation.BACK:
                    return result
