# __main__.py
from __future__ import annotations

import sys


def main() -> int:
    if '-h' in sys.argv or '--help' in sys.argv:
        from twitch.constants.help import HELP_TEXT

        print(HELP_TEXT)  # noqa: T201
        return 0

    from twitch.cli import run

    return run()


if __name__ == '__main__':
    raise SystemExit(main())
