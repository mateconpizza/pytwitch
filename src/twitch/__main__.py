# __main__.py

from __future__ import annotations

import sys

from twitch.__about__ import __appname__
from twitch.__about__ import __version__
from twitch.constants import HELP_TEXT


def main() -> int:
    if any(arg in sys.argv for arg in ('-h', '--help')):
        print(HELP_TEXT)
        return 0

    if any(arg in sys.argv for arg in ('-V', '--version')):
        print(__appname__, __version__)
        return 0

    from twitch.cli import run

    return run()


if __name__ == '__main__':
    raise SystemExit(main())
