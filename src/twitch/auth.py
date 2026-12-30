from __future__ import annotations

import asyncio
import os
import time
import webbrowser
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

import httpx

from twitch import db
from twitch.__about__ import __appname__
from twitch.__about__ import __twitchapp__
from twitch._exceptions import AuthError
from twitch._exceptions import EnvValidationError
from twitch.constants import APP_HOME
from twitch.constants import IS_TESTING
from twitch.decorator import astimeit
from twitch.decorator import fake_delay
from twitch.decorator import spinner

VALIDATE_EVERY = 3600
CLIENT_ID = 'db319pg2l9p0ourpwsw2ptawn39pbc'
SCOPES = 'user:read:follows'
AUTH_URL = 'https://id.twitch.tv/oauth2'
ACCOUNTS_FILE = APP_HOME / 'accounts.json'

if IS_TESTING:
    db.init_test_data()


@dataclass(frozen=True, slots=True)
class Credentials:
    access_token: str
    client_id: str | None
    user_id: str | None = None
    refreshable: bool = False


@dataclass(frozen=True, slots=True)
class AccountInfo:
    id: str
    account: str
    permission: str
    token_expires: str


class SessionAuth(httpx.Auth):
    def __init__(self, access_token: str) -> None:
        self._token = access_token
        self._checked_at: float | None = None
        self._lock = asyncio.Lock()

    async def _get_token(self, rejected: str | None = None) -> str:
        async with self._lock:
            stale = self._checked_at is None or time.monotonic() - self._checked_at >= VALIDATE_EVERY
            # if another request already refreshed, don't do it again
            if stale or rejected == self._token:
                self._token = (await load_session()).access_token
                self._checked_at = time.monotonic()
            return self._token

    async def async_auth_flow(self, request: httpx.Request):
        token = await self._get_token()
        request.headers['Authorization'] = f'Bearer {token}'
        response = yield request

        if response.status_code == HTTPStatus.UNAUTHORIZED:
            token = await self._get_token(rejected=token)
            request.headers['Authorization'] = f'Bearer {token}'
            yield request


def stored_credentials() -> Credentials:
    """The active account's token, not yet validated."""
    with db.connect(db.PATH) as cur:
        account = db.get_active_account(cur)

    if account is None:
        err = f'not logged in. run: {__appname__} --login'
        raise AuthError(err)

    return Credentials(
        account.access_token,
        CLIENT_ID,
        account.id,
        refreshable=True,
    )


async def login() -> int:
    async with httpx.AsyncClient(base_url=AUTH_URL) as http:
        r = await http.post('/device', data={'client_id': CLIENT_ID, 'scopes': SCOPES})
        r.raise_for_status()
        device = r.json()

        print(f"Info: Twitch will ask you to authorize the application '{__twitchapp__}'.")
        print(f'Open: {device["verification_uri"]}\nCode: {device["user_code"]}')
        webbrowser.open(device['verification_uri'])

        deadline = time.monotonic() + device['expires_in']
        while time.monotonic() < deadline:
            await asyncio.sleep(device.get('interval', 5))
            r = await http.post(
                '/token',
                data={
                    'client_id': CLIENT_ID,
                    'scopes': SCOPES,
                    'device_code': device['device_code'],
                    'grant_type': 'urn:ietf:params:oauth:grant-type:device_code',
                },
            )
            if r.is_success:
                tokens = r.json()
                info = await _validate(http, tokens['access_token'])
                if info is None:
                    err = 'login failed'
                    raise AuthError(err)

                with db.connect(db.PATH) as cur:
                    db.add_account(
                        cur,
                        info['user_id'],
                        info['login'],
                        tokens['access_token'],
                        tokens['refresh_token'],
                    )
                print(f"logged in as '{info['login']}'")
                return 0
            if r.json().get('message') != 'authorization_pending':
                err = f'Login failed: {r.text}'
                raise AuthError(err)

    err = 'login code expired, try again'
    raise AuthError(err)


async def logout() -> int:
    """Revoke the active account's token and remove it from the database."""

    with db.connect(db.PATH) as cur:
        account = db.get_active_account(cur)
        if account is None:
            print('not logged in')
            return 1

        db.delete_account(cur, account.id)

        accounts = db.list_accounts(cur)
        next_account = accounts[0][0] if accounts else None

        db.set_active(cur, next_account)

    try:
        async with httpx.AsyncClient(base_url=AUTH_URL) as http:
            r = await http.post(
                '/revoke',
                data={
                    'client_id': CLIENT_ID,
                    'token': account.access_token,
                },
            )

        # 400 means the token is already invalid.
        if r.status_code != HTTPStatus.BAD_REQUEST:
            r.raise_for_status()

    except httpx.HTTPError as e:
        print(f'warning: could not revoke the token on Twitch: {e}')

    print(
        f"logged out '{account.login}'\n"
        f"To disconnect '{__appname__}' completely, visit "
        'https://www.twitch.tv/settings/connections',
    )
    return 0


@spinner('Fetching account info...')
@fake_delay(1.0)
async def account_info() -> dict:
    credentials = await load_session()  # refreshes if needed
    async with httpx.AsyncClient(base_url=AUTH_URL) as http:
        info = await _validate(http, credentials.access_token)
    if info is None:
        err = f'session expired. run: {__appname__} --login'
        raise AuthError(err)
    return info


def build_account_info(info: dict) -> AccountInfo:
    hours, remainder = divmod(info['expires_in'], 3600)
    minutes = remainder // 60

    return AccountInfo(
        account=info['login'],
        id=info['user_id'],
        permission=', '.join(info.get('scopes') or []) or 'none',
        token_expires=f'in {hours}h {minutes:02d}m',
    )


async def load_session() -> Credentials:
    """Load the active account's token, refreshing if needed."""

    with db.connect(db.PATH) as cur:
        account = db.get_active_account(cur)

    if account is None:
        err = f'not logged in. run: {__appname__} --login'
        raise AuthError(err)

    access_token = account.access_token

    async with httpx.AsyncClient(base_url=AUTH_URL) as http:
        info = await _validate(http, access_token)

        if info is None:
            r = await http.post(
                '/token',
                data={
                    'client_id': CLIENT_ID,
                    'grant_type': 'refresh_token',
                    'refresh_token': account.refresh_token,
                },
            )
            if r.status_code in (400, 401):
                err = f'session expired. run: {__appname__} --login'
                raise AuthError(err)

            r.raise_for_status()
            tokens = r.json()

            access_token = tokens['access_token']
            refresh_token = tokens['refresh_token']

            info = await _validate(http, access_token)
            if info is None:
                err = f'login failed. run: {__appname__} --login'
                raise AuthError(err)

            with db.connect(db.PATH) as cur:
                if not db.update_account_tokens(
                    cur,
                    account.id,
                    access_token,
                    refresh_token,
                ):
                    err = 'account no longer exists'
                    raise AuthError(err)

    return _credentials(access_token, info)


async def _validate(http: httpx.AsyncClient, token: str) -> dict | None:
    r = await http.get(
        '/validate',
        headers={'Authorization': f'OAuth {token}'},
    )
    if r.status_code == HTTPStatus.UNAUTHORIZED:
        return None
    r.raise_for_status()
    return r.json()


def _credentials(token: str, info: dict) -> Credentials:
    return Credentials(
        access_token=token,
        client_id=info['client_id'],
        user_id=info['user_id'],
    )


async def session_from_token(token: str) -> Credentials:
    """Development: token from the environment, no refresh."""
    async with httpx.AsyncClient(base_url=AUTH_URL) as http:
        info = await _validate(http, token)
    if info is None:
        err = 'TWITCH_ACCESS_TOKEN is invalid or expired'
        raise AuthError(err)
    return _credentials(token, info)


@astimeit
async def load_credentials(env: str | None = None) -> Credentials:
    load_envs(env)
    token = os.getenv('TWITCH_ACCESS_TOKEN')

    if IS_TESTING:
        # no network calls with fake data
        return Credentials(
            access_token='fake',  # noqa: S106
            client_id='fake',
            user_id=os.getenv('TWITCH_USER_ID', '00000'),
        )

    if token:
        return await session_from_token(token)

    if env:
        err = f'TWITCH_ACCESS_TOKEN not set, check {env}'
        raise AuthError(err)

    return stored_credentials()


def load_envs(filepath: str | None = None) -> None:
    """Load envs from filepath, only if one is provided."""
    if not filepath:
        return

    from dotenv import load_dotenv

    envfilepath = Path(filepath).expanduser()

    if not envfilepath.exists():
        err = f'{envfilepath=!s} not found'
        raise EnvValidationError(err)

    if not envfilepath.is_file():
        err = f'{envfilepath=!s} is not a file'
        raise EnvValidationError(err)

    load_dotenv(dotenv_path=envfilepath)
