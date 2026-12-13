from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import webbrowser
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel

from twitch.__about__ import __appname__
from twitch.__about__ import __twitchapp__
from twitch._exceptions import AuthError
from twitch._exceptions import EnvValidationError
from twitch.constants import APP_HOME
from twitch.decorator import fake_delay
from twitch.decorator import spinner

log = logging.getLogger(__name__)

CLIENT_ID = 'db319pg2l9p0ourpwsw2ptawn39pbc'
SCOPES = 'user:read:follows'
AUTH_URL = 'https://id.twitch.tv/oauth2'
TOKEN_FILE = APP_HOME / 'token.json'


def _validate_credentials(credentials: dict[str, str]) -> None:
    """
    Validates that all required environment variables are set.

    Raises:
        EnvValidationError: If any required variable is not set.
    """
    for k, v in credentials.items():
        if not v:
            err = f'Missing required environment variable: {k}'
            raise EnvValidationError(err)


class Credentials(BaseModel):
    access_token: str | None
    client_id: str | None
    user_id: str | None

    def to_dict(self) -> dict[str, str]:
        return self.__dict__

    def validation(self) -> None:
        return _validate_credentials(self.to_dict())

    @classmethod
    def load(cls) -> Credentials:
        access_token = os.environ.get('TWITCH_ACCESS_TOKEN')
        client_id = os.environ.get('TWITCH_CLIENT_ID')
        user_id = os.environ.get('TWITCH_USER_ID')
        return cls(
            access_token=access_token,
            client_id=client_id,
            user_id=user_id,
        )


def _save(tokens: dict) -> None:
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = TOKEN_FILE.with_suffix('.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(tokens, f)
    tmp.replace(TOKEN_FILE)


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
                _save(r.json())
                return 0
            if r.json().get('message') != 'authorization_pending':
                err = f'Login failed: {r.text}'
                raise AuthError(err)

    err = 'login code expired, try again'
    raise AuthError(err)


async def logout() -> int:
    """Revoke the saved token and delete it from disk."""
    try:
        tokens = json.loads(TOKEN_FILE.read_text())
    except FileNotFoundError:
        print('not logged in')
        return 1
    except json.JSONDecodeError:
        TOKEN_FILE.unlink()
        print('removed corrupted token file')
        return 1

    try:
        async with httpx.AsyncClient(base_url=AUTH_URL) as http:
            r = await http.post(
                '/revoke',
                data={
                    'client_id': CLIENT_ID,
                    'token': tokens['access_token'],
                },
            )
        # 400 means the token is already invalid
        if r.status_code != HTTPStatus.BAD_REQUEST:
            r.raise_for_status()
    except httpx.HTTPError as e:
        print(f'warning: could not revoke the token on Twitch: {e}')
    finally:
        TOKEN_FILE.unlink(missing_ok=True)

    print(
        'logged out\n'
        'Your local credentials have been removed and the access token revoked.\n'
        f"To disconnect '{__appname__}' completely, visit "
        'https://www.twitch.tv/settings/connections',
    )
    return 0


@spinner('Fetching account info...')
@fake_delay(2.0)
async def account_info() -> dict:
    credentials = await load_session()  # refreshes if needed
    async with httpx.AsyncClient(base_url=AUTH_URL) as http:
        info = await _validate(http, credentials.access_token)  # ty: ignore[invalid-argument-type]
    if info is None:
        err = f'session expired. run: {__appname__} --login'
        raise AuthError(err)
    return info


async def show_account_info() -> int:
    print(format_account(await account_info()))
    return 0


@dataclass
class AccountInfo:
    id: int
    account: str
    permission: str
    token_expires: str


def format_account(info: dict) -> AccountInfo:
    hours, seconds = divmod(info['expires_in'], 3600)
    minutes = seconds // 60
    return AccountInfo(
        account=info['login'],
        id=info['user_id'],
        permission=', '.join(info.get('scopes') or []) or 'none',
        token_expires=f'in {hours}h {minutes:02d}m',
    )


async def load_session() -> Credentials:
    """Users: token saved by --login, refreshed if needed."""
    try:
        tokens = json.loads(TOKEN_FILE.read_text())
    except FileNotFoundError:
        err = f'not logged in. run: {__appname__} --login'
        raise AuthError(err) from None

    async with httpx.AsyncClient(base_url=AUTH_URL) as http:
        info = await _validate(http, tokens['access_token'])
        if info is None:
            r = await http.post(
                '/token',
                data={
                    'client_id': CLIENT_ID,
                    'grant_type': 'refresh_token',
                    'refresh_token': tokens['refresh_token'],
                },
            )
            if r.status_code in (400, 401):
                err = f'session expired. run: {__appname__} --login'
                raise AuthError(err)
            r.raise_for_status()
            tokens = r.json()
            _save(tokens)
            info = await _validate(http, tokens['access_token'])
            if info is None:
                err = f'login failed. run: {__appname__} --login'
                raise AuthError(err)

    return _credentials(tokens['access_token'], info)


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


async def load_credentials(env: str | None = None) -> Credentials:
    load_envs(env)
    token = os.getenv('TWITCH_ACCESS_TOKEN')

    if os.getenv('TWITCH_FAKE'):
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

    return await load_session()


def load_envs(filepath: str | None = None) -> None:
    """Load envs from filepath, only if one is provided."""
    if not filepath:
        return

    envfilepath = Path(filepath).expanduser()
    if not envfilepath.exists():
        err = f'{envfilepath=!s} not found'
        raise EnvValidationError(err)
    if not envfilepath.is_file():
        err = f'{envfilepath=!s} is not a file'
        raise EnvValidationError(err)

    log.info(f'env: loading envs from {envfilepath=!s}')
    load_dotenv(dotenv_path=envfilepath)
