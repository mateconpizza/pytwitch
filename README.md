<div align="center">

![Python](https://img.shields.io/badge/python-3670A0?style=Flat&logo=python&logoColor=ffdd54)
[![Hatch project](https://img.shields.io/badge/%F0%9F%A5%9A-Hatch-4051b5.svg)](https://github.com/pypa/hatch)
[![linting - Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/charliermarsh/ruff/main/assets/badge/v0.json)](https://github.com/charliermarsh/ruff)
[![types - Mypy](https://img.shields.io/badge/types-Mypy-blue.svg)](https://github.com/python/mypy)
[![License - MIT](https://img.shields.io/badge/license-MIT-9400d3.svg)](https://spdx.org/licenses/)

</div>

## 🟣Twitch Menu

### About

A user-friendly tool for accessing and watching live streams, videos, and clips
from Twitch.

> [!NOTE]
> Playback via `mpv` uses Twitch’s public streams.
> Twitch Prime does not guarantee ad-free playback outside the official web player.

### Video

https://github.com/mateconpizza/PyTwitch/assets/81921095/e8f07a06-d9dd-47e0-a6d4-f9fba455be16

### Requirements

- **Runtime:** Python **≥ 3.11**
- **Media Player:** [`mpv`](https://mpv.io/)
- **Menu / Launcher** _(at least one)_:
  - [`fzf`](https://github.com/junegunn/fzf)
  - [`Rofi`](https://github.com/davatorium/rofi)
  - [`dmenu`](https://tools.suckless.org/dmenu/)

### Installation

With [`uv`](https://docs.astral.sh/uv) _(recommended)_:

```bash
uv tool install pytwitch-cli
```

Or with [`pipx`](https://pipx.pypa.io/):

```bash
pipx install pytwitch-cli
```

#### From source

```bash
git clone "https://github.com/mateconpizza/pytwitch.git" # Clone repository
cd pytwitch
python -m venv .venv # Create virtual environment & source
source .venv/bin/activate
pip install -r requirements.txt # Install requirements
pip install .
```

### Usage

After installation, the command `pytwitch` is available in your `$PATH`

```bash
$ pytwtich -h
Simple tool menu for watching streams and videos from Twitch.

arguments:
  -b, --browse        open Twitch browser menu
  -m, --menu          select menu [rofi|dmenu|fzf] (default: rofi)
  -a, --args ARGS     additional arguments passed to mpv
  -v, --verbose       increase verbosity (-v, -vv, or -vvv)
  -h, --help          show this help

authentication:
  --login             log in to Twitch
  --logout            log out from Twitch

options:
  --no-markup         disable Pango markup (rofi)
  --no-ansi           disable ANSI color codes (fzf)

examples:
  pytwitch --browse
  pytwitch --menu fzf --browse
  pytwitch --args='--fullscreen'
  pytwitch --args='--fullscreen --volume=70'
```

#### Login

```bash
pytwitch --login
```

Your browser opens so you can authorize the app. You only need to do this once, unless your session expires.

The tokens are saved in `~/.local/share/pytwitch/token.json`.

#### Logout

```bash
pytwitch --logout
```

This revokes the access token and deletes the saved file. To also remove the app from your Twitch account, click `Disconnect` in [Twitch Connections](https://www.twitch.tv/settings/connections).

### Misc

<details>
<summary><strong>Development</strong></summary>

To skip the login flow, pass an env file with `--env`:

```bash
# env-template
TWITCH_ACCESS_TOKEN="xxx"
```

```bash
pytwitch --env path/to/.env
```

- `.env` files are not loaded automatically.
- The token needs the `user:read:follows` scope. You can get one from [Twitch token generator](https://twitchtokengenerator.com/).
- The token is not refreshed. When it expires, generate a new one.

#### References

- [Twitch API](https://dev.twitch.tv/docs/api/)
- [Twitch API Reference](https://dev.twitch.tv/docs/api/reference)

</details>

<details>
<summary><strong>TODO</strong></summary>

- [x] Find a better and easy way to get the credentials <sub>_priority_</sub>
- [x] Drop keybinds and replace it with a simple menu navigation
- [ ] Finish tests
- [x] Create/Update requirements/dependencies
- [x] Complete Usage
- [x] Update screenshots
- [x] Better logging
- [x] Update GIFs
- [x] Update `argparse` help
- [x] ~~Display `keybinds`~~

</details>
