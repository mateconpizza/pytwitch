# twitch/sqlite/sqlite.py

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from twitch.constants import APP_HOME
from twitch.constants import IS_TESTING
from twitch.models.local import LocalFollowedChannel
from twitch.models.local import LocalGameFollowed

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


log = logging.getLogger(__name__)

PATH = APP_HOME / ('fake.db' if IS_TESTING else 'twitch.db')


class Table(StrEnum):
    CHANNELS = 'channels'
    GAMES = 'games'


# primary key column of each table, so SQL is never built from user input
_KEY: dict[Table, str] = {Table.CHANNELS: 'broadcaster_id', Table.GAMES: 'id'}


@contextmanager
def connect(filepath: Path) -> Generator[sqlite3.Cursor, None, None]:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    filepath.touch(mode=0o600, exist_ok=True)

    connection = sqlite3.connect(filepath)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    try:
        cursor = connection.cursor()
        init_schema(cursor)
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE accounts (
    id            TEXT PRIMARY KEY,
    login         TEXT NOT NULL,
    access_token  TEXT NOT NULL,
    refresh_token TEXT NOT NULL
);

-- single row: which account is active
CREATE TABLE state (
    id             INTEGER PRIMARY KEY CHECK (id = 1),
    active_account TEXT REFERENCES accounts (id) ON DELETE SET NULL
);
INSERT INTO state (id) VALUES (1);

CREATE TABLE channels (
    account_id        TEXT NOT NULL REFERENCES accounts (id) ON DELETE CASCADE,
    broadcaster_id    TEXT NOT NULL,
    broadcaster_login TEXT NOT NULL,
    broadcaster_name  TEXT NOT NULL,
    followed_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    hidden            INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0, 1)),
    PRIMARY KEY (account_id, broadcaster_id)
) WITHOUT ROWID;

CREATE TABLE games (
    account_id  TEXT NOT NULL REFERENCES accounts (id) ON DELETE CASCADE,
    id          TEXT NOT NULL,
    name        TEXT NOT NULL,
    box_art_url TEXT,
    igdb_id     TEXT,
    followed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    hidden      INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0, 1)),
    PRIMARY KEY (account_id, id)
) WITHOUT ROWID;
"""


def init_schema(cur: sqlite3.Cursor) -> None:
    if cur.execute('PRAGMA user_version').fetchone()[0] >= SCHEMA_VERSION:
        return
    cur.executescript(SCHEMA)
    cur.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')


def init_test_data() -> None:
    if not IS_TESTING:
        return

    with connect(PATH) as cur:
        if get_account(cur, '112233'):
            return

        add_account(
            cur,
            user_id='112233',
            login='acc1',
            access_token='fake-access-token',  # noqa: S106
            refresh_token='fake-refresh-token',  # noqa: S106
        )


def _hidden(hidden: bool | None) -> int | None:
    return None if hidden is None else int(hidden)


def add_channel(cur: sqlite3.Cursor, account_id: str, channel: LocalFollowedChannel) -> None:
    """Follow a channel. Following again updates its names and unhides it."""
    cur.execute(
        """
        INSERT INTO channels (account_id, broadcaster_id, broadcaster_login, broadcaster_name, followed_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (account_id, broadcaster_id) DO UPDATE SET
            broadcaster_login = excluded.broadcaster_login,
            broadcaster_name  = excluded.broadcaster_name,
            hidden            = 0
        """,
        (
            account_id,
            channel.broadcaster_id,
            channel.broadcaster_login,
            channel.broadcaster_name,
            channel.followed_at,
        ),
    )


def add_game(cur: sqlite3.Cursor, account_id: str, game: LocalGameFollowed) -> None:
    """Follow a game. Following again updates its data and unhides it."""
    log.debug('adding game: account_id=%s game_id=%s name=%r', account_id, game.id, game.name)

    result = cur.execute(
        """
        INSERT INTO games (account_id, id, name, box_art_url, igdb_id, followed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (account_id, id) DO UPDATE SET
            name        = excluded.name,
            box_art_url = excluded.box_art_url,
            igdb_id     = excluded.igdb_id,
            hidden      = 0
        """,
        (
            account_id,
            game.id,
            game.name,
            game.box_art_url,
            game.igdb_id,
            game.followed_at,
        ),
    )
    log.debug('add_game affected rows: %d', result.rowcount)


def add_account(
    cur: sqlite3.Cursor,
    user_id: str,
    login: str,
    access_token: str,
    refresh_token: str,
    *,
    make_active: bool = True,
) -> None:
    """Save an account, or refresh the data of an existing one."""
    cur.execute(
        """
        INSERT INTO accounts (id, login, access_token, refresh_token)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (id) DO UPDATE SET
            login         = excluded.login,
            access_token  = excluded.access_token,
            refresh_token = excluded.refresh_token
        """,
        (
            user_id,
            login,
            access_token,
            refresh_token,
        ),
    )
    if make_active:
        cur.execute('UPDATE state SET active_account = ?', (user_id,))


@dataclass(frozen=True)
class Account:
    id: str
    login: str
    access_token: str
    refresh_token: str


def list_accounts(cur: sqlite3.Cursor) -> list[tuple[str, str]]:
    """(user_id, login) of every saved account, without tokens."""
    rows = cur.execute('SELECT id, login FROM accounts ORDER BY login COLLATE NOCASE').fetchall()
    return [(row['id'], row['login']) for row in rows]


def active_id(cur: sqlite3.Cursor) -> str | None:
    """ID of the active account, or None if nobody is logged in."""
    row = cur.execute('SELECT active_account FROM state WHERE id = 1').fetchone()
    return row[0] if row else None


def set_active(cur: sqlite3.Cursor, user_id: str | None) -> None:
    cur.execute(
        'UPDATE state SET active_account = ? WHERE id = 1',
        (user_id,),
    )


def delete_account(cur: sqlite3.Cursor, user_id: str) -> bool:
    cur.execute('DELETE FROM accounts WHERE id = ?', (user_id,))
    return cur.rowcount > 0


def update_account_tokens(cur: sqlite3.Cursor, user_id: str, access_token: str, refresh_token: str) -> bool:
    cur.execute(
        """
        UPDATE accounts
        SET access_token = ?, refresh_token = ?
        WHERE id = ?
        """,
        (
            access_token,
            refresh_token,
            user_id,
        ),
    )
    return cur.rowcount > 0


def list_channels(cur: sqlite3.Cursor, account_id: str, *, hidden: bool | None = False) -> list[LocalFollowedChannel]:
    """hidden=False: visible only, True: hidden only, None: all."""
    h = _hidden(hidden)
    rows = cur.execute(
        """
        SELECT broadcaster_id, broadcaster_login, broadcaster_name, followed_at
        FROM channels
        WHERE account_id = ? AND (? IS NULL OR hidden = ?)
        ORDER BY broadcaster_name COLLATE NOCASE
        """,
        (
            account_id,
            h,
            h,
        ),
    ).fetchall()
    return [LocalFollowedChannel(**row) for row in rows]


def list_games(cur: sqlite3.Cursor, account_id: str, *, hidden: bool | None = False) -> list[LocalGameFollowed]:
    h = _hidden(hidden)
    rows = cur.execute(
        """
        SELECT id, name, box_art_url, followed_at, igdb_id
        FROM games
        WHERE account_id = ? AND (? IS NULL OR hidden = ?)
        ORDER BY name COLLATE NOCASE
        """,
        (
            account_id,
            h,
            h,
        ),
    ).fetchall()
    return [LocalGameFollowed(**row) for row in rows]


def get_account(cur: sqlite3.Cursor, user_id: str) -> Account | None:
    row = cur.execute(
        'SELECT id, login, access_token, refresh_token FROM accounts WHERE id = ?',
        (user_id,),
    ).fetchone()
    return Account(**row) if row else None


def get_active_account(cur: sqlite3.Cursor) -> Account | None:
    row = cur.execute(
        """
        SELECT a.id, a.login, a.access_token, a.refresh_token
        FROM state s JOIN accounts a ON a.id = s.active_account
        """
    ).fetchone()
    return Account(**row) if row else None


def is_followed(
    cur: sqlite3.Cursor,
    table: Table,
    account_id: str,
    item_id: str,
    *,
    hidden: bool | None = None,
) -> bool:
    """hidden=None: followed, hidden or not. False: only visible. True: only hidden."""
    h = _hidden(hidden)
    row = cur.execute(
        f'SELECT 1 FROM {table} WHERE account_id = ? AND {_KEY[table]} = ? AND (? IS NULL OR hidden = ?)',  # noqa: S608
        (
            account_id,
            str(item_id),
            h,
            h,
        ),
    ).fetchone()
    return row is not None


def set_hidden(cur: sqlite3.Cursor, table: Table, account_id: str, item_id: str, *, hidden: bool = True) -> bool:
    """Hide (or unhide) a followed item. Returns False if it isn't followed."""
    cur.execute(
        f'UPDATE {table} SET hidden = ? WHERE account_id = ? AND {_KEY[table]} = ?',  # noqa: S608
        (
            int(hidden),
            account_id,
            str(item_id),
        ),
    )
    return cur.rowcount > 0
