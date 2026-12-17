# twitch/app/local.py

from __future__ import annotations

import logging
from abc import ABC
from abc import abstractmethod
from dataclasses import replace
from datetime import UTC
from datetime import datetime
from typing import TYPE_CHECKING
from typing import Generic
from typing import TypeVar

from twitch import db
from twitch.decorator import fake_delay
from twitch.decorator import spinner
from twitch.models.local import LocalFollowedChannel
from twitch.models.local import LocalGameFollowed

if TYPE_CHECKING:
    from collections.abc import Hashable

    from twitch.cache import AsyncTTLCache
    from twitch.client import Fetcher
    from twitch.models.category import Game

log = logging.getLogger(__name__)

T = TypeVar('T')


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')


class DatabaseStore(ABC, Generic[T]):
    table: db.Table
    cache_name: str

    def __init__(self, fetcher: Fetcher, cache: AsyncTTLCache, markup: bool, ansi: bool) -> None:
        self.fetch = fetcher
        self.cache = cache
        self.markup = markup
        self.ansi = ansi
        self._cache_keys: set[Hashable] = {self.cache_key}

    @property
    def cache_key(self) -> tuple[str, bool, bool]:
        return (self.cache_name, self.markup, self.ansi)

    def register_key(self, key: Hashable) -> Hashable:
        self._cache_keys.add(key)
        return key

    def _account(self) -> db.Account | None:
        with db.connect(db.PATH) as cur:
            return db.get_active_account(cur)

    @abstractmethod
    async def process(self, markup: bool, ansi: bool) -> tuple[dict[str, T], str]: ...

    @abstractmethod
    async def _entries(self) -> list[T]: ...

    async def is_followed(self, item_id: str) -> bool:
        acc = self._account()
        if not acc:
            return False

        with db.connect(db.PATH) as cur:
            return db.is_followed(cur, self.table, acc.id, item_id, hidden=False)

    def unfollow(self, item_id: str) -> None:
        acc = self._account()
        if not acc:
            log.debug('unfollow skipped for item %s: no active account', item_id)
            return

        log.debug('removing local item: table=%s id=%s account_id=%s', self.table, item_id, acc.id)
        with db.connect(db.PATH) as cur:
            if not db.set_hidden(cur, self.table, acc.id, item_id, hidden=True):
                log.warning('could not remove local item: table=%s id=%s account_id=%s', self.table, item_id, acc.id)
                return

        log.info('removed local item: table=%s id=%s', self.table, item_id)
        self.refresh()

    def refresh(self) -> None:
        for key in self._cache_keys:
            self.cache.invalidate(key)


class GamesStore(DatabaseStore[LocalGameFollowed]):
    table = db.Table.GAMES
    cache_name = 'local-games'

    @spinner('Loading local games with live streams...')
    @fake_delay(1.0)
    async def process(self, markup: bool, ansi: bool) -> tuple[dict[str, LocalGameFollowed], str]:
        data = [replace(game, markup=markup, ansi=ansi) for game in await self._entries()]
        items = {g.name: g for g in sorted(data, key=lambda g: g.name.casefold())}
        if not items:
            return items, '> No local games found'
        return items, f'> Showing ({len(items)}) local followed games'

    async def _entries(self) -> list[LocalGameFollowed]:
        acc = self._account()
        if not acc:
            return []
        with db.connect(db.PATH) as cur:
            return db.list_games(cur, acc.id)

    def follow(self, game: Game | None) -> None:
        if not game:
            log.debug('follow skipped: no game provided')
            return

        acc = self._account()
        if not acc:
            log.debug("follow skipped for game '%s' (%s): no active account", game.name, game.id)
            return

        log.debug("saving followed game '%s' (%s) for account %s", game.name, game.id, acc.id)
        with db.connect(db.PATH) as cur:
            db.add_game(
                cur=cur,
                account_id=acc.id,
                game=LocalGameFollowed(
                    id=game.id,
                    name=game.name,
                    box_art_url=game.box_art_url,
                    followed_at=utc_now_iso(),
                ),
            )

        log.info("followed game '%s'", game.name)
        self.refresh()


class ChannelsStore(DatabaseStore[LocalFollowedChannel]):
    table = db.Table.CHANNELS
    cache_name = 'local-channels'

    @spinner('Loading local channels...')
    @fake_delay(1.0)
    async def process(self, markup: bool, ansi: bool):
        data = [replace(channel, markup=markup, ansi=ansi) for channel in await self._entries()]
        items = {channel.broadcaster_name: channel for channel in sorted(data, key=lambda c: c.name.casefold())}
        if not items:
            return items, '> No local channels found'

        items = await self.fetch.update_local_followed(items)
        return items, f'> Showing ({len(items)}) local channels'

    async def _entries(self) -> list[LocalFollowedChannel]:
        acc = self._account()
        if not acc:
            return []
        with db.connect(db.PATH) as cur:
            return db.list_channels(cur, acc.id)

    async def follow(self, item) -> None:
        channel = await self.fetch.get_channel_info(item.user_id, self.markup, self.ansi)
        if not channel:
            log.warning('follow: channel info not found. id=%s name=%s', item.user_id, item.name)
            return

        acc = self._account()
        if not acc:
            return

        with db.connect(db.PATH) as cur:
            db.add_channel(
                cur=cur,
                account_id=acc.id,
                channel=LocalFollowedChannel(
                    broadcaster_id=channel.broadcaster_id,
                    broadcaster_login=channel.broadcaster_login,
                    broadcaster_name=channel.broadcaster_name,
                    followed_at=utc_now_iso(),
                ),
            )
        self.refresh()


class Local:
    """Local data access"""

    def __init__(self, fetcher: Fetcher, cache: AsyncTTLCache, markup: bool, ansi: bool) -> None:
        self.games = GamesStore(fetcher, cache, markup, ansi)
        self.channels = ChannelsStore(fetcher, cache, markup, ansi)
