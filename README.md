<div align="center">

# ❄️ snowfire 🔥

**Snow, a crackling fireplace and New Year's fireworks in your terminal.**
In the spirit of [asciiquarium](https://robobunny.com/projects/asciiquarium/html/).

[![CI](https://github.com/EngineGames-Development/snowfire/actions/workflows/ci.yml/badge.svg)](https://github.com/EngineGames-Development/snowfire/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)
![No dependencies](https://img.shields.io/badge/dependencies-none-success.svg)

[🇩🇪 Auf Deutsch lesen](README.de.md)

![Countdown to midnight with fireworks over a city](docs/silvester.gif)

</div>

One Python file, plain ASCII, no dependencies. Leave it running and the autopilot
puts on a show, or **scroll to speed it up: the faster it goes, the more happens.**

## Install

**Linux and macOS:**

```sh
curl -fsSL https://raw.githubusercontent.com/EngineGames-Development/snowfire/main/install.sh | sh
```

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/EngineGames-Development/snowfire/main/install.ps1 | iex
```

Then type `snowfire`. That's it. You need Python 3.10 or newer.

The installer ([sh](install.sh), [ps1](install.ps1)) puts snowfire in `~/.local/bin`
and adds that folder to your `PATH` if it is missing. It needs no admin rights.
Run it again to update. To uninstall, delete the `snowfire` files from that folder.

<details>
<summary><b>Use a package manager instead</b> (apt, Arch, Homebrew, Scoop, pipx)</summary>

| System | Command |
|---|---|
| **Debian, Ubuntu** (apt) | see below |
| **Arch Linux** | see below |
| **macOS, Linux** (Homebrew) | `brew tap EngineGames-Development/snowfire https://github.com/EngineGames-Development/snowfire`<br>`brew install EngineGames-Development/snowfire/snowfire` |
| **Windows** (Scoop) | `scoop bucket add snowfire https://github.com/EngineGames-Development/snowfire`<br>`scoop install snowfire/snowfire` |
| **Anywhere** (pipx) | `pipx install git+https://github.com/EngineGames-Development/snowfire.git` |

On Debian 12+ or Ubuntu 22.04+, add the signed package source once. New versions
then arrive with your normal `apt upgrade`:

```sh
sudo curl -fsSLo /usr/share/keyrings/snowfire.gpg https://raw.githubusercontent.com/EngineGames-Development/snowfire/apt/snowfire.gpg
echo "deb [signed-by=/usr/share/keyrings/snowfire.gpg] https://raw.githubusercontent.com/EngineGames-Development/snowfire/apt ./" | sudo tee /etc/apt/sources.list.d/snowfire.list
sudo apt update
sudo apt install snowfire
```

On Arch Linux, build the package from this repository:

```sh
git clone https://github.com/EngineGames-Development/snowfire.git
cd snowfire/packaging/arch
makepkg -si
```

Prefer a plain download? Every [release](https://github.com/EngineGames-Development/snowfire/releases/latest)
has the `.deb` as well.

</details>

Or skip installing and run the single file directly:

```sh
git clone https://github.com/EngineGames-Development/snowfire.git
cd snowfire
python snowfire.py
```

## The scenes

### ❄️ Snow

![Snowy village at night with northern lights and Santa's sleigh](docs/snow.gif)

Snow piles up and settles while rabbits, owls and a sleigh pass by.
The sky follows your clock: sunrise, day, sunset and night. At night the moon shows
**today's real phase**, and sometimes northern lights appear.

### 🔥 Fireplace

![Fireplace with stockings and a cat chasing a mouse](docs/fire.gif)

The flames use the classic Doom fire algorithm. The cat sleeps beside the fire until
a mouse shows up. In December there are presents under the tree.

### 🎆 New Year's Eve

![Drones forming the words HALLO and GITHUB](docs/drones.gif)

Fireworks over a skyline, reflected in the water, with the current year and time.
The text follows the date: days until New Year, a live countdown on December 31,
and a grand finale at midnight. Press `n` to try the countdown at any time.

A **drone show** can write your own message:

```sh
python snowfire.py silvester --message "Hello Mia"
```

## Controls

| Key | Action |
|---|---|
| Mouse wheel, `↑` `↓` | Faster / slower (x0.25 to x8) |
| `←` `→` | Wind |
| `1` `2` `3` | Snow, fireplace, New Year |
| `a` | Autopilot on / off |
| `t` | Time of day in the snow scene |
| `n` | Rehearse the New Year countdown |
| `Space` `h` `q` | Pause, help, quit |

The on-screen text is in German.

## What speed unlocks

| Speed | Snow | Fireplace | New Year |
|---|---|---|---|
| any | shooting star, rabbit, owl, dog, northern lights | mouse, shower of sparks | lucky pig, boat, drone show |
| x1.2 to x2 | sleigh, skier, gusts of wind | cat chases mouse, bat | chimney sweep, rocket salvos |
| x2.8 and up | train | Santa in the chimney | more and more rockets |
| x4.5 and up | UFO in a snowstorm | a roaring fire | |

## Autopilot

The autopilot is on by default. It changes the scene every 45 seconds and lets the
speed rise and fall in waves. Touch a control and it steps back for 30 seconds.
From 23:55 on December 31 it goes to the fireworks by itself, so you won't
miss midnight. Start with `--no-auto` to turn it off.

## Options

```text
snowfire [snow|fire|silvester] [--message TEXT] [--no-auto] [--speed 0.25-8] [--fps 5-60]
```

Without a scene it starts with snow, or with fireworks on December 31 and January 1.

## Good to know

- Works in a terminal of at least 34 x 14 characters. 100 x 30 or larger looks best.
- The mouse wheel relies on your terminal sending arrow keys for it in full-screen
  programs. If yours doesn't, use `↑` and `↓`.
- Tested by hand on Windows 11. CI runs the tests on Windows, Linux and macOS.

## Development

```sh
python -m unittest discover -s tests -v          # run the tests
pip install pillow && python tools/make_gifs.py  # rebuild the images above
```

To add your own visitor, draw it facing right and add a line to `SNOW_EVENTS`,
`FIRE_EVENTS` or `PARTY_EVENTS` in [snowfire.py](snowfire.py). It is mirrored
automatically:

```python
"Pinguin": Kind(0, "ground", 5, WHITE, [" (o>", "/(_)", " ^ ^"]),
```

The numbers are the minimum speed and how fast it moves; `"ground"` can also be `"sky"`.

## Flashing lights

The fireworks flicker and flash, more so at high speed. If you are sensitive to
flashing lights, prefer the snow or fireplace scene with
`snowfire snow --no-auto --speed 0.5`.

## Privacy

snowfire collects nothing, makes no network connections and writes no files. It only
reads your computer's clock. Downloads and updates come from GitHub, where
[GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement)
applies.

## License and credits

[MIT](LICENSE). You may use, change and share it, also commercially, as long as the
licence text stays with it. It comes without any warranty.

- Inspired by [asciiquarium](https://robobunny.com/projects/asciiquarium/html/) by
  Kirk Baucom. snowfire is an independent project, not affiliated with it, and
  contains none of its code or artwork.
- The flames reimplement the well-known fire effect from the PlayStation version of
  Doom. No original code or assets are used.
- The images are rendered with Cascadia Mono (SIL Open Font License). No font is included.
- All product names belong to their owners and are only used as descriptions.
