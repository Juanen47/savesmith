# Savesmith: a save editor for PS5 games

**English** · [Español](README.es.md)

> Called **Forja** up to version 0.1.0. Updating keeps everything: `Documents\Forja` becomes `Documents\Savesmith` the
> first time the new version starts, and you stay signed in to GarlicSaves.

Savesmith downloads the saves from your PS5 over Data Transfer, decrypts them with GarlicSaves, lets you edit them in your
browser and sends them back to the console, encrypted. No jailbreak, no modded console: only the PS5's own Data Transfer,
a computer on the same network and a free GarlicSaves account. It was inspired by
[Save Garage](https://github.com/NotHGM/save-garage), with an editor of its own for each game. The app speaks English
and Spanish.

> Use it with your own saves and in single-player. Savesmith keeps the PS5's original copy of every download before it
> sends anything back.

## Notice: offline play only

- **Use edited saves only offline and in single-player.** In a game with online features, such as Elden Ring, going online
  with an edited save can get your account penalised or banned, and it spoils the game for others. Savesmith isn't meant for
  gaining an advantage online or for getting around anti-cheat systems.
- **Edit only your own saves** and always keep a copy: an edited save may stop loading.
- **You use it at your own risk.** Savesmith comes as is, with no warranty. To the extent the law allows, its authors aren't
  liable for misuse of the tool or for what comes of it: lost or damaged saves, penalties, account suspensions or any other
  damage (see sections 15 and 16 of `LICENSE`).
- Following the terms of each game and of PlayStation Network is up to the person using it.

## Games

| Game | Status |
|---|---|
| Kingdom Come: Deliverance II | Ready: tested on a PS5 (firmware 14.42), feature by feature below |
| Elden Ring | Working, tested on a PS5 with one character: runes, attributes, items, equipment, map and sites of grace ([games/eldenring](games/eldenring/README.md)) |
| Lords of the Fallen (2023) | Working, tested on a PS5 with one character: vigor, attributes, Sanguinarix fragments, weapons, armour and offline trophies ([games/lotf](games/lotf/README.md)) |
| More games | Planned: Savesmith's transfer and encryption code is shared, and each new game only needs its own editor |

### Kingdom Come: Deliverance II

| You can | Tested on a PS5 |
|---|---|
| Set your money | Yes |
| Raise skills (up to 30) and attributes, with the perk points of the levels gained | Yes |
| Give perk points to each skill, each attribute and the main level | Yes |
| Learn every combo, for every weapon and bare hands | Yes |
| Set health, stamina, nourishment and energy to their maximum | Yes |
| Discover every fast-travel place and clear the fog on the map | Yes |
| Add any item by category or name, the best gear in one click (armour, sword, bow, crossbow and ammunition) and every key | Yes |
| Repair and clean the equipment you wear | Not yet |
| Learn every blacksmithing recipe, and get every alchemy recipe as a paper to read in the game | Yes |
| Add an alchemist's kit and a blacksmith's kit (ingredients and materials, the amount you choose) | Yes |
| Add any potion, in the quality and amount you want | Yes |
| Add exactly the materials one alchemy or blacksmithing recipe takes | Yes |
| See what an item is before adding it (description, price, weight and a link to its picture) | Yes |
| Raise the carry weight to the game's maximum (600) | Yes |

Details, save format and test notes: [games/kcd2](games/kcd2/README.md).

## Install (Windows)

1. Download `Savesmith-Setup-<version>.exe` from [Releases](../../releases) and run it. It installs for your user only, in
   `%LOCALAPPDATA%\Programs\Savesmith`, without administrator rights, and brings its own Python: nothing else to install.
2. Open **Savesmith** from the Start menu. It starts in your browser at `http://127.0.0.1:8765/`; closing the tab doesn't
   stop it, and opening Savesmith again only brings the page back.
3. The first time the PS5 connects, Windows asks whether Python may use the network: allow it on **private** networks.
   Savesmith needs TCP 1004 and 1005 and UDP 1006 open to the PS5.

Your downloads, pairings and tables live in `Documents\Savesmith` and stay there if you uninstall Savesmith.

## Install (Linux)

For Debian, Ubuntu, Mint and other systems based on them (64-bit x86).

1. Download `savesmith_<version>_amd64.deb` from [Releases](../../releases) and open it, or run
   `sudo apt install ./savesmith_<version>_amd64.deb`. It asks for your password once and brings its own Python.
2. Open **Savesmith** from the applications menu. It starts in your browser at `http://127.0.0.1:8765/`; closing the tab
   doesn't stop it, and opening Savesmith again only brings the page back.
3. If your firewall is on, let your PS5 in. With `ufw`, and the console's own IP address instead of `192.168.1.50`:

   ```bash
   sudo ufw allow from 192.168.1.50
   sudo ufw allow from fe80::/10 to any port 1005 proto tcp
   ```

   The first one also lets in its answer when Savesmith looks for it; the second is for the PS5 models that send the data
   over IPv6. Reserve that address for the PS5 in your router, so it doesn't change.

Linux keeps ports below 1024 for the administrator, so the package lets its own Python (`/opt/savesmith/python`) open them.
Savesmith itself always runs as your user.

Your downloads, pairings and tables live in `Savesmith`, inside your documents folder, and stay there if you remove the
package (`sudo apt remove savesmith`).

## How it works

1. **Connect.** Sign in to GarlicSaves: Savesmith shows a code that you confirm on GarlicSaves' site, so it never sees your
   password. Find your PS5 on the network and pair it once (on the PS5: Settings › System › System Software › Data
   Transfer). A pairing made with GarlicTransfer can be reused.
2. **Download.** Save in the game, close it and leave the PS5 on its home screen. Click **Download**; when Savesmith asks,
   press the console's power button for a second. Savesmith copies the saves over Data Transfer and decrypts them with
   GarlicSaves.
3. **Edit.** Pick a save and what to change. **Save changes** writes an edited copy; the download is never touched.
4. **Send.** Savesmith encrypts the edited save with GarlicSaves. Delete the game's save on the PS5 (it won't take the new
   one while the old one is there), click **I've deleted it**, then open Data Transfer on the PS5 and choose **Savesmith**.

Item names, categories, the best gear, the keys and the combos come from two tables of the community project
[kcd2-cheat](https://github.com/pryans/kcd2-cheat). Savesmith can't ship them, so it offers to download them from there to
your computer the first time (about 2 MB).

## When something fails

| You see | What it is |
|---|---|
| NW-102254-4 on the PS5, or "GarlicSaves error 502" or a time-out in Savesmith's log | GarlicSaves' service is down or slow. Your save is fine: wait a few minutes and try again |
| Savesmith doesn't find the PS5 | The console is off or in rest mode, or it's on another network. Turn it on fully and leave it on the home screen |
| The PS5 doesn't list "Savesmith" in Data Transfer | Savesmith isn't waiting for it yet: check the step shown in Savesmith (for example, **I've deleted it**) |
| The PS5 connects but nothing arrives | The computer's firewall blocks TCP 1004/1005 or UDP 1006, or IPv6 is off (some PS5 models send the data over IPv6) |

Savesmith's log is `logs/savesmith.log`, in the `Savesmith` folder of your documents, and each task shows its own log under **Show details**.

## Run from source

Needs Python 3.11 or later.

```powershell
python -m pip install -r requirements.txt
```

```powershell
python core/webserver.py
```

### Build the Windows installer

Needs a Python with pip and [Inno Setup 6](https://jrsoftware.org/isinfo.php). The script downloads the official
embeddable Python (pinned version and checksum), adds Savesmith's two libraries and writes `dist\Savesmith-Setup-<version>.exe`.

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

### Build the Linux package

On Linux, with git, curl, `dpkg-deb` and a Python with pip. The script downloads a Python that runs from any folder
([python-build-standalone](https://github.com/astral-sh/python-build-standalone), pinned version and checksum), adds
Savesmith's two libraries and writes `dist/savesmith_<version>_amd64.deb`.

```bash
packaging/linux/build-deb.sh
```

`packaging/linux/test-deb.sh` installs it in a clean container, uses it, updates it and removes it.

Publishing a tag `v<version>` builds both on GitHub Actions and attaches them to a release.

## Layout

```
savesmith.pyw        launcher: starts the local server and opens the browser
core/            shared by every game
  garlic_client.py   GarlicSaves API client (sign-in, upload, jobs)
  keyrelay.py        the keys of each PS5 transfer, asked from GarlicSaves
  paths.py           where the data folder is on each system
  ps5link.py         find, pair, download and send back (runs vendor/poc)
  ps5crypt.py        decrypt and encrypt the save images
  flows.py           long tasks for the page (progress, log and error codes)
  games.py           PS5Game: what the shared code needs to know about a game
  webserver.py       the local server: the page to choose a game and each game's page
  gamepage.py        what a game's page gives the server (its zips and API calls)
  ui/                styles, connection, downloads and translations every page shares
  TRANSFER.md        how Savesmith behaves with the PS5, and known cases
vendor/poc/      PS5 Data Transfer, from GarlicTransfer (GPL-3.0, unchanged)
games/<game>/    save format, editor, page, tests and docs of each game
  ui/                the game's own editor; i18n/ has its translations ({"English text": "translation"})
packaging/       Windows installer: build script, Inno Setup script and icon
  linux/             Linux package: build script, its test, menu entry and install scripts
```

### Adding a game

1. Create `games/<id>/` with its save reader and writer.
2. Define its `PS5Game` (`PPSA…` titles, `sdimg_…` save image, backup copy and images sent back unchanged), as in
   `games/kcd2/tools/kcd2_ps5.py`.
3. Write its page: `ui/index.html` and `ui/app.js` (see the comment at the top of `core/ui/shared.js`), and a module that
   defines `PAGE`, as in `games/eldenring/tools/er_web.py`.
4. Add it to `GAMES` in `core/webserver.py` and to `core/ui/index.html`.

### Adding a language

The page is written in English. A language is one file for what every game shares, `core/ui/i18n/<code>.json`, and one
per game, `games/<game>/ui/i18n/<code>.json`, mapping each English text to its translation; `{0}`, `{1}`… stand for the
parts that change. Add the code and name to `LANGS` in `core/ui/i18n.js`.

## Private data

Saves and zips carry your PSN account ID (in `param.sfo`): don't upload them anywhere, not even in an issue. The
GarlicSaves key is kept in `~/.savesmith/garlic.json`, protected with DPAPI on Windows; on Linux
it is not encrypted, in a file only your user can read. `.gitignore` leaves saves, zips and
tables out of the repository.

## Credits and license

GPL-3.0 (see `LICENSE` and `NOTICE`).

- Inspired by [Save Garage](https://github.com/NotHGM/save-garage) by NotHGM: its workflow and the cases its users
  found guided Savesmith. Savesmith uses none of its code.
- PS5 transfer: the modules of [GarlicTransfer](https://github.com/earthonion/GarlicTransfer) by earthonion (GPL-3.0),
  unchanged, in `vendor/poc`.
- Encryption, decryption and transfer keys: the public API of [GarlicSaves](https://garlicsaves.com).
- KCD2 save format: our own research, building on [Mizkii's KCD2 save editor](https://github.com/Mizkii/KCD_2_SaveGAme_Editor) (MIT). Item and
  perk tables: [kcd2-cheat](https://github.com/pryans/kcd2-cheat), downloaded by each user.

Savesmith is not affiliated with GarlicSaves, Save Garage, Sony or the game studios.
