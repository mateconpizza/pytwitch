from __future__ import annotations

import contextlib
import json
import logging
from datetime import UTC
from datetime import datetime
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch.cache import AsyncTTLCache
from twitch.decorator import fake_delay
from twitch.decorator import spinner
from twitch.models.local import LocalFollowed
from twitch.store import Store

if TYPE_CHECKING:
    from twitch.client import Fetcher

log = logging.getLogger(__name__)

T = TypeVar('T')


class Content:
    """Data access and caching"""

    def __init__(self, fetcher: Fetcher, markup: bool, ansi: bool) -> None:
        self.fetch = fetcher
        self.markup = markup
        self.ansi = ansi
        self.store = Store()
        self.cache = AsyncTTLCache()

    async def _cached(self, key, loader, ttl: int):
        return await self.cache.get_or_set(
            key=key,
            loader=loader,
            ttl=ttl,
        )

    async def _local_entries(self) -> list:
        with contextlib.suppress(json.JSONDecodeError):
            return await self.store.load()
        return []

    # followed

    async def streams(self):
        return await self._cached('followed-streams', self._load_streams, 30)

    async def _load_streams(self):
        streams = await self.fetch.streams(markup=self.markup, ansi=self.ansi)
        items = {s.user_name: s for s in sorted(streams, key=lambda s: s.user_name.casefold())}
        if not items:
            return items, '> No streams online found'
        return items, f'> Showing ({len(items)}) streams'

    async def channels(self):
        return await self._cached('followed-channels', self._load_channels, 300)

    async def _load_channels(self):
        channels = await self.fetch.channels(markup=self.markup, ansi=self.ansi)
        ordered = sorted(channels, key=lambda c: c.broadcaster_name.casefold())
        items = {c.broadcaster_name: c for c in ordered}
        if not items:
            return items, '> No channels found'
        return items, f'> Showing ({len(items)}) channels'

    async def channels_and_streams(self):
        key = ('channels-and-streams', self.markup, self.ansi)
        return await self._cached(key, self._load_channels_and_streams, 30)

    async def _load_channels_and_streams(self):
        local = await self._local_entries()
        data = await self.fetch.channels_and_streams(local, self.markup, self.ansi)
        if self.fetch.online == 0:
            return data, f'> No streams online found from {len(data)} channels'
        return data, f'> Showing ({self.fetch.online}) streams from {len(data)} channels'

    # per channel

    async def clips(self, item):
        return await self._cached(('channel-clips', item.user_id), lambda: self._load_clips(item), 300)

    async def _load_clips(self, item):
        log.info("processing user='%s' clips", item.name)
        clips = await self.fetch.clips(item.user_id, self.markup, self.ansi)
        items = {c.key: c for c in sorted(clips, key=lambda c: c.created_at, reverse=True)}
        if not items:
            return items, f'> No clips found from <{item.name}> channel'
        return items, f'> Showing ({len(items)}) clips from <{item.name}> channel'

    async def videos(self, item):
        return await self._cached(('channel-videos', item.user_id), lambda: self._load_videos(item), 300)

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
            30,
        )

    async def top_games(self):
        return await self._cached(
            ('top-games', self.markup, self.ansi),
            lambda: self.fetch.top_games_with_streams(self.markup, self.ansi),
            300,
        )

    async def search_channels(self, query: str):
        return await self.fetch.channels_by_query(query, live_only=False, markup=self.markup, ansi=self.ansi)

    async def search_games(self, query: str):
        return await self.fetch.games_by_query(query, self.markup, self.ansi)

    async def streams_by_game(self, game_id):
        return await self._cached(
            ('streams-by-game-id', game_id),
            lambda: self.fetch.streams_by_game_id(game_id, self.markup, self.ansi),
            30,
        )

    # local channels

    @spinner('Loading local channels...')
    @fake_delay(2.0)
    async def local_channels(self):
        local = await self.store.load()
        data = await self.fetch.local_channels(local, self.markup, self.ansi)
        items = {s.broadcaster_name: s for s in data}
        if not items:
            return items, '> No local channels found'
        items = await self.fetch.update_local_followed(items)
        return items, f'> Showing ({len(items)}) local channels'

    async def is_local(self, user_id) -> bool:
        return user_id in [i['broadcaster_id'] for i in await self._local_entries()]

    async def save_local(self, item) -> None:
        c = await self.fetch.get_channel_info(item.user_id, self.markup, self.ansi)
        if not c:
            log.warning(f'save_local: channel info not found. id={item.user_id} name={item.name}')
            return

        added_at = datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')
        await self.store.add(
            LocalFollowed(
                broadcaster_id=c.broadcaster_id,
                broadcaster_login=c.broadcaster_login,
                broadcaster_name=c.broadcaster_name,
                added_at=added_at,
            )
        )
        self._invalidate_merged()

    async def remove_local(self, item) -> None:
        await self.store.remove(int(item.user_id))
        self._invalidate_merged()

    def _invalidate_merged(self) -> None:
        self.cache.invalidate(('channels-and-streams', self.markup, self.ansi))
