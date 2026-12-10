# constants.py

from __future__ import annotations

import os
from pathlib import Path
from typing import NewType

from twitch.__about__ import __appname__
from twitch.player import PLAYERS_TEXT

# paths
XDG_DATA_HOME = os.getenv('XDG_DATA_HOME', '~/.local/share')
APP_HOME = Path(XDG_DATA_HOME).expanduser() / __appname__.lower()

# api
TWITCH_STREAM_BASE_URL = 'https://www.twitch.tv/'
TWITCH_CHAT_BASE_URL = 'https://www.twitch.tv/popout/'
TWITCH_API_BASE_URL = 'https://api.twitch.tv/helix/'

# others
UserCancel = NewType('UserCancel', int)
UserConfirms = NewType('UserConfirms', int)
ActionAborted = NewType('ActionAborted', int)
TITLE_MAX_LENGTH = 80

# ui
CIRCLE: str = '\u25cf'
MIDDLE_DOT: str = '\u00b7'

# icons
LIVE_ICON = CIRCLE
SEPARATOR = f' {MIDDLE_DOT} '

# cli help
HELP_TEXT = f"""\
Simple tool menu for watching streams, videos from Twitch.

arguments:
  -m, --menu          select menu [rofi|dmenu|fzf] (default: rofi)
  -e, --env           path to env file
  -b, --browse        open twitch browser menu
  -p, --player        select video player [{PLAYERS_TEXT}] (default: mpv)
  -v, --verbose       increase verbosity (-v, -vv, or -vvv)
  -h, --help          show this help

options:
  --no-markup         disable pango markup (rofi)
  --no-ansi           disable ANSI color codes (fzf)"""
