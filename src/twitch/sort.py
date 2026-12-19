# twitch/sort.py

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Mapping


def by(items: Mapping[str, Any], key: Callable[[Any], Any]) -> dict[str, Any]:
    return dict(sorted(items.items(), key=lambda kv: key(kv[1])))


def _num(item: Any, attr: str) -> float:
    return getattr(item, attr, 0) or 0


def _text(item: Any, attr: str) -> str:
    return (getattr(item, attr, '') or '').casefold()


def _ts(value: str | None) -> float:
    """ISO timestamp (Twitch sends '...Z') to seconds. Missing values sort as the oldest."""
    return datetime.fromisoformat(value).timestamp() if value else 0.0


def by_live(item: Any) -> bool:
    return not getattr(item, 'live', False)


def combine(*keys: Callable[[Any], Any]) -> Callable[[Any], tuple]:
    return lambda item: tuple(key(item) for key in keys)


def by_most(attr: str) -> Callable[[Any], tuple]:
    """Highest first: viewer_count, view_count, ..."""
    return lambda item: (-_num(item, attr), _text(item, 'name'))


def by_newest(attr: str) -> Callable[[Any], tuple]:
    """Most recent first: created_at, followed_at, ..."""
    return lambda item: (-_ts(getattr(item, attr, None)), _text(item, 'name'))


def by_oldest(attr: str) -> Callable[[Any], tuple]:
    """Earliest first: schedule start_time, ..."""
    return lambda item: (_ts(getattr(item, attr, None)), _text(item, 'name'))


def by_viewers(item: Any) -> tuple[bool, int, str]:
    live = hasattr(item, 'live')
    viewer_count = getattr(item, 'viewer_count', 0) or 0
    return (not live, -viewer_count, item.name.casefold())


def by_title(item: Any) -> str:
    return item.title.casefold()


def by_name(item: Any) -> str:
    return _text(item, 'name')


def by_game(item: Any) -> tuple[str, int, str]:
    game = getattr(item, 'game_name', '') or ''
    viewers = getattr(item, 'viewer_count', 0) or 0
    return (game.casefold(), -viewers, item.name.casefold())


def by_category_viewers(item: Any) -> tuple[int, int, str]:
    """Categories: most viewers first, then most live channels, then name."""
    return (-item.total_viewers(), -item.channels_live(), _text(item, 'name'))
