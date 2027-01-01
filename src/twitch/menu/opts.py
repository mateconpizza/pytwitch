# twitch/menu/opts.py

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field
from dataclasses import fields
from dataclasses import is_dataclass
from dataclasses import replace
from typing import TYPE_CHECKING
from typing import Any
from typing import TypeVar

from pydantic import BaseModel
from pyselector import colors

from twitch import constants
from twitch import models
from twitch.menu import action

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Collection
    from collections.abc import Iterable
    from collections.abc import Mapping

T = TypeVar('T')

LINE_SEP = constants.Icons.LIGHT_HORIZONTAL


@dataclass(frozen=True)
class Render:
    mode: colors.ColorMode = colors.ColorMode.NONE

    @property
    def color(self) -> bool:
        return self.mode != colors.ColorMode.NONE


@dataclass(slots=True)
class Option(models.Renderable):
    action: Any
    label: str
    description: str = ''
    label_color: colors.ColorName = colors.ColorName.CYAN
    desc_color: colors.ColorName = colors.ColorName.DARK_MAGENTA
    render: Render = field(default_factory=Render)

    @property
    def is_separator(self) -> bool:
        return self.action == LINE_SEP


_NAVIGATION = (
    Option(
        action=action.Navigation.SEP,
        label=LINE_SEP,
        description=LINE_SEP,
        label_color=colors.ColorName.GREY,
        desc_color=colors.ColorName.GREY,
    ),
    Option(
        action=action.Navigation.BACK,
        label='Back',
        description='Return to the previous menu',
        label_color=colors.ColorName.LIGHT_GREY,
    ),
    Option(
        action=action.Navigation.QUIT,
        label='Quit',
        description='Exit',
        label_color=colors.ColorName.LIGHT_GREY,
    ),
)


STREAM = (
    Option(
        action=action.Stream.PLAY,
        label='Play',
        description='Play stream with mpv',
    ),
    Option(
        action=action.Stream.GAME,
        label='Game',
        description='Browse streams in this category',
    ),
    Option(
        action=action.Stream.CLIPS,
        label='Clips',
        description='Browse clips from this channel',
    ),
    Option(
        action=action.Stream.VIDEOS,
        label='Videos',
        description='Browse videos from this channel',
    ),
    Option(
        action=action.Stream.UPCOMING,
        label='Upcoming',
        description="Channel's upcoming streams",
    ),
    Option(
        action=action.Stream.FOLLOW,
        label='Follow',
        description='Save channel to local list',
        label_color=colors.ColorName.GREEN,
    ),
    Option(
        action=action.Stream.UNFOLLOW,
        label='Unfollow',
        description='Remove channel from local list',
        label_color=colors.ColorName.DARK_RED,
    ),
    Option(
        action=action.Stream.INFO,
        label='Info',
        description='Stream and channel details',
        label_color=colors.ColorName.DARK_CYAN,
    ),
    Option(
        action=action.Stream.OPEN,
        label='Open',
        description='Open channel page in browser',
        label_color=colors.ColorName.DARK_CYAN,
    ),
    Option(
        action=action.Stream.CHAT,
        label='Chat',
        description='Open channel chat in browser',
        label_color=colors.ColorName.DARK_CYAN,
    ),
    *_NAVIGATION,
)


BROWSE = (
    Option(
        action=action.Browse.STREAMS,
        label='Followed Streams',
        description='Live streams from followed channels',
    ),
    Option(
        action=action.Browse.CHANNELS,
        label='Followed Channels',
        description='All channels you follow',
    ),
    Option(
        action=action.Browse.GAMES,
        label='Followed Games',
        description='Games with their live streams',
    ),
    Option(
        action=action.Browse.LOCAL_CHANNELS,
        label='Followed Local',
        description='Channels saved locally',
    ),
    Option(
        action=action.Browse.STREAMS_AND_LOCAL,
        label='All Streams',
        description='Live streams from followed and locally saved channels',
    ),
    Option(
        action=action.Browse.UPCOMING_STREAMS,
        label='Upcoming Streams',
        description='Upcoming streams from followed channels',
    ),
    Option(
        action=action.Browse.SEP,
        label=LINE_SEP,
        description=LINE_SEP,
        label_color=colors.ColorName.GREY,
        desc_color=colors.ColorName.GREY,
    ),
    Option(
        action=action.Browse.TOP_STREAMS,
        label='Top Streams',
        description='Popular live streams',
    ),
    Option(
        action=action.Browse.TOP_GAMES,
        label='Top Games',
        description='Popular games',
    ),
    Option(
        action=action.Browse.QUERY_CHANNEL,
        label='Search Channel',
        description='Find channels by name',
    ),
    Option(
        action=action.Browse.QUERY_GAME,
        label='Search Game',
        description='Find games and categories',
    ),
    Option(
        action=action.Browse.SEP,
        label=LINE_SEP,
        description=LINE_SEP,
        label_color=colors.ColorName.GREY,
        desc_color=colors.ColorName.GREY,
    ),
    Option(
        action=action.Browse.ACCOUNT,
        label='Twitch Account',
        description='Manage your connected Twitch account',
    ),
)


ACCOUNT = (
    Option(
        action=action.Account.SHOW,
        label='Information',
        description='View connected account and authorization details',
    ),
    Option(
        action=action.Account.CONNECT,
        label='Add Account',
        description='Authorize a Twitch account',
        label_color=colors.ColorName.GREEN,
    ),
    Option(
        action=action.Account.DISCONNECT,
        label='Disconnect',
        description='Remove your saved account authorization',
        label_color=colors.ColorName.RED,
    ),
    Option(
        action=action.Account.SWITCH,
        label='Switch',
        description='Switch to another account',
        label_color=colors.ColorName.DARK_CYAN,
    ),
    *_NAVIGATION,
)


GAMES = (
    Option(
        action=action.Game.LIVE,
        label='Live',
        description='Browse live streams from this game',
    ),
    Option(
        action=action.Game.CLIPS,
        label='Clips',
        description='Browse clips from this game',
        label_color=colors.ColorName.DARK_YELLOW,
    ),
    Option(
        action=action.Game.VIDEOS,
        label='Videos/VODs',
        description='Browse videos from this game',
        label_color=colors.ColorName.DARK_YELLOW,
    ),
    Option(
        action=action.Game.FOLLOW,
        label='Follow',
        description='Follow this game',
        label_color=colors.ColorName.GREEN,
    ),
    Option(
        action=action.Game.UNFOLLOW,
        label='Unfollow',
        description='Unfollow this game',
        label_color=colors.ColorName.RED,
    ),
    *_NAVIGATION,
)

EVENTS = (
    Option(
        action=action.Event.SET_REMINDER,
        label='Set reminder',
        description='Notify when this stream goes live',
    ),
    Option(
        action=action.Event.REMOVE_REMINDER,
        label='Remove reminder',
        description='Stop notifications for this event',
    ),
    Option(
        action=action.Event.HIDE,
        label='Hide events',
        description="Don't show channel's events",
    ),
    *_NAVIGATION,
)


CLIPS = (
    Option(
        action=action.Clip.PLAY,
        label='Play',
        description='Play clip with mpv',
    ),
    Option(
        action=action.Clip.CREATOR,
        label='Creator',
        description='Open clip creator menu',
    ),
    Option(
        action=action.Clip.BROADCASTER,
        label='Broadcaster',
        description='Open broadcaster channel menu',
    ),
    *_NAVIGATION,
)


def format_option(opt: Option, *, render: Render, padding: int = 8, desc_width: int = 0) -> str:
    option = replace(opt, render=render)

    if opt.is_separator:
        label_text, desc_text = LINE_SEP * padding, LINE_SEP * desc_width
    else:
        label_text, desc_text = f'{opt.label:<{padding}}', opt.description

    label = option._span(
        label_text,
        foreground=opt.label_color,
    )
    description = option._span(
        desc_text,
        foreground=opt.desc_color,
    )

    return f'{label}  {description}'


def index_of[T](items: Iterable[T], target: object, *, default: int = 0) -> int:
    """Position of `target` in `items` by identity, or `default` if it isn't there."""
    return next((i for i, item in enumerate(items) if item is target), default)


def model_to_menu_opts(
    instance: Any,
    action: action.Stream | action.Browse | action.Account,
    labels: Mapping[str, str] | None = None,
    exclude: Collection[str] = (),
    formatter: Callable[[Any], str] = str,
) -> dict[str, Option]:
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
        name: Option(
            action=action,
            label=labels.get(name, name.replace('_', ' ').capitalize()),
            description=formatter(getattr(instance, name)),
        )
        for name in names
    }
