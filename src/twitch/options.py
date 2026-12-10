# options.py

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from enum import StrEnum
from enum import auto

from pyselector.colors import Color
from pyselector.markup import PangoSpan


class MenuNavigation(Enum):
    BACK = auto()


MenuResult = int | MenuNavigation


class StreamAction(StrEnum):
    PLAY = 'play'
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
    TOP_STREAMS = 'top_streams'
    TOP_GAMES = 'top_games'
    QUERY_CHANNEL = 'search_channel'
    QUERY_GAME = 'search_game'
    LOCAL_CHANNELS = 'local_channels'


@dataclass(frozen=True, slots=True)
class MenuOption:
    action: StreamAction | BrowseAction
    label: str
    description: str


STREAM_OPTIONS = (
    MenuOption(StreamAction.PLAY, 'Play', 'play stream with mpv'),
    MenuOption(StreamAction.CLIPS, 'Clips', "show stream's clips"),
    MenuOption(StreamAction.VIDEOS, 'Videos', "show stream's videos"),
    MenuOption(StreamAction.INFO, 'Info', 'stream information'),
    MenuOption(StreamAction.OPEN, 'Open', 'open channel in the browser'),
    MenuOption(StreamAction.SAVE, 'Save', 'save channel as local'),
    MenuOption(StreamAction.DEL, 'Delete', 'delete local channel'),
    MenuOption(StreamAction.CHAT, 'Chat', 'launch chat'),
    MenuOption(StreamAction.BACK, 'Back', 'prompt for selection'),
    MenuOption(StreamAction.PRINT, 'Print', 'pretty print item'),
    MenuOption(StreamAction.QUIT, 'Quit', 'quit'),
)


BROWSE_OPTIONS = (
    MenuOption(BrowseAction.STREAMS, 'Followed Streams', 'show live streams from followed channels'),
    MenuOption(BrowseAction.CHANNELS, 'Followed Channels', 'show all channels you follow'),
    MenuOption(BrowseAction.CHANNELS_AND_STREAMS, 'Channels and Streams', 'show channels with their live status'),
    MenuOption(BrowseAction.LOCAL_CHANNELS, 'Local Channels', 'show channels saved locally'),
    MenuOption(BrowseAction.TOP_STREAMS, 'Top Streams', 'show popular live streams'),
    MenuOption(BrowseAction.TOP_GAMES, 'Top Games', 'show popular games'),
    MenuOption(BrowseAction.QUERY_CHANNEL, 'Search Channel', 'find channels by name'),
    MenuOption(BrowseAction.QUERY_GAME, 'Search Category', 'find games and categories'),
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
