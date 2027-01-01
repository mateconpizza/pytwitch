from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING
from typing import TypeVar

from twitch import sort
from twitch.app.local import Local
from twitch.cache import TTL_LONG
from twitch.cache import TTL_LONGER
from twitch.cache import TTL_SHORT
from twitch.cache import AsyncTTLCache
from twitch.models import channels
from twitch.models.category import Category

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable
    from collections.abc import Mapping

    from twitch.client import Fetcher
    from twitch.datatypes import TwitchData
    from twitch.menu.opts import Render
    from twitch.models.category import Game
    from twitch.models.local import LocalGameFollowed
    from twitch.models.streams import FollowedStream

log = logging.getLogger(__name__)

T = TypeVar('T')


async def _const(value):
    return value


class Content:
    """Data access and caching"""

    def __init__(self, fetcher: Fetcher, render: Render) -> None:
        self.fetch = fetcher
        self.render = render
        self.cache = AsyncTTLCache()
        self.local = Local(self.fetch, self.cache, render)

    async def close(self) -> None:
        return await self.fetch.api.close()

    async def _cached(self, key, loader, ttl: int):
        return await self.cache.get_or_set(
            key=key,
            loader=loader,
            ttl=ttl,
        )

    # followed

    async def streams(self):
        return await self._cached('followed-streams', self._load_streams, TTL_SHORT)

    async def _load_streams(self):
        streams = await self.fetch.streams_followed(self.render)
        items = {s.user_name: s for s in streams}
        if not items:
            return items, '> No streams online found'
        return items, f'> Showing ({len(items)}) streams'

    async def followed_channels(self):
        return await self._cached('followed-channels', self._load_channels, TTL_LONG)

    async def channel_by_id(self, channel_id: str) -> channels.FollowedChannelInfo | None:
        return await self._cached(
            f'channel-{channel_id}', lambda: self.fetch.get_channel_info(channel_id, self.render), TTL_LONGER
        )

    async def get_stream_by_id(self, user_id: str) -> FollowedStream | None:
        return await self.fetch.get_stream_by_id(user_id, self.render)

    async def game(self, game_id: str) -> Game | None:
        return await self._cached(('game', game_id), lambda: self.fetch.game_by_id(game_id, self.render), TTL_LONGER)

    async def game_streams(self, game_id: str) -> dict[str, FollowedStream]:
        return await self._cached(('game-streams', game_id), lambda: self._load_game_streams(game_id), TTL_SHORT)

    async def _load_game_streams(self, game_id: str) -> dict[str, FollowedStream]:
        streams = await self.fetch.streams_by_game_id(game_id, self.render)
        return {s.name: s for s in streams}

    async def is_followed(self, user_id) -> bool:
        followed_channels, _ = await self.followed_channels()
        return str(user_id) in {str(c.broadcaster_id) for c in followed_channels.values()}

    async def _load_channels(self) -> TwitchData:
        items = {c.broadcaster_name: c for c in await self.fetch.channels_followed()}
        if not items:
            return items, '> No channels found'
        return sort.by(items, key=sort.by_name), f'> Showing ({len(items)}) channels'

    async def channels_and_streams(self):
        return await self._cached(
            self.local.channels.register_key('channels-and-streams'), self._load_channels_and_streams, TTL_SHORT
        )

    async def _load_channels_and_streams(self):
        local, _ = await self.local.channels.process()
        data = await self.fetch.channels_and_streams(local, self.render)
        if self.fetch.online == 0:
            return data, f'> No streams online found from {len(data)} channels'
        return data, f'> Showing ({self.fetch.online}) streams from {len(data)} channels'

    # per channel

    async def clips(self, item):
        return await self._cached(('channel-clips', item.user_id), lambda: self._load_clips(item), TTL_LONGER)

    async def _load_clips(self, item):
        log.info("processing user='%s' clips", item.name)
        clips = await self.fetch.clips(item.user_id, self.render)
        items = sort.by({c.key: c for c in clips}, sort.by_newest('created_at'))
        if not items:
            return items, f'> No clips found from <{item.name}> channel'
        return items, f'> Showing ({len(items)}) clips from <{item.name}> channel'

    async def game_clips(self, game_id: str):
        return await self._cached(('game-clips', game_id), lambda: self._load_game_clips(game_id), TTL_LONGER)

    async def _load_game_clips(self, game_id: str):
        clips = await self.fetch.game_clips(game_id, self.render)
        items = sort.by({c.key: c for c in clips}, sort.by_newest('created_at'))
        if not items:
            return items, '> No clips found'
        return items, f'> Showing ({len(items)}) clips'

    async def game_videos(self, game_id: str):
        return await self._cached(('game-videos', game_id), lambda: self._load_game_videos(game_id), TTL_LONG)

    async def _load_game_videos(self, game_id: str):
        clips = await self.fetch.game_videos(game_id, self.render)
        items = sort.by({c.key: c for c in clips}, sort.by_newest('created_at'))
        if not items:
            return items, '> No videos found'
        return items, f'> Showing ({len(items)}) videos'

    async def videos(self, item):
        return await self._cached(('channel-videos', item.user_id), lambda: self._load_videos(item), TTL_LONG)

    async def _load_videos(self, item):
        videos = await self.fetch.videos(item.user_id, self.render)
        items = {v.key: v for v in videos}
        if not items:
            return items, f'> No videos found from <{item.name}> channel'
        return items, f'> Showing ({len(items)}) videos from <{item.name}> channel'

    # discovery

    async def top_streams(self):
        return await self._cached(('top-streams', self.render), lambda: self.fetch.top_streams(self.render), TTL_SHORT)

    async def top_games(self) -> Mapping[str, Category]:
        categories = await self._cached(
            ('top-games', self.render), lambda: self.fetch.top_games_with_streams(self.render), TTL_LONGER
        )
        for cat in categories.values():
            await self._cached(('game-streams', cat.id), lambda ch=cat.channels: _const(ch), TTL_SHORT)
        return categories

    async def search_channels(self, query: str):
        return await self._cached(
            ('channel-search-query', query),
            lambda: self.fetch.channels_by_query(query, self.render, live_only=False),
            TTL_LONG,
        )

    async def search_games(self, query: str):
        return await self._cached(
            ('game-search-query', query), lambda: self.fetch.games_by_query(query, self.render), TTL_LONG
        )

    async def local_channels(self):
        return await self._cached(self.local.channels.cache_key, self.local.channels.process, TTL_LONG)

    async def local_games(self):
        return await self._cached(self.local.games.cache_key, self.local.games.process, TTL_LONG)

    async def local_games_with_streams(self, games: Mapping[str, LocalGameFollowed | Game]) -> dict[str, Category]:
        """Followed games that are live, most viewers first."""
        sem = asyncio.Semaphore(5)

        async def load(game):
            async with sem:
                return game, await self.game_streams(game.id)

        results = await asyncio.gather(*(load(g) for g in games.values()))
        categories = {
            g.name: Category(id=g.id, name=g.name, channels=streams, render=self.render)
            for g, streams in results
            if streams  # skip games with nobody live
        }
        return sort.by(categories, key=sort.by_category_viewers)

    def _schedule_events(
        self,
        chans: Iterable[channels.ChannelSchedule],
        *,
        key: Callable[[channels.ChannelSchedule, channels.Segment], str],
    ) -> dict[str, channels.Segment]:
        pairs = [(channel, segment) for channel in chans for segment in channel.segments or []]

        if not pairs:
            return {}

        width = max(len(channel.broadcaster_name) for channel, _ in pairs)

        events = {}

        for channel, segment in sorted(pairs, key=lambda pair: pair[1].start_time):
            segment.broadcaster_name = channel.broadcaster_name
            segment.name_width = width
            segment.render = self.render
            events[key(channel, segment)] = segment

        return events

    async def upcoming_event(self, user_id: str):
        data = await self._load_upcoming_event(user_id)

        if not data or not data.get('segments'):
            return {}, '> No upcoming event found'

        channel = channels.ChannelSchedule(
            broadcaster_id=data['broadcaster_id'],
            broadcaster_login=data['broadcaster_login'],
            broadcaster_name=data['broadcaster_name'],
            segments=[channels.Segment(**segment, render=self.render) for segment in data['segments']],
        )

        events = self._schedule_events(
            [channel],
            key=lambda _channel, segment: segment.title,
        )

        return events, f'<{channel.broadcaster_name}> upcoming events'

    async def _load_upcoming_event(self, user_id: str, days: int = 30):
        return await self._cached(
            ('upcoming-event', user_id),
            lambda: self.fetch.api.channels.schedule(
                broadcaster_id=user_id,
                days=days,
            ),
            TTL_LONGER,
        )

    async def all_upcoming_events(self):
        chans = await self._load_all_upcoming_events()

        events = self._schedule_events(
            chans.values() if chans else [],
            key=lambda channel, segment: f'{channel.broadcaster_id}:{segment.id}',
        )

        if not events:
            return {}, '> No upcoming events found'

        return events, f'> Upcoming streams ({len(events)})'

    async def _load_all_upcoming_events(self) -> Mapping[str, channels.ChannelSchedule]:
        return await self._cached('all-upcoming-events', self.fetch._upcoming_events, TTL_LONGER)
