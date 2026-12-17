from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch.app.local import Local
from twitch.cache import TTL_LONG
from twitch.cache import TTL_LONGER
from twitch.cache import TTL_SHORT
from twitch.cache import AsyncTTLCache

if TYPE_CHECKING:
    from collections.abc import Mapping

    from twitch.client import Fetcher
    from twitch.models.category import Category
    from twitch.models.category import Game
    from twitch.models.local import LocalGameFollowed

log = logging.getLogger(__name__)

T = TypeVar('T')


class Content:
    """Data access and caching"""

    def __init__(self, fetcher: Fetcher, markup: bool, ansi: bool) -> None:
        self.fetch = fetcher
        self.markup = markup
        self.ansi = ansi
        self.cache = AsyncTTLCache()
        self.local = Local(self.fetch, self.cache, markup, ansi)

    async def _cached(self, key, loader, ttl: int):
        return await self.cache.get_or_set(
            key=key,
            loader=loader,
            ttl=ttl,
        )

    # followed

    async def streams(self):
        return await self._cached(
            'followed-streams',
            self._load_streams,
            TTL_SHORT,
        )

    async def _load_streams(self):
        streams = await self.fetch.streams(markup=self.markup, ansi=self.ansi)
        items = {s.user_name: s for s in sorted(streams, key=lambda s: s.user_name.casefold())}
        if not items:
            return items, '> No streams online found'
        return items, f'> Showing ({len(items)}) streams'

    async def channels(self):
        return await self._cached(
            'followed-channels',
            self._load_channels,
            TTL_LONG,
        )

    async def is_followed(self, user_id) -> bool:
        channels, _ = await self.channels()
        return str(user_id) in {str(c.broadcaster_id) for c in channels.values()}

    async def _load_channels(self):
        channels = await self.fetch.channels(markup=self.markup, ansi=self.ansi)
        ordered = sorted(channels, key=lambda c: c.broadcaster_name.casefold())
        items = {c.broadcaster_name: c for c in ordered}
        if not items:
            return items, '> No channels found'
        return items, f'> Showing ({len(items)}) channels'

    async def channels_and_streams(self):
        return await self._cached(
            self.local.channels.register_key('channels-and-streams'),
            self._load_channels_and_streams,
            TTL_SHORT,
        )

    async def _load_channels_and_streams(self):
        local, _ = await self.local.channels.process(self.markup, self.ansi)
        data = await self.fetch.channels_and_streams(local, self.markup, self.ansi)
        if self.fetch.online == 0:
            return data, f'> No streams online found from {len(data)} channels'
        return data, f'> Showing ({self.fetch.online}) streams from {len(data)} channels'

    # per channel

    async def clips(self, item):
        return await self._cached(
            ('channel-clips', item.user_id),
            lambda: self._load_clips(item),
            TTL_LONG,
        )

    async def _load_clips(self, item):
        log.info("processing user='%s' clips", item.name)
        clips = await self.fetch.clips(item.user_id, self.markup, self.ansi)
        items = {c.key: c for c in sorted(clips, key=lambda c: c.created_at, reverse=True)}
        if not items:
            return items, f'> No clips found from <{item.name}> channel'
        return items, f'> Showing ({len(items)}) clips from <{item.name}> channel'

    async def videos(self, item):
        return await self._cached(
            ('channel-videos', item.user_id),
            lambda: self._load_videos(item),
            TTL_LONG,
        )

    async def _load_videos(self, item):
        videos = await self.fetch.videos(item.user_id, self.markup, self.ansi)
        items = {v.key: v for v in videos}
        if not items:
            return items, f'> No videos found from <{item.name}> channel'
        return items, f'> Showing ({len(items)}) videos from <{item.name}> channel'

    # discovery

    async def top_streams(self):
        return await self._cached(
            ('top-streams', self.markup, self.ansi),
            lambda: self.fetch.top_streams(self.markup, self.ansi),
            TTL_SHORT,
        )

    async def top_games(self):
        return await self._cached(
            ('top-games', self.markup, self.ansi),
            lambda: self.fetch.top_games_with_streams(self.markup, self.ansi),
            TTL_LONG,
        )

    async def search_channels(self, query: str):
        return await self._cached(
            ('channel-search-query', query),
            lambda: self.fetch.channels_by_query(query, live_only=False, markup=self.markup, ansi=self.ansi),
            TTL_LONG,
        )

    async def search_games(self, query: str):
        return await self._cached(
            ('game-search-query', query),
            lambda: self.fetch.games_by_query(query, self.markup, self.ansi),
            TTL_LONG,
        )

    async def streams_by_game(self, game_id):
        return await self._cached(
            ('streams-by-game-id', game_id),
            lambda: self.fetch.streams_by_game_id(game_id, self.markup, self.ansi),
            TTL_SHORT,
        )

    async def local_channels(self):
        return await self._cached(
            self.local.channels.cache_key,
            lambda: self.local.channels.process(self.markup, self.ansi),
            TTL_LONG,
        )

    async def _load_local_channels(self):
        return await self.fetch.local_channels()

    async def local_games(self, games: dict[str, LocalGameFollowed | Game]):
        return await self._cached(
            self.local.games.cache_key,
            lambda: self._load_local_games(games),
            TTL_LONGER,
        )

    async def _load_local_games(self, games: dict[str, LocalGameFollowed | Game]) -> Mapping[str, Category]:
        return await self.fetch.local_games_with_streams(games=games.values(), markup=self.markup, ansi=self.ansi)
