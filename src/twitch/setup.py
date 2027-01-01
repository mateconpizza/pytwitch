# setup.py
from __future__ import annotations

import argparse
import functools
import logging
import os
import shlex
from typing import TYPE_CHECKING
from typing import Any

from pyselector import Menu
from pyselector import colors

from twitch.api import TwitchApi
from twitch.api_test import APITest
from twitch.app import App
from twitch.auth import load_credentials
from twitch.client import Fetcher
from twitch.constants import IS_TESTING
from twitch.decorator import astimeit
from twitch.decorator import fake_delay
from twitch.decorator import spinner
from twitch.menu import opts

if TYPE_CHECKING:
    from pyselector.interfaces import MenuInterface


log = logging.getLogger(__name__)


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawTextHelpFormatter,
        add_help=False,
    )

    opts_group = parser.add_argument_group(title='options')
    opts_group.add_argument('--no-markup', action='store_false')
    opts_group.add_argument('--no-ansi', action='store_false')

    # options
    parser.add_argument('-m', '--menu', choices=sorted(Menu.registered()), default='rofi')
    parser.add_argument('-e', '--env', type=str)
    parser.add_argument('--login', action='store_true')
    parser.add_argument('--logout', action='store_true')
    parser.add_argument(
        '-a',
        '--args',
        type=shlex.split,
        default=(),
        metavar='ARGS',
        help='additional arguments passed to the selected player',
    )
    parser.add_argument(
        '--color',
        choices=('always', 'never'),
        default='never' if os.getenv('NO_COLOR') else 'always',
        help='colorize menu entries (default: %(default)s)',
    )
    parser.add_argument('-b', '--browse', action='store_true')
    parser.add_argument('-s', '--streams', action='store_true')
    parser.add_argument('-v', '--verbose', action='count', default=0)
    parser.add_argument('-h', '--help', action='store_true')
    parser.add_argument('-t', '--test', action='store_true')
    parser.add_argument('--height', type=str, default='')
    parser.add_argument('--width', type=str, default='85%')
    parser.add_argument('--dev', action='store_true')

    return parser.parse_args()


def menu(args: argparse.Namespace) -> MenuInterface:
    w, h = args.width, args.height
    if not h:
        h = '60%' if args.menu == 'rofi' else '80%'

    menu = Menu.get(args.menu)
    menu.select = functools.partial(  # ty: ignore[invalid-assignment]
        menu.select,
        prompt='Twitch> ',
        lines=15,
        cycle=True,
        width=w,
        height=h,
        markup=args.no_markup,
        ansi=args.no_ansi,
        location='center',
    )
    menu.input = functools.partial(  # ty: ignore[invalid-assignment]
        menu.input,
        width=w,
        height=h,
    )
    return menu


async def test(**kwargs: Any) -> int:  # noqa: ARG001
    print('Testing mode')
    return 0


@astimeit
@spinner('Starting...')
@fake_delay(0.5)
async def app(menu: MenuInterface, args: argparse.Namespace) -> App:
    credentials = await load_credentials(args.env)

    cls = APITest if IS_TESTING else TwitchApi
    api = cls(credentials)

    fetcher = Fetcher(api)
    await fetcher.api.load_client()

    return App(
        fetcher=fetcher,
        selector=menu,
        player_args=args.args,
        dev=args.dev,
        render=opts.Render(
            mode=menu.color_mode if args.color == 'always' else colors.ColorMode.NONE,
        ),
    )
