from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from typing import TYPE_CHECKING
from typing import Any

from twitch import fmt
from twitch import sort
from twitch._exceptions import ItemNotPlaylableError
from twitch.constants import ActionAborted
from twitch.constants import UserCancel
from twitch.menu import action
from twitch.menu import opts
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


def _info_row(label: str, description: str) -> opts.Option:
    return opts.Option(action=action.Stream.INFO, label=label, description=description)


class Views:
    """Screens."""

    def __init__(self, content: Content, prompt: Prompt, actions: Actions) -> None:
        self.content = content
        self.prompt = prompt
        self.actions = actions

    # lists

    async def _list(self, items, mesg: str) -> action.Result:
        return await self.run(items, mesg, on_escape=action.Signal.BACK)

    async def streams(self) -> action.Result:
        return await self._list(*await self.content.streams())

    async def channels(self) -> action.Result:
        return await self._list(*await self.content.followed_channels())

    async def local_channels(self) -> action.Result:
        return await self._list(*await self.content.local_channels())

    async def show_local_games_with_streams(self) -> action.Result:
        return await self.followed_games(*await self.content.local.games.process())

    async def local_games_fast(self) -> action.Result:
        return await self._browse_games(*await self.content.local_games())

    async def streams_and_channels(self) -> action.Result:
        return await self.run(*await self.content.channels_and_streams())

    async def all_streams(self) -> action.Result:
        return await self._list(*await self.content.channels_and_streams())

    async def videos(self, item) -> action.Result:
        return await self._pick_and_play(*await self.content.videos(item))

    async def clips(self, item) -> action.Result:
        return await self._browse_clips(*await self.content.clips(item))

    async def upcoming_event(self, item: FollowedStream) -> action.Result:
        return await self._show_upcoming_events(lambda: self.content.upcoming_event(item.user_id))

    async def all_upcoming_events(self) -> action.Result:
        return await self._show_upcoming_events(self.content.all_upcoming_events)

    async def top_games(self) -> action.Result:
        return await self._browse_categories(await self.content.top_games(), 'top')

    async def followed_games(self, games, _mesg: str) -> action.Result:
        return await self._browse_categories(await self.content.local_games_with_streams(games), 'followed')

    async def game_clips(self, game_id: str) -> action.Result:
        return await self._browse_clips(*await self.content.game_clips(game_id))

    async def game_videos(self, game_id: str) -> action.Result:
        return await self._pick_and_play(*await self.content.game_videos(game_id))

    async def top_streams(self) -> action.Result:
        streams = {s.name: s for s in await self.content.top_streams()}
        return await self._list(streams, f'> Showing ({len(streams)}) top streams')

    async def channel_game(self, game_id: str) -> action.Result:
        streams = await self.content.game_streams(game_id)
        if not streams:
            self.prompt.select({}, mesg='> No <streams> found')
            return action.Signal.BACK

        viewers = sum(s.viewer_count for s in streams.values())
        mesg = f'> Showing ({len(streams)}) <streams> with {fmt.number(viewers)} viewers'
        return await self.run(streams, mesg, on_escape=action.Signal.BACK)

    async def by_channel_query(self) -> action.Result:
        query = self.prompt.input('Search <channels> by query', 'TwitchChannelSearch> ')
        if not query:
            log.warning('query search cancelled by user')
            return action.Signal.BACK

        items = {c.id: c for c in await self.content.search_channels(query)}
        return await self._list(
            sort.by(items, key=sort.by_live),
            f'> Showing ({len(items)}) <channels> by query: "{query}"',
        )

    async def account(self) -> action.Result:
        from twitch.app import account

        acc = account.Account(self.content, self.prompt)
        return await acc.view()

    async def by_game_query(self) -> action.Result:
        query = self.prompt.input('Search <games> or <categories>', 'TwitchGameSearch> ')
        if not query:
            log.warning('query search cancelled by user')
            return action.Signal.BACK

        games = {g.id: g for g in await self.content.search_games(query)}
        if not games:
            self.prompt.select({}, mesg=f'> No <games> or <categories> found with {query=}')
            return action.Signal.BACK

        mesg = f"> Showing ({len(games)}) <games> or <categories> from <query> '{query}'"
        return await self._browse_games(games, mesg)

    async def game(self, item: GameRef) -> action.Result:
        handlers = {
            action.Game.LIVE: self.channel_game,
            action.Game.CLIPS: self.game_clips,
            action.Game.VIDEOS: self.game_videos,
            action.Game.UNFOLLOW: self.actions.unfollow_game,
            action.Game.FOLLOW: self._game_follow,
        }

        async def options():
            is_followed = await self.content.local.games.is_followed(item.id)
            hidden = action.Game.FOLLOW if is_followed else action.Game.UNFOLLOW
            options = {o.action.value: o for o in opts.GAMES if o.action != hidden}
            return self.prompt.with_dev(options)

        async def pick(opt):
            handler = handlers.get(opt.action)
            return await handler(item.id) if handler else action.Signal.STAY

        return await self.prompt.loop(
            options=options,
            on_pick=pick,
            mesg=f'> game <{item.game_name}> actions',
            dev_items={item.id: item},
        )

    # items

    async def run(self, items, mesg, *, on_escape=None):
        def cancel(key):
            if not items:
                return action.Signal.BACK
            if key == UserCancel(1) and on_escape is not None:
                return on_escape
            return UserCancel(key)

        async def pick(item):
            if not hasattr(item, 'playable'):
                err = f'{item!r} is not playable'
                raise ItemNotPlaylableError(err)
            return await self._item_actions(item)

        options = self.prompt.with_nav(
            self.prompt.with_dev(items),
        )

        return await self.prompt.loop(
            options=options,
            on_pick=pick,
            mesg=mesg,
            on_cancel=cancel,
            dev_items=items,
        )

    async def _item_actions(self, item) -> action.Result:
        handlers = {
            action.Stream.PLAY: self.actions.play,
            action.Stream.CLIPS: self.clips,
            action.Stream.VIDEOS: self.videos,
            action.Stream.INFO: self.info,
            action.Stream.OPEN: self.actions.open_channel,
            action.Stream.CHAT: self.actions.open_chat,
            action.Stream.GAME: self.game,
            action.Stream.FOLLOW: self.actions.follow_channel,
            action.Stream.UNFOLLOW: self.actions.unfollow_channel,
            action.Stream.UPCOMING: self.upcoming_event,
        }

        mesg = f'> item <{item.name}> actions'
        hidden: set[action.Stream] = set()

        async def options():
            all_options = await self._action_options(item)
            options = {k: o for k, o in all_options.items() if o.action not in hidden}
            return self.prompt.with_dev(options)

        async def pick(opt):
            nonlocal mesg
            handler = handlers.get(opt.action)
            if not handler:
                return action.Signal.BACK
            result = await handler(item=item)
            if opt.action == action.Stream.PLAY:
                hidden.add(action.Stream.PLAY)
                mesg = f'> item <{item.name}> actions\n> Playing stream in MPV'
                return action.Signal.BACK
            return result

        return await self.prompt.loop(
            options=options,
            on_pick=pick,
            mesg=lambda: mesg,
            dev_items={item.user_id: item},
        )

    async def _is_followed_on_twitch(self, item) -> bool:
        if (flag := getattr(item, 'followed', None)) is not None:
            return flag
        return await self.content.is_followed(item.user_id)  # unknown origin, so look it up

    async def _action_options(self, item) -> dict:
        hidden = {action.Stream.UNFOLLOW, action.Stream.FOLLOW}

        if await self.content.local.channels.is_followed(item.user_id):
            hidden.remove(action.Stream.UNFOLLOW)
        elif not await self._is_followed_on_twitch(item):
            hidden.remove(action.Stream.FOLLOW)

        if not item.playable:
            hidden.update({action.Stream.PLAY, action.Stream.CHAT, action.Stream.GAME})

        return {o.action.value: o for o in opts.STREAM if o.action not in hidden}

    async def _go_to_broadcaster(self, user_id: str) -> action.Result:
        channel, stream = await asyncio.gather(
            self.content.channel_by_id(user_id),
            self.content.get_stream_by_id(user_id),
        )

        item = stream or channel
        if not item:
            self.prompt.select({}, mesg='> Not found')
            return action.Signal.STAY

        return await self.run(
            {item.name: item},
            f'> channel <{item.name}>',
            on_escape=action.Signal.BACK,
        )

    def _cancel(self, key):
        if key in (UserCancel(1), ActionAborted(130)):
            return action.Signal.BACK
        return key

    async def _browse_clips(self, items, mesg: str) -> action.Result:
        options = {o.action.value: o for o in opts.CLIPS}
        handlers = {
            action.Clip.PLAY: self._playit,
            action.Clip.CREATOR: lambda item: self._go_to_broadcaster(item.creator_id),
            action.Clip.BROADCASTER: lambda item: self._go_to_broadcaster(item.broadcaster_id),
        }

        async def pick(item):
            return await self._choose(item, options, handlers, item.header)

        return await self.prompt.loop(
            options=self.prompt.with_nav(self.prompt.with_dev(items)),
            on_pick=pick,
            mesg=mesg,
            dev_items=items,
            on_cancel=self._cancel,
        )

    async def info(self, item) -> action.Result:
        rows = opts.model_to_menu_opts(
            item,
            action.Stream.INFO,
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
            started_time = opts.Option(
                action=action.Stream.INFO,
                label='StartedTime',
                description=fmt.calculate_live_time(item.started_at),
            )
            rows = {'started_time': started_time} | rows

        # url goes first, and may be a property rather than a field
        if hasattr(item, 'url'):
            url = opts.Option(action=action.Stream.INFO, label='URL', description=str(item.url))
            rows = {'url': url} | rows

        # sanitize for display without modifying the cached item
        if 'title' in rows:
            rows['title'] = replace(rows['title'], description=item.title)

        if 'language' in rows:
            rows['language'] = replace(rows['language'], description=item.language.upper())

        if 'followed_at' in rows:
            rows['followed_since'] = opts.Option(
                action=action.Stream.INFO,
                label='FollowedSince',
                description=fmt.calculate_live_time(item.followed_at),
            )

        return await self.prompt.clipboard(
            rows=self.prompt.with_nav(rows),
            title=f'> item <{item.name}> information',
        )

    async def _show_upcoming_events(self, fetch: Callable[[], Awaitable[tuple[Any, ...]]]) -> action.Result:
        event_options = {o.action.value: o for o in opts.EVENTS}
        handlers = {
            action.Event.SET_REMINDER: self.actions.set_reminder,
            action.Event.REMOVE_REMINDER: self.actions.remove_reminder,
            action.Event.HIDE: self.actions.hide_event,
        }

        items, mesg = await fetch()
        menu_items = self.prompt.with_nav(self.prompt.with_dev(items))

        async def pick(item):
            return await self._choose(item, event_options, handlers, '> Upcoming events')

        return await self.prompt.loop(
            options=menu_items,
            on_pick=pick,
            mesg=mesg,
            dev_items=items,
        )

    async def _pick_and_play(self, items, mesg: str) -> action.Result:
        return await self.prompt.loop(
            options=self.prompt.with_nav(self.prompt.with_dev(items)),
            on_pick=self._playit,
            mesg=mesg,
            dev_items=items,
            on_cancel=self._cancel,
        )

    async def _choose(self, item, options, handlers, mesg: str) -> action.Result:
        async def pick(event):
            handler = handlers.get(event.action)
            return await handler(item=item) if handler else action.Signal.STAY

        return await self.prompt.loop(
            options=options,
            on_pick=pick,
            mesg=mesg,
            dev_items={item.user_id: item},
        )

    async def _browse_categories(self, categories: Mapping[str, Category], kind: str) -> action.Result:
        viewers = sum(c.total_viewers() for c in categories.values())
        chans = sum(c.channels_live() for c in categories.values())
        mesg = f'> Showing ({len(categories)}) {kind} categories ({chans} streams and {fmt.number(viewers)} viewers)'
        return await self._browse_games(categories, mesg)

    async def _browse_games(self, games, mesg):
        async def pick(game):
            return await self.game(GameRef(id=game.id, game_name=game.name))

        options = self.prompt.with_nav(self.prompt.with_dev(games))
        return await self.prompt.loop(
            options=options,
            on_pick=pick,
            mesg=mesg,
            dev_items=games,
        )

    async def _game_follow(self, game_id: str) -> action.Result:
        game = await self.content.game(game_id)
        if not game:
            log.warning('game not found: id=%s', game_id)
            return action.Signal.BACK
        await self.actions.follow_game(game)
        return action.Signal.BACK

    async def _playit(self, item) -> action.Result:
        if not getattr(item, 'playable', False):
            err = f"item='{item.name}' is not playable"
            raise ItemNotPlaylableError(err)
        if hasattr(item, 'watched'):
            item.watched = True
        return await self.actions.play(item)
