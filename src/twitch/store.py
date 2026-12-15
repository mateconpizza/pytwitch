# twitch/store.py

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import Any

from twitch.constants import APP_HOME

if TYPE_CHECKING:
    from pathlib import Path

    from twitch.models.local import LocalItem


log = logging.getLogger(__name__)

LOCALFILE = APP_HOME / 'local.json'
GAMES = APP_HOME / 'games.json'


def games_local_store() -> Store:
    return Store(file=GAMES)


def channel_local_store() -> Store:
    return Store(file=LOCALFILE)


@dataclass
class Store:
    file: Path

    async def load(self) -> list[dict[str, Any]]:
        return self._read()

    async def add(self, item: LocalItem) -> bool:
        data = self._read()
        self._write([*data, item.asdict()])
        log.info('saved %r (id=%s)', item.name, item.id)
        return True

    async def remove(self, key: str, item_id: str) -> bool:
        data = self._read()
        kept = [item for item in data if str(item.get(key, '')) != str(item_id)]

        if len(kept) == len(data):
            return False

        self._write(kept)
        log.info('removed item %s=%s', key, item_id)
        return True

    def _read(self) -> list[dict[str, Any]]:
        try:
            return json.loads(self.file.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return []

    def _write(self, data: list[dict[str, Any]]) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, indent=4, ensure_ascii=False), encoding='utf-8')
        tmp.replace(self.file)
