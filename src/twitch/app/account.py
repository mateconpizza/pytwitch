from __future__ import annotations

from typing import TYPE_CHECKING

from pyselector.colors import ColorName

from twitch import auth
from twitch import clipboard
from twitch import db
from twitch._exceptions import AuthError
from twitch.auth import build_account_info
from twitch.cache import TTL_LONG
from twitch.constants import UserCancel
from twitch.menu import action
from twitch.menu import opts

if TYPE_CHECKING:
    from twitch.app.content import Content
    from twitch.app.prompt import Prompt

MIN_ACCOUNTS_FOR_SWITCH = 2


class AccountMenu:
    """Account menu."""

    def __init__(self, content: Content, prompt: Prompt) -> None:
        self.content = content
        self.prompt = prompt
        self.api = content.fetch.api
        self.cache_key = 'account-info'

    @property
    def is_authenticated(self) -> bool:
        return self.api.credentials is not None and self.api.credentials.access_token != 'fake'  # noqa: S105

    async def info(self) -> dict:
        return await self.content._cached(
            self.cache_key,
            auth.account_info,
            TTL_LONG,
        )

    async def _reload(self) -> None:
        self.api.credentials = await auth.load_session()
        await self.api.load_client()
        self.content.cache.clear()

    def _options(self) -> dict:
        hidden = set()
        if not self.is_authenticated:
            hidden |= {action.Account.DISCONNECT, action.Account.SHOW}

        with db.connect(db.PATH) as cur:
            if len(db.list_accounts(cur)) < MIN_ACCOUNTS_FOR_SWITCH:
                hidden.add(action.Account.SWITCH)
            return {o.action.value: o for o in opts.ACCOUNT if o.action not in hidden}

    async def _switch(self) -> None:
        with db.connect(db.PATH) as cur:
            active = db.active_id(cur)
            rows = {
                uid: opts.Option(
                    action=action.Account.SWITCH,
                    label=login,
                    description='current account',
                    label_color=ColorName.GREEN,
                )
                if uid == active
                else opts.Option(action=action.Account.SWITCH, label=login, description='switch to this account')
                for uid, login in db.list_accounts(cur)
            }

            selected, _ = self.prompt.select(
                rows,
                mesg='Switch account',
                preprocessor=self.prompt.formatter(rows),
            )
            if selected is None:
                return

            uid = next(uid for uid, option in rows.items() if option.label == selected.label)
            if uid == active:
                return

            db.set_active(cur, uid)

        # Transaction committed; load_session() now sees the new account.
        try:
            await self._reload()
        except AuthError as e:
            print(e)

            # Restore the previous account.
            with db.connect(db.PATH) as cur:
                db.set_active(cur, active)

    def _active_id(self) -> str | None:
        with db.connect(db.PATH) as cur:
            return db.active_id(cur)

    def _current_login(self) -> str | None:
        with db.connect(db.PATH) as cur:
            uid = db.active_id(cur)
            return next((login for acc_id, login in db.list_accounts(cur) if acc_id == uid), None)

    async def view(self) -> action.Result:
        handlers = {
            action.Account.CONNECT: self._connect,
            action.Account.SWITCH: self._switch,
            action.Account.SHOW: self._show_details,
            action.Account.DISCONNECT: self._disconnect,
        }
        selected_index = 0

        while True:
            options = self._options()
            opt, keycode = self.prompt.select(
                options,
                mesg=f'Twitch account <{self._current_login()}>',
                preprocessor=self.prompt.formatter(options),
                selected_index=selected_index,
            )
            if opt is None:
                # ESC goes back, anything else quits
                return action.Signal.BACK if keycode == UserCancel(1) else keycode

            selected_index = opts.index_of(
                options.values(),
                opt,
                default=selected_index,
            )

            match opt.action:
                case action.Navigation.BACK:
                    return action.Signal.BACK
                case action.Navigation.QUIT:
                    return action.Signal.QUIT

            if handler := handlers.get(opt.action):
                result = await handler()
                if result is not None:  # None means: stay in this menu
                    return result

    async def _connect(self) -> None:
        await auth.login()
        await self._reload()

    async def _show_details(self) -> None:
        rows = await self.account_info_opts()
        mesg = '> Account details\n> Hit enter to copy'
        selected_index = 0

        while True:
            selected, _ = self.prompt.menu.select(
                items=list(rows.values()),
                mesg=mesg,
                preprocessor=self.prompt.formatter(rows),
                selected_index=selected_index,
            )
            if selected is None:
                return

            selected_index = opts.index_of(
                rows.values(),
                selected,
                default=selected_index,
            )

            clipboard.copy(selected.description)
            mesg = f"> Account details\n> Copied '{selected.label}' to clipboard"

    async def _disconnect(self) -> int | None:
        if not self.prompt.menu.confirm(f'Disconnect <{self._current_login()}> Twitch account?'):
            return None
        await auth.logout()
        if self._active_id() is None:
            return 0  # no accounts left, nothing works
        await self._reload()
        return None

    async def account_info_opts(self) -> dict[str, opts.Option]:
        acc = build_account_info(await self.info())
        return opts.model_to_menu_opts(
            acc,
            action=action.Account.SHOW,
            labels={
                'id': 'UserID',
                'account': 'Account',
                'permission': 'Permissions',
                'token_expires': 'TokenExpires',
            },
        )
