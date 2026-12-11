# constants.py

from __future__ import annotations

import os
from pathlib import Path
from typing import NewType

from twitch.__about__ import __appname__

# paths
XDG_DATA_HOME = os.getenv('XDG_DATA_HOME', '~/.local/share')
APP_HOME = Path(XDG_DATA_HOME).expanduser() / __appname__.lower()
FIXTURES = APP_HOME / 'fixtures'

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
Simple tool menu for watching streams and videos from Twitch.

arguments:
  -m, --menu          select menu [rofi|dmenu|fzf] (default: rofi)
  -e, --env           path to env file
  -b, --browse        open Twitch browser menu
  -a, --args ARGS     additional arguments passed to mpv
  -v, --verbose       increase verbosity (-v, -vv, or -vvv)
  -h, --help          show this help

options:
  --no-markup         disable Pango markup (rofi)
  --no-ansi           disable ANSI color codes (fzf)

examples:
  {__appname__} --browse
  {__appname__} --menu fzf --browse
  {__appname__} --args='--fullscreen'
  {__appname__} --args='--fullscreen --volume=70'"""
