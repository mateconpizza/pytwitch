# twitch/cli.py

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import twitch._exceptions as exc
from twitch import opts
from twitch import setup

if TYPE_CHECKING:
    import argparse

    from pyselector.interfaces import MenuInterface


async def amain(args: argparse.Namespace, menu: MenuInterface) -> int:
    if args.login:
        from twitch import auth

        return await auth.login()
    if args.logout:
        from twitch import auth

        return await auth.logout()

    twitch = await setup.app(menu, args)

    if args.test:
        return await setup.test(t=twitch)
    if args.browse:
        result = await twitch.browse()
    else:
        result = await twitch.views.show_streams_and_channels()

    if isinstance(result, opts.MenuNavigation):
        return 0

    return result


def run() -> int:
    import asyncio

    from twitch import logger
    from twitch import setup

    args = setup.args()
    logger.verbose(args.verbose)
    log = logging.getLogger(__name__)
    log.debug('arguments: %s', vars(args))
    menu = setup.menu(args)

    try:
        return asyncio.run(amain(args, menu))
    except KeyboardInterrupt:
        log.info('terminated by user')
    except exc.handled_exceptions() as err:
        menu.select(items=[f'{err!r}'], markup=False, prompt='PyTwitchErr>')
        log.error(err)

    return 1
