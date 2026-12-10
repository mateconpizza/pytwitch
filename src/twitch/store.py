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

    from twitch.models.local import LocalFollowed

log = logging.getLogger(__name__)

LOCALFILE = APP_HOME / 'local.json'


@dataclass
class Store:
    file: Path = LOCALFILE

    async def load(self) -> list[dict[str, Any]]:
        return self._read()

    async def add(self, item: LocalFollowed) -> bool:
        data = self._read()
        if any(str(c['broadcaster_id']) == str(item.broadcaster_id) for c in data):
            return False

        self._write([*data, item.asdict()])
        log.info('saved %r (id=%s)', item.broadcaster_name, item.broadcaster_id)
        return True

    async def remove(self, broadcaster_id: int) -> bool:
        data = self._read()
        kept = [c for c in data if str(c['broadcaster_id']) != str(broadcaster_id)]
        if len(kept) == len(data):
            return False

        self._write(kept)
        log.info('removed channel id=%s', broadcaster_id)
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
