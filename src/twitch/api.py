# api.py

from __future__ import annotations

import asyncio
import logging
import typing
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from typing import Any

import httpx
from tenacity import before_sleep_log
from tenacity import retry
from tenacity import retry_if_exception_type
from tenacity import stop_after_attempt
from tenacity import wait_fixed

if typing.TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Iterator

    from twitch.auth import Credentials
    from twitch.datatypes import HeaderTypes
    from twitch.datatypes import QueryParamTypes
    from twitch.datatypes import TwitchApiResponse

log = logging.getLogger(__name__)


TWITCH_STREAM_BASE_URL = httpx.URL('https://www.twitch.tv/')
TWITCH_CHAT_BASE_URL = httpx.URL('https://www.twitch.tv/popout/')
TWITCH_API_BASE_URL = httpx.URL('https://api.twitch.tv/helix/')


RETRY_ATTEMPTS = 3
RETRY_DELAY = 1
MAX_ITEMS_PER_REQUEST = 100
DEFAULT_REQUESTED_ITEMS = 200


def _group_into_batches(ids: list[str], batch_size: int) -> Iterator[list[str]]:
    """
    Splits a list into batches of the maximum size allowed by the API.
    """
    for i in range(0, len(ids), batch_size):
        yield ids[i : i + batch_size]


class API:
    base_url: httpx.URL

    def __init__(self, credentials: Credentials) -> None:
        self.credentials = credentials
        self.base_url = TWITCH_API_BASE_URL
        self.client: httpx.AsyncClient | None = None

    async def load_client(self) -> None:
        auth = None
        if self.credentials.refreshable:
            from twitch.auth import SessionAuth

            auth = SessionAuth(self.credentials.access_token)

        self.client = httpx.AsyncClient(
            headers=self._get_request_headers(),
            auth=auth,
        )

    async def validate_token(self) -> dict:
        url = 'https://id.twitch.tv/oauth2/validate'
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(
                url,
                headers={
                    'Authorization': f'Bearer {self.credentials.access_token}',
                },
            )
            response.raise_for_status()
        return response.json()

    def _get_request_headers(self) -> HeaderTypes:
        return {
            'Client-ID': self.credentials.client_id,
            'Authorization': f'Bearer {self.credentials.access_token}',
        }

    def _set_params(self, params: QueryParamTypes, requested_items: int, *, set_first: bool = True) -> QueryParamTypes:
        if set_first:
            params['first'] = min(MAX_ITEMS_PER_REQUEST, requested_items)
        log.debug('params: %s', params)
        return params

    async def close(self) -> None:
        if self.client is None:
            return
        log.debug('closing async client connection')
        await self.client.aclose()
        self.client = None

    async def send_request(self, url: httpx.URL, query_params: QueryParamTypes, timeout: int = 5) -> httpx.Response:
        if self.client is None:
            err = 'client not loaded, call load_client() first'
            raise RuntimeError(err)

        r = await self.client.get(url, params=query_params, timeout=timeout)
        r.raise_for_status()
        return r

    def _has_pagination(self, data: TwitchApiResponse) -> bool:
        return data.get('pagination', {}).get('cursor') is not None

    @retry(
        stop=stop_after_attempt(RETRY_ATTEMPTS),
        wait=wait_fixed(RETRY_DELAY),
        before_sleep=before_sleep_log(log, logging.WARN),
        retry=retry_if_exception_type(
            (
                httpx.ConnectError,
                httpx.TimeoutException,
            )
        ),
    )
    async def request_get(
        self,
        endpoint_url: httpx.URL,
        params: QueryParamTypes,
        max_items: int = DEFAULT_REQUESTED_ITEMS,
        items_collected: int = 0,
    ) -> TwitchApiResponse:
        url = self.base_url.join(endpoint_url)
        query_params_dict = self._set_params(params, max_items)
        response = await self.send_request(url, query_params_dict, timeout=10)
        data = response.json()
        items_collected += len(data['data'])

        if not self._has_pagination(data):
            return data

        if max_items > items_collected:
            next_cursor = data['pagination']['cursor']
            remaining_items = max_items - items_collected

            params['after'] = next_cursor
            params['first'] = min(MAX_ITEMS_PER_REQUEST, remaining_items)
            more_data = await self.request_get(
                endpoint_url=endpoint_url,
                params=params,
                max_items=max_items,
                items_collected=items_collected,
            )
            data['data'].extend(more_data['data'][:remaining_items])
        return data


class Content:
    def __init__(self, api: API) -> None:
        self.api = api

    async def get_user_clips(self, user_id: str, *, max_items: int = MAX_ITEMS_PER_REQUEST) -> list[dict[str, Any]]:
        """Gets one or more video clips that were captured from streams."""
        return await self._get_clips(
            {'broadcaster_id': user_id, 'is_featured': True}, 'user_id', user_id, max_items=max_items
        )

    async def get_game_clips(self, game_id: str, *, max_items: int = MAX_ITEMS_PER_REQUEST) -> list[dict[str, Any]]:
        """Gets one or more video clips that were captured from streams."""
        return await self._get_clips({'game_id': game_id}, 'game_id', game_id, max_items=max_items)

    async def _get_clips(
        self, params: dict[str, Any], source: str, source_id: str, max_items: int
    ) -> list[dict[str, Any]]:
        # https://dev.twitch.tv/docs/api/reference#get-clips
        endpoint = httpx.URL('clips')
        response = await self.api.request_get(
            endpoint,
            params,
            max_items=max_items,
        )
        data = response['data']
        log.info("got %s='%s' clips len='%s'", source, source_id, len(data))
        return data

    async def get_clip(self, clip_id: str) -> dict[str, Any] | None:
        """Get a clip by its ID."""
        # https://dev.twitch.tv/docs/api/reference#get-clips
        endpoint = httpx.URL('clips')
        response = await self.api.request_get(
            endpoint,
            {'id': clip_id},
        )
        data = response['data']

        log.info("got clip_id='%s'", clip_id)
        return data[0] if data else None

    async def _get_videos(self, params: dict[str, Any], source: str, source_id: str) -> list[dict[str, Any]]:
        """Gets information about specified categories or games."""
        # https://dev.twitch.tv/docs/api/reference/games
        endpoint = httpx.URL('videos')
        response = await self.api.request_get(
            endpoint,
            params,
            max_items=50,
        )
        data = response['data']

        log.info("got %s='%s' videos len='%s'", source, source_id, len(data))
        return data

    async def get_user_videos(self, user_id: str) -> list[dict[str, Any]]:
        """Get recently published VODs from a broadcaster."""
        log.debug("getting user_id='%s' videos", user_id)

        return await self._get_videos(
            {
                'user_id': user_id,
                'period': 'week',
                'type': 'archive',
            },
            'user_id',
            user_id,
        )

    async def get_game_videos(self, game_id: str) -> list[dict[str, Any]]:
        """Get popular videos from a game category."""
        log.debug("getting game_id='%s' videos", game_id)

        return await self._get_videos(
            {
                'game_id': game_id,
                'period': 'week',
                'sort': 'views',
            },
            'game_id',
            game_id,
        )

    async def search_categories(self, query: str) -> list[dict[str, Any]]:
        """
        Gets the games or categories that match the specified query.
        """
        # https://dev.twitch.tv/docs/api/reference/#search-categories
        log.debug(f"searching for categories with query='{query}'")
        endpoint = httpx.URL('search/categories')
        params = {'query': query}
        response = await self.api.request_get(endpoint, params)
        return response['data']

    async def search_channels(self, query: str, live_only: bool = True) -> list[dict[str, Any]]:
        """
        Gets the channels that match the specified query and have
        streamed content within the past 6 months.
        """
        # https://dev.twitch.tv/docs/api/reference/#search-channels
        log.debug(f"searching for channels with query='{query}'")
        endpoint = httpx.URL('search/channels')
        params = {'query': query, 'live_only': live_only}
        response = await self.api.request_get(endpoint, params)
        return response['data']

    async def get_streams_by_game_id(
        self,
        game_id: int,
        max_items: int = DEFAULT_REQUESTED_ITEMS,
    ) -> list[dict[str, Any]]:
        """
        Gets a list of all streams.
        """
        # https://dev.twitch.tv/docs/api/reference/#get-streams
        log.debug(f"getting streams from game_id='{game_id}'")
        endpoint = httpx.URL('streams')
        params = {'game_id': game_id}
        response = await self.api.request_get(endpoint, params, max_items=max_items)
        return response['data']

    async def get_top_streams(self) -> list[dict[str, Any]]:
        """
        Gets a list of all streams.
        """
        # https://dev.twitch.tv/docs/api/reference/#get-streams
        endpoint = httpx.URL('streams')
        response = await self.api.request_get(endpoint, params={}, max_items=100)
        log.debug("top_streams_len='%s'", len(response['data']))
        return response['data']

    async def get_games_info(self, game_ids: list[str]) -> list[dict[str, Any]]:
        """
        Gets information about specified categories or games.
        """
        # https://dev.twitch.tv/docs/api/reference/#get-games
        data: list[dict[str, Any]] = []
        endpoint = httpx.URL('games')
        for batch in _group_into_batches(game_ids, MAX_ITEMS_PER_REQUEST):
            response = await self.api.request_get(endpoint, {'id': batch})
            data.extend(response.get('data', []))
        log.debug("games_info_len='%s'", len(data))
        return data

    async def get_top_games(self, items_max: int = MAX_ITEMS_PER_REQUEST) -> list[dict[str, Any]]:
        """
        Gets information about all broadcasts on Twitch.
        """
        # https://dev.twitch.tv/docs/api/reference/#get-top-games
        endpoint = httpx.URL('games/top')
        response = await self.api.request_get(endpoint, params={}, max_items=items_max)
        log.debug("top_games_len='%s'", len(response['data']))
        return response['data']


class Channels:
    def __init__(self, api: API) -> None:
        self.api = api

    """
    A class for interacting with the Twitch Channels API.

    The Channels API allows users to retrieve information about channels,
    search for channels, and get a list of channels that the user follows.
    """

    async def streams(self) -> list[dict[str, Any]]:
        """
        Gets a list of live streams of broadcasters that the specified user follows.

        Returns:
            TwitchStreams: A list of live streams.
        """
        # https://dev.twitch.tv/docs/api/reference#get-followed-streams
        max_followed_streams = 500
        log.debug(f'getting a list of live streams, max={max_followed_streams}')
        endpoint = httpx.URL('streams/followed')
        params = {'user_id': self.api.credentials.user_id}
        response = await self.api.request_get(endpoint, params, max_items=max_followed_streams)
        return response['data']

    async def streams_by_ids(self, broadcaster_ids: list[str]) -> list[dict[str, Any]]:
        """
        Gets live streams for the specified broadcasters.

        Only broadcasters currently streaming are returned.

        Returns:
            A list of live stream objects.
        """
        if not broadcaster_ids:
            return []

        unique_ids = list(dict.fromkeys(broadcaster_ids))
        log.debug('getting live streams for %d broadcasters', len(unique_ids))

        endpoint = httpx.URL('streams')
        data: list[dict[str, Any]] = []

        for batch in _group_into_batches(unique_ids, MAX_ITEMS_PER_REQUEST):
            response = await self.api.request_get(endpoint, {'user_id': batch})
            data.extend(response['data'])

        return data

    async def all(self) -> list[dict[str, Any]]:
        """Gets a list of broadcasters that the specified user follows."""
        # https://dev.twitch.tv/docs/api/reference/#get-followed-channels
        max_followed_channels = 500
        log.debug(f'getting list that user follows, max={max_followed_channels}')
        endpoint = httpx.URL('channels/followed')
        params = {'user_id': self.api.credentials.user_id}
        response = await self.api.request_get(endpoint, params, max_items=max_followed_channels)
        return response['data']

    async def ids(self) -> list[str]:
        """Gets a list of broadcasters's ids that the specified user follows."""
        # https://dev.twitch.tv/docs/api/reference/#get-followed-channels
        max_followed_channels = 500
        log.debug(f'getting list that user follows, max={max_followed_channels}')
        endpoint = httpx.URL('channels/followed')
        params = {'user_id': self.api.credentials.user_id}
        response = await self.api.request_get(endpoint, params, max_items=max_followed_channels)
        return [c['broadcaster_id'] for c in response['data']]

    async def get_info(self, user_id: int) -> list[dict[str, Any]]:
        """Fetches information about one channel."""
        # https://dev.twitch.tv/docs/api/reference#get-channel-information
        log.debug('getting information about channel')
        endpoint = httpx.URL('channels')
        params = {'broadcaster_id': user_id}
        response = await self.api.request_get(endpoint, params)
        return response['data']

    async def info_ids(self, broadcaster_ids: list[str]) -> list[dict[str, Any]]:
        """Gets information about more channels."""
        # https://dev.twitch.tv/docs/api/reference#get-channel-information
        data: list[dict[str, Any]] = []
        endpoint = httpx.URL('channels')

        for batch in _group_into_batches(broadcaster_ids, MAX_ITEMS_PER_REQUEST):
            response = await self.api.request_get(endpoint, {'broadcaster_id': batch})
            data.extend(response.get('data', []))
        return data

    async def schedule(self, broadcaster_id: str, days: int = 15) -> dict[str, Any] | None:
        """Schedule of a channel, with only the segments that start within `days` days."""
        # https://dev.twitch.tv/docs/api/reference/schedule
        now = datetime.now(UTC)
        end = now + timedelta(days=days)
        params = {
            'broadcaster_id': broadcaster_id,
            'start_time': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'first': 25,
        }
        segments: list[dict[str, Any]] = []

        while True:
            try:
                response = await self.api.send_request(
                    self.api.base_url.join('schedule'),
                    params,
                    timeout=10,
                )
            except httpx.HTTPStatusError as e:
                log.debug('schedule: status=%s body=%s', e.response.status_code, e.response.text)
                return None

            page = response.json()
            data = page['data']

            page_segments = data.get('segments') or []
            in_range = [s for s in page_segments if datetime.fromisoformat(s['start_time']) < end]
            segments.extend(in_range)

            cursor = page.get('pagination', {}).get('cursor')
            # segments are chronological, so if some were cut by `end`, there is nothing more to fetch
            if not cursor or len(in_range) < len(page_segments):
                data['segments'] = segments
                return data

            params = {**params, 'after': cursor}

    async def schedules(self, broadcaster_ids: Iterable[str], days: int = 15) -> dict[str, dict]:
        results = await asyncio.gather(
            *(self.schedule(broadcaster_id=uid, days=days) for uid in dict.fromkeys(broadcaster_ids))
        )
        return {data['broadcaster_id']: data for data in results if data}


class TwitchApi(API):
    def __init__(self, credentials: Credentials) -> None:
        super().__init__(credentials)
        self.channels = Channels(api=self)
        self.content = Content(api=self)
