# fetcher.py

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING
from typing import Any
from typing import Protocol

from twitch import sort
from twitch.decorator import astimeit
from twitch.decorator import fake_delay
from twitch.decorator import logme
from twitch.decorator import spinner
from twitch.models import channels
from twitch.models import local
from twitch.models.category import Category
from twitch.models.category import Game
from twitch.models.content import FollowedContentClip
from twitch.models.content import FollowedContentVideo
from twitch.models.streams import FollowedStream

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Iterator
    from collections.abc import Mapping

    from twitch.api import TwitchApi
    from twitch.menu.opts import Render

logger = logging.getLogger(__name__)


class Item(Protocol):
    name: str
    live: bool
    game_name: str


async def create_categories(streams_data: list[list[dict[str, Any]]], r: Render) -> dict[str, Category]:
    categories: dict[str, Category] = {}
    for cat_data in streams_data:
        if len(cat_data) == 0:
            continue
        cat_name = cat_data[0]['game_name']
        cat_id = cat_data[0]['game_id']
        streams = (FollowedStream(**c, render=r) for c in cat_data)
        all_streams = {s.name: s for s in streams}
        category = Category(id=cat_id, name=cat_name, channels=all_streams, render=r)
        viewers = category.total_viewers_fmt()
        logger.info(f"game '{cat_name}' has {category.channels_live()} streams with {viewers} viewers")
        categories[cat_name] = category
    return dict(sort.by(categories, sort.by_category_viewers))


@logme('merging channels offline and streams')
def merge_data(chan: Mapping[str, Item], streams: Mapping[str, Item]) -> Mapping[str, Item]:
    """Merge followed channels with the list of currently live channels."""
    return {**streams, **{k: v for k, v in chan.items() if k not in streams}}


class Fetcher:
    def __init__(self, api: TwitchApi) -> None:
        self.api = api
        self.online: int = 0

    async def close(self) -> None:
        return await self.api.close()

    @astimeit
    @spinner('Fetching streams and channels...')
    @fake_delay(1.0)
    async def channels_and_streams(self, data: dict[str, local.LocalFollowedChannel], r: Render) -> Mapping[str, Item]:
        cdata, sdata = await asyncio.gather(
            self.api.channels.all(),
            self.api.channels.streams(),
        )

        streams = {s['user_name']: FollowedStream(**s, render=r, followed=True) for s in sdata if 'type' in s}
        self.online = len(streams)

        followed_channels = {
            c['broadcaster_name']: channels.ChannelInfo(**c, render=r) for c in cdata if 'type' not in c
        }

        local_channels = {channel.name: channel for channel in data.values()}
        self.online += sum(1 for channel in local_channels.values() if channel.live)

        chann = merge_data(followed_channels, local_channels)
        items = merge_data(chann, streams)
        return sort.by(items, key=sort.combine(sort.by_live, sort.by_most('viewer_count')))

    @astimeit
    @spinner('Fetching streams...')
    @fake_delay(0.7)
    async def streams_followed(self, r: Render) -> Iterable[FollowedStream]:
        return (FollowedStream(**item, render=r, followed=True) for item in await self.api.channels.streams())

    @astimeit
    @spinner('Fetching channels...')
    @fake_delay(0.7)
    async def channels_followed(self) -> Iterable[channels.FollowedChannel]:
        return (channels.FollowedChannel(**item) for item in await self.api.channels.all())

    @astimeit
    @spinner('Fetching videos...')
    @fake_delay(0.7)
    async def videos(self, user_id: str, r: Render) -> Iterable[FollowedContentVideo]:
        data = await self.api.content.get_user_videos(user_id=user_id)
        return (FollowedContentVideo(**video, render=r) for video in data)

    @astimeit
    @spinner('Fetching clips...')
    @fake_delay(0.7)
    async def clips(self, user_id: str, r: Render) -> Iterable[FollowedContentClip]:
        data = await self.api.content.get_user_clips(user_id=user_id)
        return (FollowedContentClip(**clip, render=r) for clip in data)

    @astimeit
    @spinner('Fetching game clips...')
    @fake_delay(0.7)
    async def game_clips(self, game_id: str, r: Render) -> Iterable[FollowedContentClip]:
        data = await self.api.content.get_game_clips(game_id=game_id)
        return (FollowedContentClip(**clip, render=r) for clip in data)

    @astimeit
    @spinner('Fetching game videos...')
    @fake_delay(0.7)
    async def game_videos(self, game_id: str, r: Render) -> Iterable[FollowedContentVideo]:
        data = await self.api.content.get_game_videos(game_id=game_id)
        return (FollowedContentVideo(**clip, render=r) for clip in data)

    @astimeit
    @spinner('Fetching streams...')
    @fake_delay(0.7)
    async def streams_by_game_id(self, game_id: str, r: Render) -> list[FollowedStream]:
        logger.debug('getting streams by game_id: %s', game_id)
        data = await self.api.content.get_streams_by_game_id(int(game_id))
        return [FollowedStream(**item, render=r) for item in data]

    @astimeit
    @spinner('Fetching games by query...')
    @fake_delay(0.7)
    async def games_by_query(self, query: str, r: Render) -> list[Game]:
        data = await self.api.content.search_categories(query)
        return [Game(**item, render=r) for item in data]

    @fake_delay(0.5)
    async def game_by_id(self, game_id: str, r: Render) -> Game | None:
        data = await self.api.content.get_games_info([game_id])
        if not data:
            return None
        return Game(**data[0], render=r)

    @astimeit
    @spinner('Fetching channels by query...')
    @fake_delay(0.5)
    async def channels_by_query(self, query: str, r: Render, live_only: bool = True) -> list[channels.Channel]:
        data = await self.api.content.search_channels(query, live_only=live_only)
        return [channels.Channel(**item, render=r) for item in data if item['game_name']]

    @astimeit
    @spinner('Fetching top streams...')
    @fake_delay(0.5)
    async def top_streams(self, r: Render) -> list[FollowedStream]:
        data = await self.api.content.get_top_streams()
        return [FollowedStream(**s, render=r) for s in data]

    @astimeit
    async def top_games(self, items_max: int, r: Render) -> Iterator[Game]:
        data = await self.api.content.get_top_games(items_max)
        return (Game(**g, render=r) for g in data)

    @astimeit
    @spinner('Fetching top games and streams...')
    @fake_delay(0.5)
    async def top_games_with_streams(self, r: Render) -> Mapping[str, Category]:
        max_games, max_streams = (30, 35)
        top_games = await self.top_games(max_games, r)
        games_streams_data = await self._top_games_streams_data(top_games, max_games, max_streams)
        return await create_categories(games_streams_data, r)

    @astimeit
    @spinner('Fetching live streams...')
    @fake_delay(0.5)
    async def local_games_with_streams(self, games: Iterator[Game], r: Render) -> Mapping[str, Category]:
        max_games, max_streams = (30, 35)
        games_streams_data = await self._top_games_streams_data(games, max_games, max_streams)
        return await create_categories(games_streams_data, r)

    @astimeit
    async def _top_games_streams_data(
        self, top_games: Iterator[Game], max_games: int, max_streams: int
    ) -> list[list[dict[str, Any]]]:
        task: list[asyncio.Task] = []
        create = asyncio.create_task
        for game in top_games:
            if len(task) == max_games:
                break
            task.append(create(self.api.content.get_streams_by_game_id(int(game.id), max_items=max_streams)))
        return await asyncio.gather(*task)

    @astimeit
    @spinner('Fetching upcoming events...')
    @fake_delay(0.5)
    async def _upcoming_events(self) -> dict[str, channels.ChannelSchedule] | None:
        broadcaster_ids = await self.api.channels.ids()
        if len(broadcaster_ids) == 0:
            return None
        data = await self.api.channels.schedules(broadcaster_ids, days=7)
        return {k: channels.ChannelSchedule(**v) for k, v in data.items()}

    @astimeit
    @spinner('Fetching channel info...')
    @fake_delay(0.5)
    async def get_channel_info(self, user_id: int, r: Render) -> channels.FollowedChannelInfo | None:
        data = await self.api.channels.get_info(user_id=user_id)
        if len(data) == 0:
            return None
        return channels.FollowedChannelInfo(**data[0], render=r)

    @astimeit
    @fake_delay(0.5)
    async def get_stream_by_id(self, user_id: str, r: Render) -> FollowedStream | None:
        data = await self.api.channels.streams_by_ids([user_id])
        if len(data) == 0:
            return None
        return FollowedStream(**data[0], render=r)

    @astimeit
    async def update_local_followed(
        self, items: Mapping[str, local.LocalFollowedChannel], r: Render
    ) -> Mapping[str, local.LocalFollowedChannel | FollowedStream]:
        """Refresh live stream state for local followed channels, sorting live first by name."""
        if not items:
            return {}

        broadcaster_ids = list(dict.fromkeys(item.broadcaster_id for item in items.values()))
        streams = await self.api.channels.streams_by_ids(broadcaster_ids)
        live_streams = {stream['user_id']: stream for stream in streams if stream.get('type') == 'live'}
        updated: dict[str, local.LocalFollowedChannel | local.LocalStreamFollowed] = {}

        for key, channel in items.items():
            stream = live_streams.get(channel.broadcaster_id)

            if stream is None:
                updated[key] = channel
                continue

            updated[key] = local.LocalStreamFollowed(
                **stream,
                local=True,
            ).with_render(render=r)

        return sort.by(
            updated,
            sort.combine(
                sort.by_live,
                sort.by_name,
            ),
        )
