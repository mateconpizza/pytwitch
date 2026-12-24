__appname__ = 'pytwitch'
__pkgname__ = 'pytwitch-cli'
__twitchapp__ = 'ptw-cli'


def get_version() -> str:
    from importlib.metadata import version

    return version(__pkgname__)
