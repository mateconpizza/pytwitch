from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import Any

from twitch import clipboard
from twitch import fmt
from twitch import opts
from twitch import sort
from twitch._exceptions import ItemNotPlaylableError
from twitch.constants import ActionAborted
from twitch.constants import UserCancel
from twitch.models.category import GameRef

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from collections.abc import Callable
    from collections.abc import Mapping

    from twitch.app.actions import Actions
    from twitch.app.content import Content
    from twitch.app.prompt import Prompt
    from twitch.models.category import Category
    from twitch.models.streams import FollowedStream


log = logging.getLogger(__name__)

INFO_LABELS = {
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
}

# display-only changes, applied without touching the cached item
INFO_TRANSFORMS: dict[str, Callable[[str], str]] = {
    'title': fmt.sanitize,
    'language': str.upper,
}


def _info_row(label: str, description: str) -> opts.MenuOption:
    return opts.MenuOption(action=opts.StreamAction.INFO, label=label, description=description)


class Views:
    """Screens."""

    def __init__(self, content: Content, prompt: Prompt, actions: Actions) -> None:
        self.content = content
        self.prompt = prompt
        self.actions = actions

    # lists

    async def _list(self, items, mesg: str) -> opts.MenuResult:
        return await self.run(items, mesg, on_escape=opts.MenuNavigation.BACK)

    async def show_streams(self) -> opts.MenuResult:
        return await self._list(*await self.content.streams())

    async def show_channels(self) -> opts.MenuResult:
        return await self._list(*await self.content.channels())

    async def show_local_channels(self) -> opts.MenuResult:
        return await self._list(*await self.content.local_channels())

    async def show_local_games_with_streams(self) -> opts.MenuResult:
        return await self.show_followed_games(*await self.content.local.games.process())

    async def show_local_games_fast(self) -> opts.MenuResult:
        return await self._browse_games(*await self.content.local_games())

    async def show_streams_and_channels(self):
        return await self.run(*await self.content.channels_and_streams())

    async def show_streams_and_channels_back(self) -> opts.MenuResult:
        return await self._list(*await self.content.channels_and_streams())

    async def show_videos(self, item) -> opts.MenuResult:
        return await self._pick_and_play(*await self.content.videos(item))

    async def show_clips(self, item) -> opts.MenuResult:
        return await self._pick_and_play(*await self.content.clips(item))

    async def show_upcoming_event(self, item: FollowedStream) -> opts.MenuResult:
        return await self._show_upcoming_events(lambda: self.content.upcoming_event(item.user_id))

    async def show_all_upcoming_events(self) -> opts.MenuResult:
        return await self._show_upcoming_events(self.content.all_upcoming_events)

    async def show_top_streams(self) -> opts.MenuResult:
        streams = {s.name: s for s in await self.content.top_streams()}
        return await self._list(streams, f'> Showing ({len(streams)}) top streams')

    async def show_channel_game(self, game_id: str) -> opts.MenuResult:
        streams = await self.content.game_streams(game_id)
        if not streams:
            self.prompt.select({}, mesg='> No <streams> found')
            return opts.MenuNavigation.BACK

        mesg = f'> Showing ({len(streams)}) <streams>'
        return await self.run(streams, mesg, on_escape=opts.MenuNavigation.BACK)

    async def show_by_channel_query(self) -> opts.MenuResult:
        query = self.prompt.take_input('Search <channels> by query', 'TwitchChannelSearch> ')
        if not query:
            log.warning('query search cancelled by user')
            return opts.MenuNavigation.BACK

        items = {c.id: c for c in await self.content.search_channels(query)}
        return await self._list(
            sort.by(items, key=sort.by_live),
            f'> Showing ({len(items)}) <channels> by query: "{query}"',
        )

    async def show_by_game_query(self) -> opts.MenuResult:
        query = self.prompt.take_input('Search <games> or <categories>', 'TwitchGameSearch> ')
        if not query:
            log.warning('query search cancelled by user')
            return opts.MenuNavigation.BACK

        games = {g.id: g for g in await self.content.search_games(query)}
        if not games:
            self.prompt.select({}, mesg=f'> No <games> or <categories> found with {query=}')
            return opts.MenuNavigation.BACK

        mesg = f"> Showing ({len(games)}) <games> or <categories> from <query> '{query}'"
        return await self._browse_games(games, mesg)

    async def show_game(self, item: GameRef) -> opts.MenuResult:
        handlers = {
            opts.GameAction.LIVE: self.show_channel_game,
            opts.GameAction.CLIPS: self.show_game_clips,
            opts.GameAction.VIDEOS: self.show_game_videos,
            opts.GameAction.UNFOLLOW: self.actions.unfollow_game,
            opts.GameAction.FOLLOW: self._game_follow,
        }
        if self.prompt.dev:
            handlers.update(self._get_dev_actions())

        while True:
            hidden = {opts.GameAction.UNFOLLOW, opts.GameAction.FOLLOW}
            is_followed = await self.content.local.games.is_followed(item.game_id)

            if not is_followed:
                hidden.remove(opts.GameAction.FOLLOW)
            else:
                hidden.remove(opts.GameAction.UNFOLLOW)

            options = {o.action.value: o for o in opts.GAME_OPTIONS if o.action not in hidden}
            opt, _keycode = self.prompt.select(
                options,
                mesg=f'> game <{item.game_name}> actions',
                preprocessor=self.prompt.formatter(options),
            )

            if opt is None or opt.action == opts.NavigationAction.BACK:
                return opts.MenuNavigation.BACK

            if opt.action == opts.NavigationAction.QUIT:
                return opts.MenuNavigation.QUIT

            if handler := handlers.get(opt.action):
                result = await handler(item.game_id)
                if result is not opts.MenuNavigation.BACK:
                    return result

    async def show_top_games(self) -> opts.MenuResult:
        return await self._browse_categories(await self.content.top_games(), 'top')

    async def show_followed_games(self, games, _mesg: str) -> opts.MenuResult:
        return await self._browse_categories(await self.content.local_games_with_streams(games), 'followed')

    async def show_game_clips(self, game_id: str) -> opts.MenuResult:
        return await self._pick_and_play(*await self.content.game_clips(game_id))

    async def show_game_videos(self, game_id: str) -> opts.MenuResult:
        return await self._pick_and_play(*await self.content.game_videos(game_id))

    # items

    async def run(self, items, mesg: str, *, on_escape=None) -> opts.MenuResult:
        menu_items = self.prompt.with_dev_opts(items)

        while True:
            selected, keycode = self.prompt.select(menu_items, mesg=mesg)

            if selected is None and len(items) == 0:
                return opts.MenuNavigation.BACK

            if isinstance(selected, opts.DevOption):
                opts.Dev.run(selected.action, items)
                continue

            if isinstance(selected, opts.FollowMenuOption):
                return await self._follow_game_action(selected, items)

            if selected is None:
                if keycode == UserCancel(1) and on_escape is not None:
                    return on_escape
                return UserCancel(keycode)

            if not hasattr(selected, 'playable'):
                err = f'{selected!r} is not playable'
                raise ItemNotPlaylableError(err)

            result = await self.item_actions(selected)
            if result is not opts.MenuNavigation.BACK:
                return result

    async def item_actions(self, item) -> opts.MenuResult:
        handlers = {
            opts.StreamAction.PLAY: self.actions.play,
            opts.StreamAction.CLIPS: self.show_clips,
            opts.StreamAction.VIDEOS: self.show_videos,
            opts.StreamAction.INFO: self.show_info,
            opts.StreamAction.OPEN: self.actions.open_channel,
            opts.StreamAction.CHAT: self.actions.open_chat,
            opts.StreamAction.GAME: self.show_game,
            opts.StreamAction.FOLLOW: self.actions.follow_channel,
            opts.StreamAction.UNFOLLOW: self.actions.unfollow_channel,
            opts.StreamAction.UPCOMING: self.show_upcoming_event,
        }
        if self.prompt.dev:
            handlers.update(self._get_dev_actions())

        mesg = f'> item <{item.name}> actions'
        hidden: set[opts.StreamAction] = set()

        while True:
            options = {key: o for key, o in (await self._action_options(item)).items() if o.action not in hidden}
            opt, _ = self.prompt.select(
                options,
                mesg=mesg,
                preprocessor=self.prompt.formatter(options),
            )
            if opt is None or opt.action == opts.NavigationAction.BACK:
                return opts.MenuNavigation.BACK

            if opt.action == opts.NavigationAction.QUIT:
                log.debug('quit requested from item_actions for item=%r', item)
                return opts.MenuNavigation.QUIT

            if handler := handlers.get(opt.action):
                result = await handler(item=item)
                if opt.action == opts.StreamAction.PLAY:
                    hidden.add(opts.StreamAction.PLAY)
                    mesg = f'> item <{item.name}> actions\n> Playing stream in MPV'
                    continue
                if result is not opts.MenuNavigation.BACK:
                    return result

    async def _is_followed_on_twitch(self, item) -> bool:
        if (flag := getattr(item, 'followed', None)) is not None:
            return flag
        return await self.content.is_followed(item.user_id)  # unknown origin, so look it up

    async def _action_options(self, item) -> dict:
        hidden = {opts.StreamAction.UNFOLLOW, opts.StreamAction.FOLLOW}

        if await self.content.local.channels.is_followed(item.user_id):
            hidden.remove(opts.StreamAction.UNFOLLOW)
        elif not await self._is_followed_on_twitch(item):
            hidden.remove(opts.StreamAction.FOLLOW)

        if not item.playable:
            hidden.update({opts.StreamAction.PLAY, opts.StreamAction.CHAT, opts.StreamAction.GAME})

        options = {o.action.value: o for o in opts.STREAM_OPTIONS if o.action not in hidden}

        if self.prompt.dev:
            options.update({o.action.value: o for o in opts.DEV_OPTIONS if o.action not in hidden})

        return options

    async def _pick_and_play(self, items, mesg: str) -> opts.MenuResult:
        while True:
            item, keycode = self.prompt.select(items, mesg=mesg)

            if keycode in (UserCancel(1), ActionAborted(130)):
                return opts.MenuNavigation.BACK

            if item is None:
                return keycode

            if not getattr(item, 'playable', False):
                err = f"item='{item.name}' is not playable"
                raise ItemNotPlaylableError(err)

            result = await self.actions.play(item)
            if result is not opts.MenuNavigation.BACK:
                return result

    async def _follow_game_action(self, option: opts.FollowMenuOption, items: Mapping) -> opts.MenuResult:
        """Follow or unfollow the game that the listed items belong to."""
        item = next(iter(items.values()))

        if option.action == opts.FollowAction.UNFOLLOW:
            return await self.actions.unfollow_game(item.game_id)

        game = await self.content.game(item.game_id)
        if not game:
            log.warning('game not found: id=%s', item.game_id)
            return opts.MenuNavigation.BACK
        return await self.actions.follow_game(game)

    async def show_info(self, item) -> opts.MenuResult:
        rows = opts.model_to_menu_opts(
            item,
            opts.StreamAction.INFO,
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

        if hasattr(item, 'started_at') and item.started_at != '':
            started_time = opts.MenuOption(
                action=opts.StreamAction.INFO,
                label='StartedTime',
                description=fmt.calculate_live_time(item.started_at),
            )
            rows = {'started_time': started_time} | rows

        # url goes first, and may be a property rather than a field
        if hasattr(item, 'url'):
            url = opts.MenuOption(action=opts.StreamAction.INFO, label='URL', description=str(item.url))
            rows = {'url': url} | rows

        # sanitize for display without modifying the cached item
        if 'title' in rows:
            rows['title'] = rows['title'].model_copy(update={'description': fmt.sanitize(item.title)})

        if 'language' in rows:
            rows['language'] = rows['language'].model_copy(update={'description': item.language.upper()})

        if 'followed_at' in rows:
            rows['followed_since'] = opts.MenuOption(
                action=opts.StreamAction.INFO,
                label='FollowedSince',
                description=fmt.calculate_live_time(item.followed_at),
            )

        mesg = f'> item <{item.name}> information\n> Hit enter to copy'
        while True:
            selected, _ = self.prompt.select(
                rows,
                mesg=mesg,
                preprocessor=self.prompt.formatter(rows),
            )
            if selected is None:
                return opts.MenuNavigation.BACK
            clipboard.copy(selected.description)
            mesg = f"> item <{item.name}> information\n> Copied '{selected.label}' to clipboard"

    async def _show_upcoming_events(self, fetch: Callable[[], Awaitable[tuple[Any, ...]]]) -> opts.MenuResult:
        options = {o.action.value: o for o in opts.EVENT_OPTIONS}
        handlers = {
            opts.EventAction.SET_REMINDER: self.actions.set_reminder,
            opts.EventAction.REMOVE_REMINDER: self.actions.remove_reminder,
        }
        if self.prompt.dev:
            options.update({o.action.value: o for o in opts.DEV_OPTIONS})
            handlers.update(self._get_dev_actions())

        while True:
            event, _keycode = self.prompt.select(*await fetch())
            if not event:
                return opts.MenuNavigation.BACK

            selected, _keycode = self.prompt.select(
                options,
                mesg='> event fixme',
                preprocessor=self.prompt.formatter(options),
            )
            if not selected:
                return opts.MenuNavigation.BACK

            if handler := handlers.get(selected.action):
                result = await handler(item=event)
                if result is not opts.MenuNavigation.BACK:
                    return result

    async def _browse_categories(self, categories: Mapping[str, Category], kind: str) -> opts.MenuResult:
        viewers = sum(c.total_viewers() for c in categories.values())
        chans = sum(c.channels_live() for c in categories.values())
        mesg = f'> Showing ({len(categories)}) {kind} categories ({chans} streams and {fmt.number(viewers)} viewers)'
        return await self._browse_games(categories, mesg)

    async def _browse_games(self, games: Mapping[str, Any], mesg: str) -> opts.MenuResult:
        """Let the user pick a game (or category) from `games` and open its menu."""
        menu_items = self.prompt.with_dev_opts(games)

        while True:
            game, _keycode = self.prompt.select(menu_items, mesg=mesg)

            if game is None:
                return opts.MenuNavigation.BACK

            if isinstance(game, opts.DevOption):
                opts.Dev.run(game.action, games)
                continue

            await self.show_game(GameRef(game_id=game.id, game_name=game.name))

    def _get_dev_actions(self) -> dict:
        return {
            opts.DevAction.PRINT_JSON: self.actions.print_item,
            opts.DevAction.PRINT_TYPE: self.actions.print_type,
            opts.DevAction.SAVE_JSON: self.actions.save_as_json,
            opts.DevAction.SAVE_JSON_DATE: self.actions.save_as_json_with_date,
        }

    async def _game_follow(self, game_id: str) -> opts.MenuResult:
        game = await self.content.game(game_id)
        if not game:
            log.warning('game not found: id=%s', game_id)
            return opts.MenuNavigation.BACK
        await self.actions.follow_game(game)
        return opts.MenuNavigation.BACK
