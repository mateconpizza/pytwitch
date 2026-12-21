# twitch/opts.py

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

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import models
from twitch.api_test import FIXTURES
from twitch.constants import Icons

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Collection
    from collections.abc import Mapping

    from pyselector.interfaces import MenuInterface


menu_interface: MenuInterface | None = None

LINE_SEP = Icons.LIGHT_HORIZONTAL


class MenuNavigation(Enum):
    BACK = auto()
    QUIT = auto()


MenuResult = int | MenuNavigation


@dataclass(frozen=True, slots=True)
class RenderOpts:
    markup: bool = False
    ansi: bool = False

    def __post_init__(self) -> None:
        if self.markup and self.ansi:
            err = 'markup and ansi are mutually exclusive'
            raise ValueError(err)


class NavigationAction(StrEnum):
    BACK = 'back'
    QUIT = 'quit'


class StreamAction(StrEnum):
    PLAY = 'play'
    CLIPS = 'clips'
    VIDEOS = 'videos'
    INFO = 'info'
    CHAT = 'chat'
    FOLLOW = 'follow'
    UNFOLLOW = 'unfollow'
    GAME = 'game'
    OPEN = 'open'
    UPCOMING = 'upcoming'


class MediaAction(StrEnum):
    CLIPS = 'clips'
    VIDEOS = 'videos'
    INFO = 'info'


class FollowAction(StrEnum):
    FOLLOW = 'FOLLOW'
    UNFOLLOW = 'UNFOLLOW'


class BrowseAction(StrEnum):
    STREAMS = 'streams'
    CHANNELS = 'channels'
    CHANNELS_AND_STREAMS = 'channels_streams'
    UPCOMING_STREAMS = 'upcoming'
    GAMES = 'games'
    TOP_STREAMS = 'top_streams'
    TOP_GAMES = 'top_games'
    QUERY_CHANNEL = 'search_channel'
    QUERY_GAME = 'search_game'
    LOCAL_CHANNELS = 'local_channels'
    SEP = LINE_SEP
    ACCOUNT = 'account'


class AccountAction(StrEnum):
    CONNECT = 'connect'
    DISCONNECT = 'disconnect'
    SWITCH = 'change'
    SHOW = 'show'


class GameAction(StrEnum):
    LIVE = 'live-streams'
    CLIPS = 'clips'
    VIDEOS = 'videos'
    UNFOLLOW = 'unfollow'
    FOLLOW = 'follow'


class EventAction(StrEnum):
    SET_REMINDER = 'set_reminder'
    REMOVE_REMINDER = 'remove_reminder'


class DevAction(StrEnum):
    SEP = LINE_SEP
    SAVE_JSON = 'save-as-json'
    SAVE_JSON_DATE = 'save-as-json-with-date'
    PRINT_JSON = 'print-as-json'
    PRINT_TYPE = 'print-type'

    @property
    def display(self) -> tuple[str, str, ColorName]:
        return {
            self.SEP: (LINE_SEP, LINE_SEP * 20, ColorName.GREY),
            self.SAVE_JSON: ('↓', 'SAVE JSON', ColorName.DARK_CYAN),
            self.SAVE_JSON_DATE: ('↓', 'SAVE JSON + DATE', ColorName.DARK_CYAN),
            self.PRINT_JSON: ('≡', 'PRINT JSON', ColorName.GREEN),
            self.PRINT_TYPE: ('≡', 'PRINT TYPE', ColorName.GREEN),
        }[self]


class MenuOption(BaseModel, models.Renderable):
    model_config = ConfigDict(extra='ignore')

    action: StreamAction | BrowseAction | AccountAction | DevAction | GameAction | EventAction | NavigationAction
    label: str
    description: str
    label_color: ColorName = ColorName.CYAN
    desc_color: ColorName = ColorName.DARK_MAGENTA
    render: RenderOpts = Field(default_factory=RenderOpts, exclude=True)

    @property
    def is_separator(self) -> bool:
        return self.action == LINE_SEP


STREAM_OPTIONS = (
    MenuOption(
        action=StreamAction.PLAY,
        label='Play',
        description='Play stream with mpv',
    ),
    MenuOption(
        action=StreamAction.GAME,
        label='Game',
        description='Browse streams in this category',
    ),
    MenuOption(
        action=StreamAction.CLIPS,
        label='Clips',
        description='Browse clips from this channel',
    ),
    MenuOption(
        action=StreamAction.VIDEOS,
        label='Videos',
        description='Browse videos from this channel',
    ),
    MenuOption(
        action=StreamAction.UPCOMING,
        label='Upcoming',
        description="Channel's upcoming streams",
    ),
    MenuOption(
        action=StreamAction.FOLLOW,
        label='Follow',
        description='Save channel to local list',
        label_color=ColorName.GREEN,
    ),
    MenuOption(
        action=StreamAction.UNFOLLOW,
        label='Unfollow',
        description='Remove channel from local list',
        label_color=ColorName.DARK_RED,
    ),
    MenuOption(
        action=StreamAction.INFO,
        label='Info',
        description='Stream and channel details',
        label_color=ColorName.DARK_CYAN,
    ),
    MenuOption(
        action=StreamAction.OPEN,
        label='Open',
        description='Open channel page in browser',
        label_color=ColorName.DARK_CYAN,
    ),
    MenuOption(
        action=StreamAction.CHAT,
        label='Chat',
        description='Open channel chat in browser',
        label_color=ColorName.DARK_CYAN,
    ),
    MenuOption(
        action=NavigationAction.BACK,
        label='Back',
        description='Return to the previous menu',
        label_color=ColorName.LIGHT_GREY,
    ),
    MenuOption(
        action=NavigationAction.QUIT,
        label='Quit',
        description='Exit',
        label_color=ColorName.LIGHT_GREY,
    ),
)


BROWSE_OPTIONS = (
    MenuOption(
        action=BrowseAction.STREAMS,
        label='Followed Streams',
        description='Live streams from followed channels',
    ),
    MenuOption(
        action=BrowseAction.CHANNELS,
        label='Followed Channels',
        description='All channels you follow',
    ),
    MenuOption(
        action=BrowseAction.GAMES,
        label='Followed Games',
        description='Games with their live streams',
    ),
    MenuOption(
        action=BrowseAction.LOCAL_CHANNELS,
        label='Local Channels',
        description='Channels saved locally',
    ),
    MenuOption(
        action=BrowseAction.UPCOMING_STREAMS,
        label='Upcoming Streams',
        description='Upcoming streams from followed channels',
    ),
    MenuOption(
        action=BrowseAction.CHANNELS_AND_STREAMS,
        label='Streams and Local',
        description='Channels with their live status',
    ),
    MenuOption(
        action=BrowseAction.SEP,
        label=LINE_SEP,
        description=LINE_SEP,
        label_color=ColorName.GREY,
        desc_color=ColorName.GREY,
    ),
    MenuOption(
        action=BrowseAction.TOP_STREAMS,
        label='Top Streams',
        description='Popular live streams',
    ),
    MenuOption(
        action=BrowseAction.TOP_GAMES,
        label='Top Games',
        description='Popular games',
    ),
    MenuOption(
        action=BrowseAction.QUERY_CHANNEL,
        label='Search Channel',
        description='Find channels by name',
    ),
    MenuOption(
        action=BrowseAction.QUERY_GAME,
        label='Search Game',
        description='Find games and categories',
    ),
    MenuOption(
        action=BrowseAction.SEP,
        label=LINE_SEP,
        description=LINE_SEP,
        label_color=ColorName.GREY,
        desc_color=ColorName.GREY,
    ),
    MenuOption(
        action=BrowseAction.ACCOUNT,
        label='Twitch Account',
        description='Manage your connected Twitch account',
    ),
)


ACCOUNT_OPTIONS = (
    MenuOption(
        action=AccountAction.SHOW,
        label='Information',
        description='View connected account and authorization details',
    ),
    MenuOption(
        action=AccountAction.CONNECT,
        label='Add Account',
        description='Authorize a Twitch account',
        label_color=ColorName.GREEN,
    ),
    MenuOption(
        action=AccountAction.DISCONNECT,
        label='Disconnect',
        description='Remove your saved account authorization',
        label_color=ColorName.RED,
    ),
    MenuOption(
        action=AccountAction.SWITCH,
        label='Switch',
        description='Switch to another account',
        label_color=ColorName.DARK_CYAN,
    ),
    MenuOption(
        action=NavigationAction.BACK,
        label='Back',
        description='Return to the previous menu',
        label_color=ColorName.LIGHT_GREY,
    ),
    MenuOption(
        action=NavigationAction.QUIT,
        label='Quit',
        description='Exit',
        label_color=ColorName.LIGHT_GREY,
    ),
)


DEV_OPTIONS = (
    MenuOption(
        action=DevAction.SEP,
        label=DevAction.SEP,
        description='',
        label_color=ColorName.GREY,
        desc_color=ColorName.GREY,
    ),
    MenuOption(
        action=DevAction.PRINT_JSON,
        label='PRINT',
        description='Print as JSON',
        label_color=ColorName.DARK_YELLOW,
    ),
    MenuOption(
        action=DevAction.PRINT_TYPE,
        label='TYPE',
        description='Print object type',
        label_color=ColorName.DARK_YELLOW,
    ),
    MenuOption(
        action=DevAction.SAVE_JSON,
        label='JSON',
        description='Save as JSON',
        label_color=ColorName.DARK_YELLOW,
    ),
    MenuOption(
        action=DevAction.SAVE_JSON_DATE,
        label='JSON',
        description='Save as JSON with date',
        label_color=ColorName.DARK_YELLOW,
    ),
)


GAME_OPTIONS = (
    MenuOption(
        action=GameAction.LIVE,
        label='Live Streams',
        description='Browse live streams from this game',
    ),
    MenuOption(
        action=GameAction.CLIPS,
        label='Clips',
        description='Browse clips from this game',
        label_color=ColorName.DARK_YELLOW,
    ),
    MenuOption(
        action=GameAction.VIDEOS,
        label='Videos/VODs',
        description='Browse videos from this game',
        label_color=ColorName.DARK_YELLOW,
    ),
    MenuOption(
        action=GameAction.FOLLOW,
        label='Follow',
        description='Follow this game',
        label_color=ColorName.GREEN,
    ),
    MenuOption(
        action=GameAction.UNFOLLOW,
        label='Unfollow',
        description='Unfollow this game',
        label_color=ColorName.RED,
    ),
    MenuOption(
        action=NavigationAction.BACK,
        label='Back',
        description='Return to the previous menu',
        label_color=ColorName.LIGHT_GREY,
    ),
    MenuOption(
        action=NavigationAction.QUIT,
        label='Quit',
        description='Exit',
        label_color=ColorName.LIGHT_GREY,
    ),
)

EVENT_OPTIONS = (
    MenuOption(
        action=EventAction.SET_REMINDER,
        label='Set reminder',
        description='Notify when this stream goes live',
    ),
    MenuOption(
        action=EventAction.REMOVE_REMINDER,
        label='Remove reminder',
        description='Stop notifications for this event',
    ),
)


def format_option(opt: MenuOption, *, render: RenderOpts, padding: int = 8, desc_width: int = 0) -> str:
    option = opt.model_copy(update={'render': render})

    if opt.is_separator:
        label_text, desc_text = LINE_SEP * padding, LINE_SEP * desc_width
    else:
        label_text, desc_text = f'{opt.label:<{padding}}', opt.description

    label = option._span(
        label_text.capitalize(),
        weight=PangoMarkup.Weight.BOLD,
        foreground=opt.label_color,
    )
    description = option._span(
        desc_text,
        foreground=opt.desc_color,
    )

    return f'{label}  {description}'


class FollowMenuOption(BaseModel, models.Renderable):
    model_config = ConfigDict(frozen=True, extra='ignore')

    action: FollowAction
    render: RenderOpts = Field(default_factory=RenderOpts, exclude=True)

    def __str__(self) -> str:
        symbol, color = {
            FollowAction.FOLLOW: ('+', ColorName.GREEN),
            FollowAction.UNFOLLOW: ('-', ColorName.RED),
        }[self.action]

        icon = self._span(
            symbol,
            foreground=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
        )

        label = self._span(
            self.action.value,
            foreground=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
        )

        return f'{icon} {label}'


class DevOption(BaseModel, models.Renderable):
    model_config = ConfigDict(frozen=True, extra='ignore')

    action: DevAction
    render: RenderOpts = Field(exclude=True)

    def __str__(self) -> str:
        symbol, label, color = self.action.display
        icon = self._span(
            symbol,
            foreground=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
        )
        action = self._span(
            label,
            foreground=color,
            weight=PangoMarkup.Weight.BOLD,
        )
        return f'{icon} {action}'


def random_string(length: int) -> str:
    chars = string.ascii_letters + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))


def ensure_json(path: Path) -> Path:
    return path if path.suffix.lower() == '.json' else path.with_suffix('.json')


class Dev(dict[str, DevOption]):
    """Dev entries that can be merged into any menu's items."""

    def __init__(self, r: RenderOpts) -> None:
        super().__init__({f'dev:{a}': DevOption(action=a, render=r) for a in DevAction})

    @staticmethod
    def run(action: DevAction, items: Mapping[str, Any]) -> None:
        text = models.to_json(items, exclude=DevOption)
        match action:
            case DevAction.SAVE_JSON:
                name = ask_filename()
                if not name:
                    return
                filename = FIXTURES / name
                filename = ensure_json(filename)

                filename.parent.mkdir(parents=True, exist_ok=True)
                filename.write_text(text, encoding='utf-8')
                print('saved at:', filename)  # noqa: T201
            case DevAction.SAVE_JSON_DATE:
                name = ask_filename()
                if not name:
                    return
                filename = FIXTURES / f'{datetime.now(UTC):%Y-%m-%d}_{name}_{random_string(8)}.json'

                filename.parent.mkdir(parents=True, exist_ok=True)
                filename.write_text(text, encoding='utf-8')
                print('saved at:', filename)  # noqa: T201
            case DevAction.PRINT_JSON:
                print(text)  # noqa: T201
            case DevAction.PRINT_TYPE:
                for key, value in items.items():
                    print(f'{key:<22}: {type(value).__module__}.{type(value).__qualname__}')  # noqa: T201


def ask_filename() -> Path | None:
    if not menu_interface:
        err = 'menu interface not set'
        raise ValueError(err)

    filename = menu_interface.input(
        'filename: ',
        mesg='> save as JSON file',
    )
    if not filename:
        return None

    return Path(filename.replace(' ', '-'))


def model_to_menu_opts(
    instance: Any,
    action: StreamAction | BrowseAction | AccountAction,
    labels: Mapping[str, str] | None = None,
    exclude: Collection[str] = (),
    formatter: Callable[[Any], str] = str,
) -> dict[str, MenuOption]:
    excluded = set(exclude)

    if isinstance(instance, BaseModel):
        names = (
            name
            for name, field in type(instance).model_fields.items()
            if field.exclude is not True and name not in excluded
        )
    elif is_dataclass(instance) and not isinstance(instance, type):
        names = (field.name for field in fields(instance) if field.name not in excluded)
    else:
        err = 'expected a dataclass or pydantic model instance'
        raise TypeError(err)

    labels = labels or {}

    return {
        name: MenuOption(
            action=action,
            label=labels.get(name, name.replace('_', ' ').capitalize()),
            description=formatter(getattr(instance, name)),
        )
        for name in names
    }
