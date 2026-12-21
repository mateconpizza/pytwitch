from __future__ import annotations


class EnvValidationError(Exception):
    pass


class ExecutableNotFoundError(Exception):
    pass


class ItemNotPlaylableError(Exception):
    pass


class ChannelOfflineError(Exception):
    pass


class InvalidConfigFileError(Exception):
    pass


class AuthError(Exception):
    pass


def handled_exceptions() -> tuple[type[BaseException], ...]:
    from json import JSONDecodeError

    import httpx
    import tenacity

    return (
        httpx.ConnectError,
        httpx.HTTPStatusError,
        httpx.ConnectTimeout,
        ExecutableNotFoundError,
        EnvValidationError,
        FileNotFoundError,
        NotImplementedError,
        ItemNotPlaylableError,
        tenacity.RetryError,
        InvalidConfigFileError,
        ChannelOfflineError,
        JSONDecodeError,
        AuthError,
    )
