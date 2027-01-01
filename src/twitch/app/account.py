from __future__ import annotations

from typing import TYPE_CHECKING

from pyselector.colors import ColorName

from twitch import auth
from twitch import constants
from twitch import db
from twitch._exceptions import AuthError
from twitch.auth import build_account_info
from twitch.cache import TTL_LONG
from twitch.menu import action
from twitch.menu import opts

if TYPE_CHECKING:
    from twitch.app.content import Content
    from twitch.app.prompt import Prompt

MIN_ACCOUNTS_FOR_SWITCH = 2


class Account:
    """Account menu."""

    def __init__(self, content: Content, prompt: Prompt) -> None:
        self.content = content
        self.prompt = prompt
        self.api = content.fetch.api
        self.cache_key = 'account-info'

    async def view(self) -> action.Result:
        handlers = {
            action.Account.CONNECT: self._connect,
            action.Account.SWITCH: self._switch,
            action.Account.SHOW: self._show_details,
            action.Account.DISCONNECT: self._disconnect,
        }

        async def pick(opt):
            handler = handlers.get(opt.action)
            if not handler:
                return action.Signal.BACK
            result = await handler()
            return action.Signal.BACK if result is None else result

        def cancel(key):
            # ESC goes back, anything else quits
            return action.Signal.BACK if key == constants.UserCancel(1) else key

        return await self.prompt.loop(
            options=self._options,
            on_pick=pick,
            mesg=lambda: f'Twitch account <{self._current_login()}>',
            on_cancel=cancel,
        )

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

    async def _options(self) -> dict:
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
            accounts = list(db.list_accounts(cur))

            rows = {
                uid: opts.Option(
                    action=action.Account.SWITCH,
                    label=login,
                    description='current account' if uid == active else 'switch to this account',
                    label_color=ColorName.GREEN if uid == active else ColorName.CYAN,
                )
                for uid, login in accounts
            }

        rows = self.prompt.with_nav(rows)

        def cancel(key):
            if key in (constants.UserCancel(1), constants.ActionAborted(130)):
                return action.Signal.BACK
            return key

        async def pick(selected):
            uid = next(uid for uid, o in rows.items() if o.label == selected.label)
            if uid == active:
                return

            with db.connect(db.PATH) as cur:
                db.set_active(cur, uid)

            # Transaction committed; load_session() now sees the new account.
            try:
                await self._reload()
            except AuthError as e:
                print(e)
                # go back to the account the client is still using
                if active is not None:
                    with db.connect(db.PATH) as cur:
                        db.set_active(cur, active)
            return

        await self.prompt.loop(
            options=rows,
            on_pick=pick,
            mesg='Switch account',
            on_cancel=cancel,
        )

    def _active_id(self) -> str | None:
        with db.connect(db.PATH) as cur:
            return db.active_id(cur)

    def _current_login(self) -> str | None:
        with db.connect(db.PATH) as cur:
            uid = db.active_id(cur)
            return next((login for acc_id, login in db.list_accounts(cur) if acc_id == uid), None)

    async def _connect(self) -> None:
        await auth.login()
        await self._reload()

    async def _show_details(self) -> action.Result:
        rows = self.prompt.with_nav(await self.account_info_opts())
        return await self.prompt.clipboard(rows=rows, title='> Account details')

    async def _disconnect(self) -> int | None:
        if not self.prompt.confirm(f'Disconnect <{self._current_login()}> Twitch account?'):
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
