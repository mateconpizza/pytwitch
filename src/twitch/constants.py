# constants.py

from __future__ import annotations

import os
from enum import StrEnum
from pathlib import Path
from typing import NewType

from twitch.__about__ import __appname__

# paths
XDG_DATA_HOME = os.getenv('XDG_DATA_HOME', '~/.local/share')
APP_HOME = Path(XDG_DATA_HOME).expanduser() / __appname__.lower()
FIXTURES = APP_HOME / 'fixtures'

# others
UserCancel = NewType('UserCancel', int)
UserConfirms = NewType('UserConfirms', int)
ActionAborted = NewType('ActionAborted', int)
TITLE_MAX_LENGTH = 80
IS_TESTING = os.getenv('TWITCH_FAKE', '').lower() in {'1', 'true', 'yes', 'on'}

# ui
LIVE_ICON: str = '\u25cf'
LIVE_ICON_LOCAL: str = '\u25c9'
CLOCKWISE: str = '\u21bb'
MIDDLE_DOT: str = '\u00b7'
LIGHT_HORIZONTAL: str = '\u2500'
SEPARATOR: str = f' {MIDDLE_DOT} '


class Icons(StrEnum):
    LIVE = '\u25cf'
    LIVE_LOCAL = '\u25c9'
    CLOCKWISE = '\u21bb'
    MIDDLE_DOT = '\u00b7'
    LIGHT_HORIZONTAL = '\u2500'

    SEPARATOR = f' {MIDDLE_DOT} '


# cli help
def show_help() -> None:
    from pyselector import Menu

    from twitch.__about__ import __appname__

    print(
        f"""\
Simple tool menu for watching streams and videos from Twitch.

usage: {__appname__} (-s | -b | --login | --logout) [options]

arguments:
    -b, --browse        open Twitch browser menu
    -s, --streams       show streams and channels
    -m, --menu          select menu ({', '.join(sorted(Menu.registered()))}) (default: rofi)
    -a, --args ARGS     additional arguments passed to mpv
    -v, --verbose       increase verbosity (-v, -vv, or -vvv)
    -h, --help          show this help

authentication:
    --login             log in to Twitch
    --logout            log out from Twitch

examples:
    {__appname__} --streams
    {__appname__} --browse
    {__appname__} --menu fzf --streams
    {__appname__} --streams --args='--fullscreen'
    {__appname__} --streams --args='--fullscreen --volume=70'"""  # noqa: S608
    )


COMMANDS = {
    '-s',
    '--streams',
    '-b',
    '--browse',
    '--login',
    '--logout',
}
