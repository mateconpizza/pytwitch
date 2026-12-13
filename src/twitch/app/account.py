from __future__ import annotations

from typing import TYPE_CHECKING

from twitch import auth
from twitch import clipboard
from twitch.auth import AccountInfo
from twitch.auth import format_account
from twitch.constants import UserCancel
from twitch.options import ACCOUNT_OPTIONS
from twitch.options import AccountAction
from twitch.options import MenuNavigation
from twitch.options import MenuOption
from twitch.options import dataclass_to_menu_options

if TYPE_CHECKING:
    from twitch.app.content import Content
    from twitch.app.prompt import Prompt


class AccountMenu:
    """Account menu."""

    def __init__(self, content: Content, prompt: Prompt) -> None:
        self.content = content
        self.prompt = prompt
        self.api = content.fetch.api

    @property
    def is_authenticated(self) -> bool:
        return self.api.credentials is not None and self.api.credentials.access_token != 'fake'  # noqa: S105

    async def info(self) -> dict:
        return await self.content._cached('account_info', auth.account_info, 300)

    def _options(self) -> dict:
        hidden = {AccountAction.CONNECT} if self.is_authenticated else {AccountAction.DISCONNECT, AccountAction.SHOW}
        return {o.action.value: o for o in ACCOUNT_OPTIONS if o.action not in hidden}

    async def show(self):
        while True:
            options = self._options()
            opt, keycode = self.prompt.select(
                options,
                mesg='Twitch account',
                preprocessor=self.prompt.formatter(options),
            )
            if opt is None:
                # Esc goes back, anything else quits
                return MenuNavigation.BACK if keycode == UserCancel(1) else keycode

            match opt.action:
                case AccountAction.CONNECT:
                    await auth.login()
                    self.api.credentials = await auth.load_session()
                    await self.api.load_client()
                    self.content.cache.clear()
                case AccountAction.SHOW:
                    options = await self.account_info_opts()
                    selected, _ = self.prompt.menu.select(
                        items=list(options.values()),
                        mesg='> Account details\n> Hit enter to copy',
                        preprocessor=self.prompt.formatter(options),
                    )
                    if selected:
                        clipboard.copy(selected.description)
                case AccountAction.DISCONNECT:
                    if confirm('Disconnect your Twitch account?', default=False):
                        await auth.logout()
                        self.content.cache.clear()
                        return 0  # nothing works without a session, so exit
                case AccountAction.BACK:
                    return MenuNavigation.BACK

    async def account_info_opts(self) -> dict[str, MenuOption]:
        acc = format_account(await self.info())
        return dataclass_to_menu_options(
            acc,
            action=AccountAction.SHOW,
            labels={
                'id': 'UserID',
                'account': 'Account',
                'permission': 'Permissions',
                'token_expires': 'TokenExpires',
            },
        )


def confirm(question: str, default: bool = False) -> bool:
    """Ask a yes/no question. Enter picks the default."""
    hint = '[Y/n]' if default else '[y/N]'
    attempts = 3

    while True:
        if attempts == 0:
            return False

        try:
            answer = input(f'{question} {hint} ').strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False

        if not answer:
            return default
        if answer in ('y', 'yes'):
            return True
        if answer in ('n', 'no'):
            return False

        print("Please answer 'y' or 'n'")
        attempts -= 1


def account_as_opts(acc: AccountInfo):
    pass
