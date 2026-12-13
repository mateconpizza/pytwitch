# api_test.py

"""TwitchApi that answers from JSON fixtures instead of the network."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from twitch.api import TwitchApi
from twitch.constants import APP_HOME

if TYPE_CHECKING:
    from twitch.auth import Credentials

FIXTURES = APP_HOME / 'fixtures'
FILTERS = {  # endpoint -> {query param: item field}
    'streams': {
        'game_id': 'game_id',
        'user_id': 'user_id',
    },
    'videos': {'user_id': 'user_id'},
    'clips': {'broadcaster_id': 'broadcaster_id'},
    'games': {'id': 'id'},
    'channels': {'broadcaster_id': 'broadcaster_id'},
}

log = logging.getLogger(__name__)


class APITest(TwitchApi):
    def __init__(self, credentials: Credentials, fixtures: Path | str = FIXTURES) -> None:
        super().__init__(credentials)
        self.fixtures = Path(fixtures)

    async def load_client(self) -> None:
        log.debug('loading API fixtures from %s', self.fixtures)
        self.client = httpx.AsyncClient(
            headers=self._get_request_headers(),
            transport=httpx.MockTransport(self._handle),
        )

    def _handle(self, request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.removeprefix(self.base_url.path).strip('/')
        path = self.fixtures / f'{endpoint.replace("/", "_")}.json'

        log.debug('fixture request: %s %s', request.method, endpoint)

        if not path.is_file():
            log.warning('fixture not found: %s', path)
            return httpx.Response(404, json={'message': f'missing fixture: {path}'})

        items = json.loads(path.read_text(encoding='utf-8'))
        query = request.url.params

        for param, field in FILTERS.get(endpoint, {}).items():
            if param in query:
                wanted = set(query.get_list(param))
                items = [i for i in items if str(i.get(field)) in wanted]

        # Fake pagination: the cursor is just the next offset
        start = int(query.get('after', 0))
        end = start + int(query.get('first', 20))
        pagination = {'cursor': str(end)} if end < len(items) else {}

        page = items[start:end]
        log.debug('fixture %s: returned %d/%d items', path.name, len(page), len(items))

        return httpx.Response(200, json={'data': page, 'pagination': pagination})
