# fetcher.py

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING
from typing import Any
from typing import Protocol

from twitch.decorator import astimeit
from twitch.decorator import fake_delay
from twitch.decorator import logme
from twitch.decorator import spinner
from twitch.models.category import Category
from twitch.models.category import Game
from twitch.models.channels import Channel
from twitch.models.channels import ChannelInfo
from twitch.models.channels import FollowedChannel
from twitch.models.channels import FollowedChannelInfo
from twitch.models.content import FollowedContentClip
from twitch.models.content import FollowedContentVideo
from twitch.models.local import LocalFollowedChannel
from twitch.models.local import LocalGameFollowed
from twitch.models.local import LocalStreamFollowed
from twitch.models.streams import FollowedStream

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Iterator
    from collections.abc import Mapping

    from twitch.api import TwitchApi

logger = logging.getLogger(__name__)


class Item(Protocol):
    name: str
    live: bool
    game_name: str


async def create_categories(streams_data: list[list[dict[str, Any]]], markup: bool, ansi: bool) -> dict[str, Category]:
    categories: dict[str, Category] = {}
    for cat_data in streams_data:
        if len(cat_data) == 0:
            continue
        cat_name = cat_data[0]['game_name']
        cat_id = cat_data[0]['game_id']
        streams = (FollowedStream(**c, markup=markup, ansi=ansi) for c in cat_data)
        all_streams = {s.name: s for s in streams}
        category = Category(id=cat_id, name=cat_name, channels=all_streams, markup=markup, ansi=ansi)
        viewers = category.total_viewers_fmt()
        logger.info(f"game '{cat_name}' has {category.channels_live()} streams with {viewers} viewers")
        categories[cat_name] = category
    categories_sorted = sorted(categories.items(), key=lambda x: x[1].total_viewers(), reverse=True)
    return dict(categories_sorted)


@logme('merging channels offline and streams')
def merge_data(channels: Mapping[str, Item], streams: Mapping[str, Item]) -> Mapping[str, Item]:
    """Merge followed channels with the list of currently live channels."""
    return {**streams, **{k: v for k, v in channels.items() if k not in streams}}


class Fetcher:
    def __init__(self, api: TwitchApi) -> None:
        self.api = api
        self.online: int = 0

    async def close(self) -> None:
        return await self.api.close()

    @astimeit
    @spinner('Fetching streams and channels...')
    @fake_delay(1.0)
    async def channels_and_streams(
        self, data: dict[str, LocalFollowedChannel], markup: bool = False, ansi: bool = False
    ) -> Mapping[str, Item]:
        cdata, sdata = await asyncio.gather(
            self.api.channels.all(),
            self.api.channels.streams(),
        )

        streams = {s['user_name']: FollowedStream(**s, markup=markup, ansi=ansi) for s in sdata if 'type' in s}
        self.online = len(streams)

        followed_channels = {
            c['broadcaster_name']: ChannelInfo(**c, markup=markup, ansi=ansi) for c in cdata if 'type' not in c
        }

        local_channels = {channel.name: channel for channel in data.values()}
        self.online += sum(1 for channel in local_channels.values() if channel.live)

        channels = merge_data(followed_channels, local_channels)
        items = merge_data(channels, streams)
        return sort_items(items)

    @astimeit
    @spinner('Fetching streams...')
    @fake_delay(0.7)
    async def streams(self, markup: bool = False, ansi: bool = False) -> Iterable[FollowedStream]:
        data = await self.api.channels.streams()
        return (FollowedStream(**item, markup=markup, ansi=ansi) for item in data)

    @astimeit
    @spinner('Fetching channels...')
    @fake_delay(0.7)
    async def channels(self, markup: bool = False, ansi: bool = False) -> Iterable[FollowedChannel]:
        data = await self.api.channels.all()
        return (FollowedChannel(**item, markup=markup, ansi=ansi) for item in data)

    @astimeit
    async def local_channels(
        self, data: list[dict[str, Any]], markup: bool = False, ansi: bool = False
    ) -> Iterable[LocalFollowedChannel]:
        return (LocalFollowedChannel(**item, markup=markup, ansi=ansi) for item in data)

    @astimeit
    async def local_games(
        self, data: list[dict[str, Any]], markup: bool = False, ansi: bool = False
    ) -> Iterable[LocalGameFollowed]:
        return (LocalGameFollowed(**item, markup=markup, ansi=ansi) for item in data)

    @astimeit
    @spinner('Fetching videos...')
    @fake_delay(0.7)
    async def videos(self, user_id: str, markup: bool = False, ansi: bool = False) -> Iterable[FollowedContentVideo]:
        data = await self.api.content.get_videos(user_id=int(user_id))
        return (FollowedContentVideo(**video, markup=markup, ansi=ansi) for video in data)

    @astimeit
    @spinner('Fetching clips...')
    @fake_delay(0.7)
    async def clips(self, user_id: str, markup: bool = False, ansi: bool = False) -> Iterable[FollowedContentClip]:
        data = await self.api.content.get_clips(user_id=int(user_id))
        return (FollowedContentClip(**clip, markup=markup, ansi=ansi) for clip in data)

    @astimeit
    @spinner('Fetching streams...')
    @fake_delay(0.7)
    async def streams_by_game_id(self, game_id: str, markup: bool = False, ansi: bool = False) -> list[FollowedStream]:
        logger.debug('getting streams by game_id: %s', game_id)
        data = await self.api.content.get_streams_by_game_id(int(game_id))
        return [FollowedStream(**item, markup=markup, ansi=ansi) for item in data]

    @astimeit
    @spinner('Fetching games by query...')
    @fake_delay(0.7)
    async def games_by_query(self, query: str, markup: bool = False, ansi: bool = False) -> list[Game]:
        data = await self.api.content.search_categories(query)
        return [Game(**item, markup=markup, ansi=ansi) for item in data]

    @fake_delay(0.5)
    async def game_by_id(self, game_id: str, markup: bool = False, ansi: bool = False) -> Game | None:
        data = await self.api.content.get_games_info([game_id])
        if not data:
            return None
        return Game(**data[0], markup=markup, ansi=ansi)

    @astimeit
    @spinner('Fetching channels by query...')
    @fake_delay(0.5)
    async def channels_by_query(self, query: str, markup: bool, ansi: bool, live_only: bool = True) -> list[Channel]:
        data = await self.api.content.search_channels(query, live_only=live_only)
        data_sorted_by_live = sorted(data, key=lambda c: c['is_live'], reverse=True)
        return [Channel(**item, markup=markup, ansi=ansi) for item in data_sorted_by_live if item['game_name']]

    @astimeit
    @spinner('Fetching top streams...')
    @fake_delay(0.5)
    async def top_streams(self, markup: bool = False, ansi: bool = False) -> list[FollowedStream]:
        data = await self.api.content.get_top_streams()
        return [FollowedStream(**s, markup=markup, ansi=ansi) for s in data]

    @astimeit
    async def top_games(self, items_max: int, markup: bool = False, ansi: bool = False) -> Iterator[Game]:
        data = await self.api.content.get_top_games(items_max)
        return (Game(**g, markup=markup, ansi=ansi) for g in data)

    @astimeit
    @spinner('Fetching top games and streams...')
    @fake_delay(0.5)
    async def top_games_with_streams(self, markup: bool = False, ansi: bool = False) -> Mapping[str, Category]:
        max_games, max_streams = (30, 35)
        top_games = await self.top_games(max_games, markup, ansi)
        games_streams_data = await self._top_games_streams_data(top_games, max_games, max_streams)
        return await create_categories(games_streams_data, markup, ansi)

    @astimeit
    @spinner('Fetching live streams...')
    @fake_delay(0.5)
    async def local_games_with_streams(
        self, games: Iterator[Game], markup: bool = False, ansi: bool = False
    ) -> Mapping[str, Category]:
        max_games, max_streams = (30, 35)
        games_streams_data = await self._top_games_streams_data(games, max_games, max_streams)
        return await create_categories(games_streams_data, markup, ansi)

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
    @spinner('Fetching channel info...')
    @fake_delay(0.5)
    async def get_channel_info(
        self, user_id: int, markup: bool = False, ansi: bool = False
    ) -> FollowedChannelInfo | None:
        data = await self.api.channels.get_info(user_id=user_id)
        if len(data) == 0:
            return None
        return FollowedChannelInfo(**data[0], markup=markup, ansi=ansi)

    @astimeit
    async def update_local_followed(
        self, items: Mapping[str, LocalFollowedChannel]
    ) -> Mapping[str, LocalFollowedChannel | FollowedStream]:
        """Refresh live stream state for local followed channels, sorting live first by name."""
        if not items:
            return {}

        broadcaster_ids = list(dict.fromkeys(item.broadcaster_id for item in items.values()))
        streams = await self.api.channels.streams_by_ids(broadcaster_ids)
        live_streams = {stream['user_id']: stream for stream in streams if stream.get('type') == 'live'}
        updated: dict[str, LocalFollowedChannel | LocalStreamFollowed] = {}

        for key, channel in items.items():
            stream = live_streams.get(channel.broadcaster_id)

            if stream is None:
                updated[key] = channel
                continue

            updated[key] = LocalStreamFollowed(
                **stream,
                local=True,
                markup=channel.markup,
                ansi=channel.ansi,
            )

        return dict(
            sorted(
                updated.items(),
                key=lambda item: (not item[1].live, item[1].name.casefold()),
            )
        )


def _sort_key(item: Item) -> tuple[int, str]:
    live = isinstance(item, (FollowedStream, LocalStreamFollowed))
    return (not live, item.name.casefold())


def sort_items(items: Mapping[str, Item]) -> dict[str, Item]:
    return dict(sorted(items.items(), key=lambda kv: _sort_key(kv[1])))
