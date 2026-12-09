from __future__ import annotations

import logging
import shlex
import shutil
import subprocess
from typing import NamedTuple

logger = logging.getLogger(__name__)


class Clipboard(NamedTuple):
    copy: str
    paste: str


def get_clipboard() -> Clipboard:
    clipboards: dict[str, Clipboard] = {
        'xclip': Clipboard(
            copy='xclip -selection clipboard',
            paste='xclip -selection clipboard -o',
        ),
        'xsel': Clipboard(
            copy='xsel -b -i',
            paste='xsel -b -o',
        ),
    }
    for name, clipboard in clipboards.items():
        if shutil.which(name):
            logger.info(f'clipboard command: {clipboard!r}')
            return clipboard
    err = 'No suitable clipboard command found.'
    raise FileNotFoundError(err)


def copy(item: str) -> int:
    """Copy selected item to the system clipboard."""
    data = item.encode('utf-8', errors='ignore')
    args = shlex.split(get_clipboard().copy)
    try:
        with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:  # noqa: S603
            proc.stdin.write(data)  # ty: ignore[missing-union-attribute]
            logger.debug("Copied '%s' to clipboard", item)
    except subprocess.SubprocessError as e:
        logger.error("Failed to copy '%s' to clipboard: %s", item, e)
        return 1
    return 0
