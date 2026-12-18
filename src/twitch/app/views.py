from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import Any

from twitch import clipboard
from twitch import fmt
from twitch._exceptions import ItemNotPlaylableError
from twitch.constants import ActionAborted
from twitch.constants import UserCancel
from twitch.options import DEV_OPTIONS
from twitch.options import STREAM_OPTIONS
from twitch.options import Dev
from twitch.options import DevAction
from twitch.options import DevOption
from twitch.options import FollowAction
from twitch.options import FollowMenuOption
from twitch.options import MenuNavigation
from twitch.options import MenuOption
from twitch.options import MenuResult
from twitch.options import StreamAction
from twitch.options import model_to_menu_opts

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from collections.abc import Callable
    from collections.abc import Mapping

    from twitch.app.actions import Actions
    from twitch.app.content import Content
    from twitch.app.prompt import Prompt
    from twitch.models.streams import FollowedStream


log = logging.getLogger(__name__)


class Views:
    """Screens."""

    def __init__(self, content: Content, prompt: Prompt, actions: Actions) -> None:
        self.content = content
        self.prompt = prompt
        self.actions = actions

    # lists

    async def _list(self, items, mesg: str) -> MenuResult:
        return await self.run(items, mesg, on_escape=MenuNavigation.BACK)

    async def show_streams(self) -> MenuResult:
        return await self._list(*await self.content.streams())

    async def show_channels(self) -> MenuResult:
        return await self._list(*await self.content.channels())

    async def show_local_channels(self) -> MenuResult:
        return await self._list(*await self.content.local_channels())

    async def show_local_games(self) -> MenuResult:
        return await self.show_followed_games(*await self.content.local.games.process())

    async def show_streams_and_channels(self):
        return await self.run(*await self.content.channels_and_streams())

    async def show_streams_and_channels_back(self) -> MenuResult:
        return await self._list(*await self.content.channels_and_streams())

    async def show_videos(self, item) -> MenuResult:
        return await self._pick_and_play(*await self.content.videos(item))

    async def show_clips(self, item) -> MenuResult:
        return await self._pick_and_play(*await self.content.clips(item))

    async def show_upcoming_event(self, item: FollowedStream) -> MenuResult:
        return await self._show_upcoming_events(lambda: self.content.upcoming_event(item.user_id))

    async def show_all_upcoming_events(self) -> MenuResult:
        return await self._show_upcoming_events(self.content.all_upcoming_events)

    async def show_top_streams(self) -> MenuResult:
        streams = {s.name: s for s in await self.content.top_streams()}
        return await self._list(streams, f'> Showing ({len(streams)}) top streams')

    async def show_top_games(self) -> MenuResult:
        log.info('processing top games')
        categories = await self.content.top_games()

        nviewers = sum(c.total_viewers() for c in categories.values())
        nchannels = sum(c.channels_live() for c in categories.values())
        mesg = f'> Showing {len(categories)} top categories '
        mesg += f'({nchannels} streams and {fmt.number(nviewers)} viewers)'
        menu_items = self.prompt.with_dev_opts(categories)

        while True:
            cat, _ = self.prompt.select(menu_items, mesg=mesg)
            if cat is None:
                return MenuNavigation.BACK

            if isinstance(cat, DevOption):
                Dev.run(cat.action, categories)
                return MenuNavigation.BACK

            is_followed = await self.content.local.games.is_followed(cat.id)
            options = self.prompt.with_follow_unfollow_opts(cat.channels, is_followed)

            sub = f'> Showing ({len(cat.channels)}) streams from <{cat.name}> category'
            result = await self._list(options, sub)
            if result is not MenuNavigation.BACK:
                return result

    async def show_by_channel_query(self) -> MenuResult:
        query = self.prompt.take_input('Search <channels> by query', 'TwitchChannelSearch> ')
        if not query:
            log.warning('query search cancelled by user')
            return MenuNavigation.BACK

        items = {c.id: c for c in await self.content.search_channels(query)}
        return await self._list(items, f'> Showing ({len(items)}) <channels> by query: "{query}"')

    async def show_by_game_query(self) -> MenuResult:
        query = self.prompt.take_input(
            'Search <games> or <categories>',
            'TwitchGameSearch> ',
        )
        if not query:
            log.warning('query search cancelled by user')
            return MenuNavigation.BACK

        games = {g.id: g for g in await self.content.search_games(query)}
        if not games:
            self.prompt.select({}, mesg=f'> No <games> or <categories> found with {query=}')
            return MenuNavigation.BACK

        menu_items = self.prompt.with_dev_opts(games)
        mesg = f"> Showing ({len(games)}) <games> or <categories> from <query> '{query}'"

        while True:
            game, _ = self.prompt.select(menu_items, mesg=mesg)

            if isinstance(game, DevOption):
                Dev.run(game.action, games)
                continue

            if game is None:
                return MenuNavigation.BACK

            streams = {s.id: s for s in await self.content.streams_by_game(game.id)}

            result = await self._show_game_streams(
                game.id,
                game.name,
                streams,
            )
            if result is not MenuNavigation.BACK:
                return result

    async def show_channel_game(self, item: FollowedStream) -> MenuResult:
        streams = {s.id: s for s in await self.content.streams_by_game(item.game_id)}
        result = await self._show_game_streams(
            item.game_id,
            item.game_name,
            streams,
        )
        if result is not MenuNavigation.BACK:
            return result
        return MenuNavigation.BACK

    async def show_followed_games(self, games, _mesg: str) -> MenuResult:
        categories = await self.content.local_games(games)

        nviewers = sum(c.total_viewers() for c in categories.values())
        nchannels = sum(c.channels_live() for c in categories.values())

        mesg = f'> Showing {len(categories)} top categories ({nchannels} streams and {fmt.number(nviewers)} viewers)'

        menu_items = self.prompt.with_dev_opts(categories)

        while True:
            cat, _keycode = self.prompt.select(menu_items, mesg=mesg)

            if isinstance(cat, DevOption):
                Dev.run(cat.action, categories)
                continue

            if cat is None:
                return MenuNavigation.BACK

            result = await self._show_game_streams(
                cat.id,
                cat.name,
                cat.channels,
            )
            if result is not MenuNavigation.BACK:
                return result

    # items

    async def run(self, items, mesg: str, *, on_escape=None) -> MenuResult:
        menu_items = self.prompt.with_dev_opts(items)

        while True:
            selected, keycode = self.prompt.select(menu_items, mesg=mesg)

            if selected is None and len(items) == 0:
                return MenuNavigation.BACK

            if isinstance(selected, DevOption):
                Dev.run(selected.action, items)
                continue

            if isinstance(selected, FollowMenuOption):
                return await self._follow_game_action(selected, items)

            if selected is None:
                if keycode == UserCancel(1) and on_escape is not None:
                    return on_escape
                return UserCancel(keycode)

            if not hasattr(selected, 'playable'):
                err = f'{selected!r} is not playable'
                raise ItemNotPlaylableError(err)

            result = await self.item_actions(selected)
            if result is not MenuNavigation.BACK:
                return result

    async def item_actions(self, item) -> MenuResult:
        handlers = {
            StreamAction.PLAY: self.actions.play,
            StreamAction.CLIPS: self.show_clips,
            StreamAction.VIDEOS: self.show_videos,
            StreamAction.INFO: self.show_info,
            StreamAction.OPEN: self.actions.open_channel,
            StreamAction.CHAT: self.actions.open_chat,
            StreamAction.GAME: self.show_channel_game,
            StreamAction.FOLLOW: self.actions.follow_channel,
            StreamAction.UNFOLLOW: self.actions.unfollow_channel,
        }
        if self.prompt.dev:
            handlers.update(
                {
                    DevAction.PRINT_JSON: self.actions.print_item,
                    DevAction.PRINT_TYPE: self.actions.print_type,
                    DevAction.SAVE_JSON: self.actions.save_as_json,
                    DevAction.SAVE_JSON_DATE: self.actions.save_as_json_with_date,
                }
            )

        while True:
            opt, _ = self.prompt.select(
                await self._action_options(item),
                mesg=f'> item <{item.name}> actions',
                preprocessor=self.prompt.formatter(),
            )
            if opt is None or opt.action == StreamAction.BACK:
                return MenuNavigation.BACK
            if opt.action == StreamAction.QUIT:
                return UserCancel(1)

            if handler := handlers.get(opt.action):
                result = await handler(item=item)
                # playing returns to the previous list, as before
                if opt.action == StreamAction.PLAY or result is not MenuNavigation.BACK:
                    return result

    async def _action_options(self, item) -> dict:
        hidden = {StreamAction.UNFOLLOW, StreamAction.FOLLOW}

        is_local = await self.content.local.channels.is_followed(item.user_id)
        on_twitch = await self.content.is_followed(item.user_id)

        if is_local:
            hidden.remove(StreamAction.UNFOLLOW)
        elif not on_twitch:
            hidden.remove(StreamAction.FOLLOW)

        if not item.playable:
            hidden.update({StreamAction.PLAY, StreamAction.CHAT, StreamAction.GAME, StreamAction.CHAT})

        options = {o.action.value: o for o in STREAM_OPTIONS if o.action not in hidden}

        if self.prompt.dev:
            dev_opts = {o.action.value: o for o in DEV_OPTIONS if o.action not in hidden}
            options.update(dev_opts)

        return options

    async def _pick_and_play(self, items, mesg: str) -> MenuResult:
        while True:
            item, keycode = self.prompt.select(items, mesg=mesg)

            if keycode in (UserCancel(1), ActionAborted(130)):
                return MenuNavigation.BACK

            if item is None:
                return keycode

            if not getattr(item, 'playable', False):
                err = f"item='{item.name}' is not playable"
                raise ItemNotPlaylableError(err)

            result = await self.actions.play(item)
            if result is not MenuNavigation.BACK:
                return result

    async def _follow_game_action(self, option: FollowMenuOption, items: Mapping) -> MenuResult:
        """Follow or unfollow the game that the listed items belong to."""
        item = next(iter(items.values()))

        if option.action == FollowAction.UNFOLLOW:
            return await self.actions.unfollow_game(item.game_id)

        game = await self.content.fetch.game_by_id(item.game_id, self.content.render)
        if not game:
            log.warning('game not found: id=%s', item.game_id)
            return MenuNavigation.BACK
        return await self.actions.follow_game(game)

    async def _show_game_streams(self, game_id: str, game_name: str, streams: dict[str, Any]) -> MenuResult:
        is_followed = await self.content.local.games.is_followed(game_id)
        options = self.prompt.with_follow_unfollow_opts(streams, is_followed)
        menu_items = self.prompt.with_dev_opts(options)

        mesg = f'> Showing ({len(streams)}) streams from <{game_name}> game'
        if not streams:
            mesg = f'> No streams found for <{game_name}>'

        while True:
            selected, _ = self.prompt.select(menu_items, mesg=mesg)

            if isinstance(selected, DevOption):
                Dev.run(selected.action, streams)
                continue

            if isinstance(selected, FollowMenuOption):
                if selected.action == FollowAction.FOLLOW:
                    game = await self.content.fetch.game_by_id(game_id, self.content.render)
                    if not game:
                        log.warning('game not found: id=%s', game_id)
                        return MenuNavigation.BACK
                    return await self.actions.follow_game(game)
                return await self.actions.unfollow_game(game_id)

            if selected is None:
                return MenuNavigation.BACK

            if not hasattr(selected, 'playable'):
                err = f'{selected!r} is not playable'
                raise ItemNotPlaylableError(err)

            result = await self.item_actions(selected)
            if result is not MenuNavigation.BACK:
                return result

    async def show_info(self, item) -> MenuResult:
        rows = model_to_menu_opts(
            item,
            StreamAction.INFO,
            labels={
                'broadcaster_id': 'BroadcasterID',
                'broadcaster_login': 'LoginName',
                'broadcaster_name': 'BroadcasterName',
                'followed_at': 'FollowedAt',
                'game_id': 'GameID',
                'game_name': 'Game',
                'id': 'ID',
                'is_mature': 'IsMature',
                'started_at': 'StartedAt',
                'thumbnail_url': 'ThumbnailUrl',
                'user_id': 'UserID',
                'user_login': 'LoginName',
                'user_name': 'UserName',
                'viewer_count': 'Viewers',
            },
            formatter=fmt.format_value,
        )

        if 'started_at' in rows:
            started_time = MenuOption(
                action=StreamAction.INFO,
                label='StartedTime',
                description=fmt.calculate_live_time(item.started_at),
            )
            rows = {'started_time': started_time} | rows

        # url goes first, and may be a property rather than a field
        if hasattr(item, 'url'):
            url = MenuOption(action=StreamAction.INFO, label='URL', description=str(item.url))
            rows = {'url': url} | rows

        # sanitize for display without modifying the cached item
        if 'title' in rows:
            rows['title'] = rows['title'].model_copy(update={'description': fmt.sanitize(item.title)})

        if 'language' in rows:
            rows['language'] = rows['language'].model_copy(update={'description': item.language.upper()})

        if 'followed_at' in rows:
            rows['followed_since'] = MenuOption(
                action=StreamAction.INFO,
                label='FollowedSince',
                description=fmt.calculate_live_time(item.followed_at),
            )

        while True:
            selected, _ = self.prompt.select(
                rows,
                mesg=f'> item <{item.name}> information\n> Hit enter to copy',
                preprocessor=self.prompt.formatter(rows),
            )
            if selected is None:
                return MenuNavigation.BACK
            clipboard.copy(selected.description)

    async def _show_upcoming_events(self, fetch: Callable[[], Awaitable[tuple[Any, ...]]]) -> MenuResult:
        while True:
            selected, _keycode = self.prompt.select(*await fetch())
            if not selected:
                return MenuNavigation.BACK
