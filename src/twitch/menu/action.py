# twitch/menu/action.py

from __future__ import annotations

from enum import Enum
from enum import StrEnum
from enum import auto

from twitch import constants

LINE_SEP = constants.Icons.LIGHT_HORIZONTAL


class Signal(Enum):
    BACK = auto()
    QUIT = auto()
    STAY = auto()


Result = int | Signal


class Navigation(StrEnum):
    SEP = LINE_SEP
    BACK = 'back'
    QUIT = 'quit'


class Stream(StrEnum):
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


class Media(StrEnum):
    CLIPS = 'clips'
    VIDEOS = 'videos'
    INFO = 'info'


class Browse(StrEnum):
    STREAMS = 'streams'
    CHANNELS = 'channels'
    STREAMS_AND_LOCAL = 'streams_and_local'
    UPCOMING_STREAMS = 'upcoming'
    GAMES = 'games'
    TOP_STREAMS = 'top_streams'
    TOP_GAMES = 'top_games'
    QUERY_CHANNEL = 'search_channel'
    QUERY_GAME = 'search_game'
    LOCAL_CHANNELS = 'local_channels'
    SEP = LINE_SEP
    ACCOUNT = 'account'


class Account(StrEnum):
    CONNECT = 'connect'
    DISCONNECT = 'disconnect'
    SWITCH = 'change'
    SHOW = 'show'


class Game(StrEnum):
    LIVE = 'live-streams'
    CLIPS = 'clips'
    VIDEOS = 'videos'
    UNFOLLOW = 'unfollow'
    FOLLOW = 'follow'


class Event(StrEnum):
    SET_REMINDER = 'set_reminder'
    REMOVE_REMINDER = 'remove_reminder'
    HIDE = 'hide_channel_events'


class Clip(StrEnum):
    PLAY = 'play'
    CREATOR = 'author'
    BROADCASTER = 'broadcaster'


def exit_code(result: Result) -> int:
    return 0 if isinstance(result, Signal) else result
