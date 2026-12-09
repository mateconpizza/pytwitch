# twitch/cli.py

from __future__ import annotations

import asyncio
import logging

import twitch._exceptions as exc
from twitch import logger
from twitch import setup


async def amain(args, menu) -> int:
    twitch = await setup.app(menu, args)

    if args.test:
        return await setup.test(t=twitch)
    if args.browse:
        return await twitch.browse()
    return await twitch.show_streams_and_channels()  # ty: ignore[invalid-explicit-return]


def run() -> int:
    args = setup.args()
    logger.verbose(args.verbose)
    log = logging.getLogger(__name__)
    log.debug('arguments: %s', vars(args))

    menu = setup.menu(args)

    try:
        return asyncio.run(amain(args, menu))
    except (*exc.CONNECTION_EXCEPTION, *exc.EXCEPTIONS) as err:
        menu.select(items=[f'{err!r}'], markup=False, prompt='PyTwitchErr>')
        log.error(err)
    except KeyboardInterrupt:
        log.info('terminated by user')

    return 1
