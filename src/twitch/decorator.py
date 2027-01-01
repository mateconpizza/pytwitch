# utils.py

from __future__ import annotations

import asyncio
import contextlib
import itertools
import logging
import os
import sys
import time
from functools import wraps
from typing import TYPE_CHECKING
from typing import Any
from typing import ParamSpec
from typing import TypeVar

from twitch.constants import IS_TESTING

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from collections.abc import Callable
    from collections.abc import Coroutine

P = ParamSpec('P')
R = TypeVar('R')

logger = logging.getLogger(__name__)


def timeit(func: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(func)
    def timeit_wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        end_time = time.perf_counter()
        total_time = end_time - start_time
        logging.info(f'{func.__name__}: {args=} {kwargs=} Took {total_time:.4f} seconds')  # ty: ignore[missing-attribute]
        return result

    return timeit_wrapper


def astimeit(func: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(func)
    async def timeit_wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.perf_counter()
        result = await func(*args, **kwargs)
        end_time = time.perf_counter()
        total_time = end_time - start_time
        logging.info(f'async {func.__name__}: took {total_time:.4f} seconds')  # ty: ignore[missing-attribute]
        return result

    return timeit_wrapper


def logme(message: str) -> Callable[..., Any]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            logging.info(f'{func.__name__}: {message}')  # ty: ignore[missing-attribute]
            return func(*args, **kwargs)

        return wrapper

    return decorator


def _use_color() -> bool:
    if os.environ.get('NO_COLOR', ''):
        return False
    return sys.stderr.isatty()


async def _spin(message: str, interval: float = 0.08) -> None:
    color = _use_color()
    magenta, reset = '\033[1;35m', '\033[0m'
    try:
        for frame in itertools.cycle('⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'):
            glyph = f'{magenta}{frame}{reset}' if color else frame
            sys.stderr.write(f'\r{glyph} {message}')
            sys.stderr.flush()
            await asyncio.sleep(interval)
    finally:
        sys.stderr.write('\r\033[K')  # clear the line
        sys.stderr.flush()


def spinner(message: str = 'Loading...') -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Coroutine[Any, Any, R]]]:
    def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Coroutine[Any, Any, R]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            if not sys.stderr.isatty():
                return await func(*args, **kwargs)

            task = asyncio.create_task(_spin(message))
            try:
                return await func(*args, **kwargs)
            finally:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

        return wrapper

    return decorator


def fake_delay(interval: float = 1.0) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Coroutine[Any, Any, R]]]:
    def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Coroutine[Any, Any, R]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            if IS_TESTING and not os.getenv('TWITCH_NO_DELAY', ''):
                await asyncio.sleep(interval)
            return await func(*args, **kwargs)

        return wrapper

    return decorator


def fake_delay_with_message(
    interval: float = 1.0, message: str = 'Loading...'
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Coroutine[Any, Any, R]]]:
    def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Coroutine[Any, Any, R]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            if IS_TESTING:
                await spinner(message)(asyncio.sleep)(interval)
            return await func(*args, **kwargs)

        return wrapper

    return decorator
