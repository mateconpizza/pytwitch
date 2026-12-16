# twitch/app/local.py

from __future__ import annotations

import json
import logging
from datetime import UTC
from datetime import datetime
from typing import TYPE_CHECKING

from twitch.decorator import fake_delay
from twitch.decorator import spinner
from twitch.models.local import LocalFollowed
from twitch.models.local import LocalGameFollowed
from twitch.store import Store
from twitch.store import channel_local_store
from twitch.store import games_local_store

if TYPE_CHECKING:
    from twitch.cache import AsyncTTLCache
    from twitch.client import Fetcher
    from twitch.datatypes import TwitchData
    from twitch.models.category import Game

log = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')


class LocalStore:
    """Shared logic for follows saved in a json file."""

    name: str  # cache key
    id_field: str  # key of the id in the json file

    def __init__(self, fetcher: Fetcher, cache: AsyncTTLCache, markup: bool, ansi: bool, store: Store) -> None:
        self.fetcher = fetcher
        self.cache = cache
        self.markup = markup
        self.ansi = ansi
        self.store = store

    @property
    def cache_key(self) -> tuple[str, bool, bool]:
        return (self.name, self.markup, self.ansi)

    async def entries(self) -> list[dict]:
        try:
            return await self.store.load()
        except json.JSONDecodeError:
            log.warning('%s: store file is corrupted, ignoring it', self.name)
            return []

    async def is_local(self, item_id: str) -> bool:
        return str(item_id) in {str(i[self.id_field]) for i in await self.entries()}

    async def unfollow(self, item_id: str) -> None:
        await self.store.remove(key=self.id_field, item_id=item_id)
        self.refresh()

    def refresh(self) -> None:
        self.cache.invalidate(self.cache_key)


class ChannelsStore(LocalStore):
    name = 'local-channels-and-streams'
    id_field = 'broadcaster_id'

    def __init__(self, fetcher, cache, markup, ansi) -> None:
        super().__init__(fetcher, cache, markup, ansi, channel_local_store())

    @spinner('Loading local channels...')
    @fake_delay(1.0)
    async def load(self) -> TwitchData:
        local = await self.store.load()
        data = await self.fetcher.local_channels(local, self.markup, self.ansi)
        items = {s.broadcaster_name: s for s in data}
        if not items:
            return items, '> No local channels found'
        items = await self.fetcher.update_local_followed(items)
        return items, f'> Showing ({len(items)}) local channels'

    async def follow(self, item) -> None:
        c = await self.fetcher.get_channel_info(item.user_id, self.markup, self.ansi)
        if not c:
            log.warning(f'follow: channel info not found. id={item.user_id} name={item.name}')
            return

        await self.store.add(
            LocalFollowed(
                broadcaster_id=c.broadcaster_id,
                broadcaster_login=c.broadcaster_login,
                broadcaster_name=c.broadcaster_name,
                followed_at=utc_now_iso(),
            )
        )
        self.refresh()


class GamesStore(LocalStore):
    name = 'local-games-and-streams'
    id_field = 'id'

    def __init__(self, fetcher, cache, markup, ansi) -> None:
        super().__init__(fetcher, cache, markup, ansi, games_local_store())

    @spinner('Loading local games with live streams...')
    @fake_delay(1.0)
    async def load(self) -> tuple[dict[str, LocalGameFollowed], str]:
        local = await self.store.load()
        data = await self.fetcher.local_games(local, self.markup, self.ansi)
        items = {s.name: s for s in data}
        if not items:
            return items, '> No local games found'
        return items, f'> Showing ({len(items)}) local followed games'

    async def follow(self, game: Game | None) -> None:
        if not game:
            return

        await self.store.add(
            LocalGameFollowed(
                id=game.id,
                name=game.name,
                box_art_url=game.box_art_url,
                followed_at=utc_now_iso(),
            )
        )
        self.refresh()


class Local:
    """Local data access"""

    def __init__(self, fetcher: Fetcher, cache: AsyncTTLCache, markup: bool, ansi: bool) -> None:
        self.games = GamesStore(fetcher, cache, markup, ansi)
        self.channels = ChannelsStore(fetcher, cache, markup, ansi)
