# types.py

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import MutableMapping
from typing import Any

from twitch.models.channels import ChannelInfo
from twitch.models.channels import FollowedChannel
from twitch.models.channels import FollowedChannelInfo
from twitch.models.content import FollowedContentClip
from twitch.models.content import FollowedContentVideo
from twitch.models.streams import FollowedStream

QueryParamTypes = MutableMapping[str, Any]

HeaderTypes = Mapping[str, Any]

TwitchApiResponse = Mapping[str, Any]

type TwitchChannel = FollowedChannel | FollowedStream | FollowedChannelInfo | ChannelInfo
type TwitchContent = FollowedContentClip | FollowedContentVideo | TwitchChannel
TwitchItem = TwitchChannel | TwitchContent
type TwitchItems = Mapping[str, TwitchItem]
type TwitchData = tuple[TwitchItems, str]
