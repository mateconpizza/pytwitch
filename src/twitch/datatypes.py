# types.py

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import MutableMapping
from typing import Any
from typing import TypeAlias

from twitch.models.channels import ChannelInfo
from twitch.models.channels import FollowedChannel
from twitch.models.channels import FollowedChannelInfo
from twitch.models.content import FollowedContentClip
from twitch.models.content import FollowedContentVideo
from twitch.models.streams import FollowedStream

QueryParamTypes = MutableMapping[str, Any]

HeaderTypes = Mapping[str, Any]

TwitchApiResponse = Mapping[str, Any]

TwitchChannel: TypeAlias = FollowedChannel | FollowedStream | FollowedChannelInfo | ChannelInfo
TwitchContent: TypeAlias = FollowedContentClip | FollowedContentVideo | TwitchChannel
TwitchItem = TwitchChannel | TwitchContent
TwitchItems: TypeAlias = Mapping[str, TwitchItem]
TwitchData: TypeAlias = tuple[TwitchItems, str]
