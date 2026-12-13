# app.py
from __future__ import annotations

import contextlib
import functools
import json
import logging
import typing
import webbrowser
from dataclasses import asdict
from datetime import UTC
from datetime import datetime
from typing import Any
from typing import TypeVar

from twitch import auth
from twitch import clipboard
from twitch import fmt
from twitch._exceptions import ChannelOfflineError
from twitch._exceptions import ItemNotPlaylableError
from twitch.cache import AsyncTTLCache
from twitch.constants import SEPARATOR
from twitch.constants import ActionAborted
from twitch.constants import UserCancel
from twitch.models import EXCLUDED_FIELDS
from twitch.models.local import LocalFollowed
from twitch.options import ACCOUNT_OPTIONS
from twitch.options import BROWSE_OPTIONS
from twitch.options import STREAM_OPTIONS
from twitch.options import AccountAction
from twitch.options import BrowseAction
from twitch.options import Dev
from twitch.options import DevOption
from twitch.options import MenuNavigation
from twitch.options import MenuOption
from twitch.options import MenuResult
from twitch.options import StreamAction
from twitch.options import format_option
from twitch.player import Player
from twitch.player import play_stream
from twitch.store import Store

if typing.TYPE_CHECKING:
    from collections.abc import Awaitable
    from collections.abc import Callable
    from collections.abc import Mapping

    from pyselector.interfaces import MenuInterface

    from twitch.client import Fetcher
    from twitch.datatypes import TwitchChannel
    from twitch.datatypes import TwitchContent
    from twitch.datatypes import TwitchData
    from twitch.datatypes import TwitchItem
    from twitch.datatypes import TwitchItems
    from twitch.models.streams import FollowedStream

log = logging.getLogger(__name__)

T = TypeVar('T')


class App:
    def __init__(
        self,
        fetcher: Fetcher,
        menu: MenuInterface,
        player_args: str,
        markup: bool,
        ansi: bool,
        dev: bool = False,
    ):
        self.fetch = fetcher
        self.menu = menu
        self.player_args = player_args
        self.markup = markup
        self.ansi = ansi
        self.dev = dev
        self.store = Store()
        self.cache = AsyncTTLCache()

    async def browse(self) -> int:
        options = {opt.action.value: opt for opt in BROWSE_OPTIONS}
        width = max((len(s.label) for s in options.values()), default=0)

        handlers: dict[BrowseAction, Callable[[], Awaitable[Any]]] = {
            BrowseAction.STREAMS: self.show_streams,
            BrowseAction.CHANNELS: self.show_channels,
            BrowseAction.CHANNELS_AND_STREAMS: self.show_streams_and_channels_back,
            BrowseAction.LOCAL_CHANNELS: self.show_local_channels,
            BrowseAction.TOP_STREAMS: self.show_top_streams,
            BrowseAction.TOP_GAMES: self.show_top_games,
            BrowseAction.QUERY_CHANNEL: self.show_by_channel_query,
            BrowseAction.QUERY_GAME: self.show_by_game_query,
            BrowseAction.ACCOUNT: self.show_account_actions,
        }
        preprocessor = functools.partial(
            format_option,
            padding=width,
            markup=self.markup,
            ansi=self.ansi,
        )

        while True:
            opt, keycode = self.select(
                items=options,
                preprocessor=preprocessor,
            )

            if opt is None:
                return keycode

            if opt.action == StreamAction.BACK:
                return 0

            handler = handlers.get(opt.action)
            if handler is not None:
                result = await handler()
                if result is not MenuNavigation.BACK:
                    return result

    async def show_streams_and_channels(self) -> MenuResult:
        items, mesg = await self.get_channels_and_streams()
        return await self.run(items, mesg)

    async def show_streams_and_channels_back(self) -> MenuResult:
        items, mesg = await self.get_channels_and_streams()
        return await self.run(items, mesg, on_escape=MenuNavigation.BACK)

    async def show_streams(self) -> MenuResult:
        streams, mesg = await self.get_streams()
        return await self.run(streams, mesg, on_escape=MenuNavigation.BACK)

    async def show_channels(self) -> MenuResult:
        channels, mesg = await self.get_channels()
        return await self.run(channels, mesg, on_escape=MenuNavigation.BACK)

    async def show_local_channels(self) -> MenuResult:
        channels, mesg = await self.get_local_channels()
        return await self.run(channels, mesg, on_escape=MenuNavigation.BACK)  # ty: ignore[invalid-argument-type]

    async def show_videos(self, item: TwitchItems) -> MenuResult:
        videos, mesg = await self.get_channel_videos(item=item)
        result = await self.show_and_play(items=videos, mesg=mesg)
        if result == ActionAborted(130):
            return MenuNavigation.BACK
        return result

    async def show_clips(self, *, item: TwitchChannel) -> MenuResult:
        clips, mesg = await self.get_channel_clips(item=item)
        result = await self.show_and_play(items=clips, mesg=mesg)
        if result == ActionAborted(130):
            return MenuNavigation.BACK
        return result

    async def show_and_play(self, items: Mapping[str, T], mesg: str = '') -> MenuResult:
        item, keycode = self.select(items=items, mesg=mesg)

        if keycode == UserCancel(1):
            return MenuNavigation.BACK

        # propagate other selection failures (e.g. ActionAborted).
        if item is None:
            return keycode

        # play selected item.
        if not hasattr(item, 'playable') or not item.playable:
            err = f"item='{item.name}' is not playable"  # ty: ignore[missing-attribute]
            raise ItemNotPlaylableError(err)

        return self.play(item.url)  # ty: ignore[missing-attribute]

    async def show_by_channel_query(self) -> MenuResult:
        query = self.take_input(mesg='Search <channels> by query', prompt='TwitchChannelSearch> ')

        if not query:
            log.warning('query search cancelled by user')
            return MenuNavigation.BACK

        data = await self.fetch.channels_by_query(
            query,
            live_only=False,
            markup=self.markup,
            ansi=self.ansi,
        )

        items = {c.id: c for c in data}

        mesg = f'> Showing ({len(items)}) <channels> by query: "{query}"'

        return await self.run(
            items,
            mesg,
            on_escape=MenuNavigation.BACK,
        )

    async def show_by_game_query(self) -> MenuResult:
        query = self.take_input(mesg='Search <games> or <categories>', prompt='TwitchGameSearch> ')
        if not query:
            log.warning('query search cancelled by user')
            return MenuNavigation.BACK

        data = await self.fetch.games_by_query(query, self.markup, self.ansi)
        games = {g.id: g for g in data}

        if not games:
            self.select(items={}, mesg=f'> No <games> or <categories> found with {query=}')
            log.debug('no games found for query=%r', query)
            return MenuNavigation.BACK

        menu_games = self.append_dev_opt(games)
        mesg = f'> Showing ({len(games)}) <games> or <categories>'

        while True:
            selected, _ = self.select(items=menu_games, mesg=mesg)
            if selected is None:
                return MenuNavigation.BACK

            if isinstance(selected, DevOption):
                Dev.run(selected.action, games)
                continue

            game_id = selected.id
            data = await self.cache.get_or_set(
                key=('streams-by-game-id', selected.id),
                loader=lambda game_id=game_id: self.fetch.streams_by_game_id(
                    game_id,
                    self.markup,
                    self.ansi,
                ),
                ttl=30,
            )

            streams = list(data)
            if not streams:
                self.select(items={}, mesg=f'> No <streams> found for <{selected.name}>')
                continue

            items = {s.id: s for s in streams}
            mesg = f'> Showing ({len(items)}) <streams> from <{selected.name}> game'

            result = await self.run(
                items=items,
                mesg=mesg,
                on_escape=MenuNavigation.BACK,
            )

            if result is MenuNavigation.BACK:
                continue

            return result

    async def show_top_streams(self) -> MenuResult:
        data = await self.cache.get_or_set(
            key=('top-streams', self.markup, self.ansi),
            loader=lambda: self.fetch.top_streams(self.markup, self.ansi),
            ttl=30,
        )

        streams = {s.name: s for s in data}
        mesg = f'> Showing ({len(streams)}) top streams'
        return await self.run(items=streams, mesg=mesg, on_escape=MenuNavigation.BACK)

    async def show_top_games(self) -> MenuResult:
        log.info('processing top games')

        categories = await self.cache.get_or_set(
            key=('top-games', self.markup, self.ansi),
            loader=lambda: self.fetch.top_games_with_streams(
                self.markup,
                self.ansi,
            ),
            ttl=300,
        )

        nviewers = sum(c.total_viewers() for c in categories.values())
        nchannels = sum(c.channels_live() for c in categories.values())

        mesg = f'> Showing {len(categories)} top categories '
        mesg += f'({nchannels} streams and {fmt.number(nviewers)} viewers)'
        menu_items = self.append_dev_opt(categories)

        while True:
            cat, _ = self.select(items=menu_items, mesg=mesg)
            if cat is None:
                return MenuNavigation.BACK

            if isinstance(cat, DevOption):
                Dev.run(cat.action, categories)
                return MenuNavigation.BACK

            mesg = f'> Showing ({len(cat.channels)}) streams from <{cat.name}> category'

            result = await self.run(items=cat.channels, mesg=mesg, on_escape=MenuNavigation.BACK)
            if result is MenuNavigation.BACK:
                continue

            return MenuNavigation.BACK

    async def show_info(self, **kwargs) -> MenuResult:
        item: TwitchContent | TwitchChannel = kwargs['item']

        if hasattr(item, 'title'):
            item.title = fmt.sanitize(item.title)  # ty: ignore[invalid-assignment, invalid-argument-type]

        item_dict = {key: value for key, value in asdict(item).items() if key not in EXCLUDED_FIELDS}
        formatted_item = fmt.stringify(item_dict, sep=SEPARATOR)
        if hasattr(item, 'url'):
            formatted_item.insert(0, f'{"url":<18}{SEPARATOR}\t{item.url:<30}')

        while True:
            selected, _ = self.menu.select(
                items=formatted_item,
                mesg=f'> item <{item.name}> information\n> Hit enter to copy',
            )

            if selected is None:
                return MenuNavigation.BACK

            selected = selected.split(SEPARATOR, maxsplit=1)[1].strip()
            clipboard.copy(selected)

    async def get_channels_and_streams(self) -> TwitchData:
        return await self.cache.get_or_set(
            key=('channels-and-streams', self.markup, self.ansi),
            loader=self._fetch_channels_and_streams,
            ttl=30,
        )

    async def _fetch_channels_and_streams(self) -> TwitchData:
        local = []
        with contextlib.suppress(json.JSONDecodeError):
            local = await self.store.load()
        data = await self.fetch.channels_and_streams(local, self.markup, self.ansi)
        if self.fetch.online == 0:
            return data, f'> No streams online found from {len(data)} channels'
        return data, f'> Showing ({self.fetch.online}) streams from {len(data)} channels'

    async def get_channel_clips(self, item: TwitchChannel) -> TwitchData:
        return await self.cache.get_or_set(
            key=('channel-clips', item.user_id),
            loader=lambda: self._fetch_channel_clips(item),
            ttl=300,
        )

    async def _fetch_channel_clips(self, item: TwitchChannel) -> TwitchData:
        log.info("processing user='%s' clips", item.name)
        clips = sorted(
            await self.fetch.clips(item.user_id, self.markup, self.ansi),
            key=lambda c: c.created_at,
            reverse=True,
        )
        data = {c.key: c for c in clips}
        if len(data) == 0:
            return data, f'> No clips found from <{item.name}> channel'
        return data, f'> Showing ({len(data)}) clips from <{item.name}> channel'

    async def get_channel_videos(self, item: TwitchItems) -> tuple[TwitchItems, str]:
        return await self.cache.get_or_set(
            key=('channel-videos', item.user_id),  # ty: ignore[missing-attribute]
            loader=lambda: self._fetch_channel_videos(item),
            ttl=300,
        )

    async def _fetch_channel_videos(self, item: TwitchItems) -> TwitchData:
        data = {v.key: v for v in await self.fetch.videos(item.user_id, self.markup, self.ansi)}  # ty: ignore[missing-attribute]
        if len(data) == 0:
            return data, f'> No videos found from <{item.name}> channel'  # ty: ignore[missing-attribute]
        return data, f'> Showing ({len(data)}) videos from <{item.name}> channel'  # ty: ignore[missing-attribute]

    async def get_streams(self) -> tuple[TwitchItems, str]:
        return await self.cache.get_or_set(
            key='followed-streams',
            loader=self._fetch_streams,
            ttl=30,
        )

    async def _fetch_streams(self) -> TwitchData:
        streams = await self.fetch.streams(markup=self.markup, ansi=self.ansi)
        d = {s.user_name: s for s in streams}
        if len(d) == 0:
            return d, '> No streams online found'
        d = dict(sorted(d.items(), key=lambda kv: kv[1].user_name.casefold()))
        return d, f'> Showing ({len(d)}) streams'

    async def get_channels(self) -> tuple[TwitchItems, str]:
        return await self.cache.get_or_set(
            key='followed-channels',
            loader=self._fetch_channels,
            ttl=300,
        )

    async def _fetch_channels(self) -> TwitchData:
        channels = await self.fetch.channels(markup=self.markup, ansi=self.ansi)
        d = {c.broadcaster_name: c for c in channels}
        if len(d) == 0:
            return d, '> No channels found'
        d = dict(sorted(d.items(), key=lambda kv: kv[1].broadcaster_name.casefold()))
        return d, f'> Showing ({len(d)}) channels'

    async def get_local_channels(self) -> tuple[Mapping[str, LocalFollowed], str]:
        local = await self.store.load()
        data = await self.fetch.local_channels(local, self.markup, self.ansi)

        d = {s.broadcaster_name: s for s in data}
        if len(d) == 0:
            return d, '> No local channels found'
        d = await self.fetch.update_local_followed(d)
        return d, f'> Showing ({len(d)}) local channels'

    def take_input(self, mesg: str = '', prompt: str = 'Query>') -> str:
        user_input = self.menu.input(prompt=prompt, mesg=mesg)
        if not user_input:
            return ''
        return user_input.strip()

    def select(
        self,
        items: Mapping[str, T],
        mesg: str = '',
        preprocessor: Callable[[T], str] = str,
    ) -> tuple[T | None, int]:
        if not items:
            self.menu.select(items=['err: no items'], mesg=mesg, markup=False)
            return None, ActionAborted(130)

        item, keycode = self.menu.select(
            items=list(items.values()),
            mesg=mesg,
            markup=self.markup,
            ansi=self.ansi,
            preprocessor=preprocessor,
        )

        return item, keycode

    def play(self, url: str) -> MenuResult:
        play_stream(url, Player.MPV, extra_args=self.player_args)
        return MenuNavigation.BACK

    async def open_chat(self, item: FollowedStream) -> MenuResult:
        if not item.live:
            err = f'item {item.name!s} must be online'
            raise ChannelOfflineError(err)
        log.debug(f'opening chat for {item.name}')
        webbrowser.open_new_tab(item.chat)
        return MenuNavigation.BACK

    async def open_channel(self, item: TwitchChannel) -> MenuResult:
        webbrowser.open_new_tab(item.url)  # ty: ignore[missing-union-attribute]
        return MenuNavigation.BACK

    async def run(self, items: TwitchItems, mesg: str, *, on_escape: MenuNavigation | None = None) -> MenuResult:
        menu_items = self.append_dev_opt(items)

        while True:
            # first level: streams and channels
            selected, keycode = self.select(items=menu_items, mesg=mesg)

            if isinstance(selected, DevOption):
                Dev.run(selected.action, items)
                return MenuNavigation.BACK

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
        # second level: item actions
        submenus = {
            StreamAction.CLIPS: self.show_clips,
            StreamAction.VIDEOS: self.show_videos,
            StreamAction.INFO: self.show_info,
            StreamAction.OPEN: self.open_channel,
            StreamAction.CHAT: self.open_chat,
            StreamAction.SAVE: self.local_save,
            StreamAction.DEL: self.local_remove,
        }

        if self.dev:
            submenus[StreamAction.PRINT] = self._print_item

        preprocessor = functools.partial(
            format_option,
            markup=self.markup,
            ansi=self.ansi,
        )

        while True:
            opt, _ = self.select(
                items=await self.get_actions_opts(item),
                mesg=f'> item <{item.name}> actions',
                preprocessor=preprocessor,
            )

            if opt is None or opt.action == StreamAction.BACK:
                return MenuNavigation.BACK

            if opt.action == StreamAction.QUIT:
                return UserCancel(1)

            if opt.action == StreamAction.PLAY:
                return self.play(item.url)

            if handler := submenus.get(opt.action):
                result = await handler(item=item)
                if result is not MenuNavigation.BACK:
                    return result

    async def get_actions_opts(self, item: TwitchItem) -> dict[str, MenuOption]:
        ids = []
        with contextlib.suppress(json.JSONDecodeError):
            ids = [i['broadcaster_id'] for i in await self.store.load()]
        is_local = item.user_id in ids

        hidden = {StreamAction.DEL, StreamAction.SAVE, StreamAction.PRINT}
        if self.dev:
            hidden.remove(StreamAction.PRINT)

        if is_local:
            hidden.remove(StreamAction.DEL)
        elif item.playable:
            hidden.remove(StreamAction.SAVE)

        if not item.playable:
            hidden.update({StreamAction.PLAY, StreamAction.CHAT})

        return {opt.action.value: opt for opt in STREAM_OPTIONS if opt.action not in hidden}

    async def local_save(self, item: TwitchItem) -> MenuResult:
        c = await self.fetch.get_channel_info(item.user_id, self.markup, self.ansi)
        if not c:
            log.warning(f'local_save: channel info not found. id={item.user_id} name={item.name}')
            return MenuNavigation.BACK

        await self.store.add(
            LocalFollowed(
                broadcaster_id=c.broadcaster_id,
                broadcaster_login=c.broadcaster_login,
                broadcaster_name=c.broadcaster_name,
                added_at=datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
            )
        )

        self.cache.invalidate(('channels-and-streams', self.markup, self.ansi))

        return MenuNavigation.BACK

    async def local_remove(self, item: TwitchItem) -> MenuResult:
        await self.store.remove(int(item.user_id))
        self.cache.invalidate(('channels-and-streams', self.markup, self.ansi))
        return MenuNavigation.BACK

    async def _print_item(self, item: TwitchItem) -> MenuResult:
        print(json.dumps(asdict(item), indent=2, sort_keys=True, ensure_ascii=False))
        return MenuNavigation.BACK

    def refresh(self) -> None:
        self.cache.clear()

    def append_dev_opt(self, data: Mapping[str, T]) -> dict[str, T | DevOption]:
        items: dict[str, T | DevOption] = {}

        if self.dev:
            items.update(Dev(self.markup, self.ansi))

        items.update(data)
        return items

    @property
    async def is_authenticated(self) -> bool:
        return self.fetch.api.credentials is not None

    async def show_account_actions(self) -> MenuResult:
        options = {opt.action.value: opt for opt in ACCOUNT_OPTIONS}
        width = max((len(s.label) for s in options.values()), default=0)

        preprocessor = functools.partial(
            format_option,
            padding=width,
            markup=self.markup,
            ansi=self.ansi,
        )

        if await self.is_authenticated:
            options.pop(AccountAction.CONNECT)
        else:
            options.pop(AccountAction.DISCONNECT)

        while True:
            opt, keycode = self.select(
                items=options,
                mesg='Twitch account',
                preprocessor=preprocessor,
            )

            if opt is None:
                return keycode

            match opt.action:
                case AccountAction.CONNECT:
                    return await auth.login()
                case AccountAction.SHOW:
                    return await auth.show_account_info()
                case AccountAction.DISCONNECT:
                    if confirm('Disconnect your Twitch account?', default=False):
                        return await auth.logout()
                    return 1
                case AccountAction.BACK:
                    return MenuNavigation.BACK


def confirm(question: str, default: bool = False) -> bool:
    """Ask a yes/no question. Enter picks the default."""
    hint = '[Y/n]' if default else '[y/N]'
    attempts = 3

    while True:
        if attempts == 0:
            return False

        try:
            answer = input(f'{question} {hint} ').strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False

        if not answer:
            return default
        if answer in ('y', 'yes'):
            return True
        if answer in ('n', 'no'):
            return False

        print("Please answer 'y' or 'n'")
        attempts -= 1
