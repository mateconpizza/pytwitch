# twitch/options.py

from __future__ import annotations

import secrets
import string
from dataclasses import dataclass
from dataclasses import fields
from dataclasses import is_dataclass
from datetime import UTC
from datetime import datetime
from enum import Enum
from enum import StrEnum
from enum import auto
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Any

from pyselector.colors import Color
from pyselector.markup import PangoSpan

from twitch import models
from twitch.api_test import FIXTURES
from twitch.constants import LIVE_ICON
from twitch.models import EXCLUDED_FIELDS

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Collection
    from collections.abc import Mapping


class MenuNavigation(Enum):
    BACK = auto()


MenuResult = int | MenuNavigation


class StreamAction(StrEnum):
    PLAY = 'play'
    GAME = 'game'
    CLIPS = 'clips'
    VIDEOS = 'videos'
    INFO = 'info'
    CHAT = 'chat'
    SAVE = 'save'
    DEL = 'del'
    QUIT = 'quit'
    OPEN = 'open'
    PRINT = 'print'
    BACK = 'back'


class BrowseAction(StrEnum):
    STREAMS = 'streams'
    CHANNELS = 'channels'
    CHANNELS_AND_STREAMS = 'channels_streams'
    GAMES = 'games'
    TOP_STREAMS = 'top_streams'
    TOP_GAMES = 'top_games'
    QUERY_CHANNEL = 'search_channel'
    QUERY_GAME = 'search_game'
    LOCAL_CHANNELS = 'local_channels'
    ACCOUNT = 'account'


class AccountAction(StrEnum):
    CONNECT = 'connect'
    DISCONNECT = 'disconnect'
    SHOW = 'show'
    BACK = 'back'


@dataclass(frozen=True, slots=True)
class MenuEntry:
    label: str
    value: str


@dataclass(frozen=True, slots=True)
class MenuOption:
    action: StreamAction | BrowseAction | AccountAction
    label: str
    description: str


STREAM_OPTIONS = (
    MenuOption(StreamAction.PLAY, 'Play', 'play stream with mpv'),
    MenuOption(StreamAction.GAME, 'Game', 'browse streams from this game'),
    MenuOption(StreamAction.CLIPS, 'Clips', "show stream's clips"),
    MenuOption(StreamAction.VIDEOS, 'Videos', "show stream's videos"),
    MenuOption(StreamAction.INFO, 'Info', 'stream information'),
    MenuOption(StreamAction.OPEN, 'Open', 'open channel in the browser'),
    MenuOption(StreamAction.SAVE, 'Save', 'save channel as local'),
    MenuOption(StreamAction.DEL, 'Delete', 'delete local channel'),
    MenuOption(StreamAction.CHAT, 'Chat', 'launch chat'),
    MenuOption(StreamAction.BACK, 'Back', 'return to the previous menu'),
    MenuOption(StreamAction.PRINT, 'Print', 'pretty print item'),
    MenuOption(StreamAction.QUIT, 'Quit', 'quit'),
)


BROWSE_OPTIONS = (
    MenuOption(BrowseAction.STREAMS, 'Followed Streams', 'show live streams from followed channels'),
    MenuOption(BrowseAction.GAMES, 'Followed Games', 'show games with their live streams'),
    MenuOption(BrowseAction.CHANNELS, 'Followed Channels', 'show all channels you follow'),
    MenuOption(BrowseAction.CHANNELS_AND_STREAMS, 'Channels and Streams', 'show channels with their live status'),
    MenuOption(BrowseAction.LOCAL_CHANNELS, 'Local Channels', 'show channels saved locally'),
    MenuOption(BrowseAction.TOP_STREAMS, 'Top Streams', 'show popular live streams'),
    MenuOption(BrowseAction.TOP_GAMES, 'Top Games', 'show popular games'),
    MenuOption(BrowseAction.QUERY_CHANNEL, 'Search Channel', 'find channels by name'),
    MenuOption(BrowseAction.QUERY_GAME, 'Search Game', 'find games and categories'),
    MenuOption(BrowseAction.ACCOUNT, 'Twitch Account', 'Twitch account'),
)


ACCOUNT_OPTIONS = (
    MenuOption(
        AccountAction.SHOW,
        'Information',
        'view connected account and authorization details',
    ),
    MenuOption(AccountAction.CONNECT, 'Connect ', 'authorize your Twitch account'),
    MenuOption(AccountAction.DISCONNECT, 'Disconnect ', 'remove your saved account authorization'),
    MenuOption(AccountAction.BACK, 'Back', 'return to the previous menu'),
)


def format_option(option: MenuOption, *, padding: int = 8, markup: bool = False, ansi: bool = False) -> str:
    label = PangoSpan(
        f'{option.label:<{padding}}',
        weight='bold',
        foreground=Color.cyan(),
        fg_ansi='cyan',
        markup=markup,
        ansi=ansi,
    )

    description = PangoSpan(
        option.description,
        foreground=Color.yellow(),
        fg_ansi='yellow',
        markup=markup,
        ansi=ansi,
    )

    return f'  {label}  {description}'


class DevAction(StrEnum):
    SAVE_JSON = 'save-as-json'
    SAVE_JSON_DATE = 'save-as-json-with-date'
    PRINT_JSON = 'print-as-json'


@dataclass(frozen=True, slots=True)
class DevOption:
    action: DevAction
    markup: bool
    ansi: bool

    def __str__(self) -> str:
        d = PangoSpan(
            'dev',
            foreground=Color.yellow(),
            fg_ansi='yellow',
            weight='bold',
            size='large',
            markup=self.markup,
            ansi=self.ansi,
        )
        a = PangoSpan(
            self.action,
            foreground=Color.dark_cyan(),
            fg_ansi='dark_cyan',
            weight='bold',
            size='large',
            markup=self.markup,
            ansi=self.ansi,
        )
        icon = PangoSpan(
            LIVE_ICON,
            foreground='orange',
            fg_ansi='yellow',
            size='large',
            markup=self.markup,
            ansi=self.ansi,
        )
        return f'{d} {icon} {a}'


def random_string(length: int) -> str:
    chars = string.ascii_letters + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))


def ensure_json(path: Path) -> Path:
    return path if path.suffix.lower() == '.json' else path.with_suffix('.json')


class Dev(dict[str, DevOption]):
    """Dev entries that can be merged into any menu's items."""

    def __init__(self, markup: bool, ansi: bool) -> None:
        super().__init__({f'dev:{a}': DevOption(a, markup, ansi) for a in DevAction})

    @staticmethod
    def run(action: DevAction, items: Mapping[str, Any]) -> None:
        text = models.to_json(items, exclude=DevOption)
        match action:
            case DevAction.SAVE_JSON:
                name = ask_filename()
                filename = FIXTURES / name
                filename = ensure_json(filename)

                filename.parent.mkdir(parents=True, exist_ok=True)
                filename.write_text(text, encoding='utf-8')
                print('saved at:', filename)  # noqa: T201
            case DevAction.SAVE_JSON_DATE:
                name = ask_filename()
                filename = FIXTURES / f'{datetime.now(UTC):%Y-%m-%d}_{name}_{random_string(8)}.json'

                filename.parent.mkdir(parents=True, exist_ok=True)
                filename.write_text(text, encoding='utf-8')
                print('saved at:', filename)  # noqa: T201
            case DevAction.PRINT_JSON:
                print(text)  # noqa: T201


def ask_filename() -> Path:
    filename = input('filename (no ext): ').strip()
    if not filename:
        err = 'filename cannot be empty'
        raise ValueError(err)
    return Path(filename.replace(' ', '-'))


def dataclass_to_menu_options(
    instance: Any,
    action: StreamAction | BrowseAction | AccountAction,
    labels: Mapping[str, str] | None = None,
    exclude: Collection[str] = EXCLUDED_FIELDS,
    formatter: Callable[[Any], str] = str,
) -> dict[str, MenuOption]:
    if not is_dataclass(instance) or isinstance(instance, type):
        err = 'expected a dataclass instance'
        raise TypeError(err)

    labels = labels or {}

    return {
        f.name: MenuOption(
            action=action,
            label=labels.get(f.name, f.name.replace('_', ' ').capitalize()),
            description=formatter(getattr(instance, f.name)),
        )
        for f in fields(instance)
        if f.name not in exclude
    }
