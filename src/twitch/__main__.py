# twitch/__main__.py

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from twitch.constants import COMMANDS
from twitch.constants import HELP_TEXT

if TYPE_CHECKING:
    from collections.abc import Sequence


def dispatch(argv: Sequence[str]) -> int | None:
    if any(arg in argv for arg in ('-h', '--help')):
        print(HELP_TEXT)
        return 0

    if any(arg in argv for arg in ('-V', '--version')):
        from twitch.__about__ import __appname__
        from twitch.__about__ import get_version

        print(__appname__, get_version())
        return 0

    if not any(arg in COMMANDS for arg in argv):
        print(HELP_TEXT)
        return 0

    return None


def main() -> int:
    if (result := dispatch(sys.argv[1:])) is not None:
        return result

    from twitch.cli import run

    return run()


if __name__ == '__main__':
    raise SystemExit(main())
