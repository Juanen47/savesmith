# Kingdom Come: Deliverance II (PS5)

**English** · [Español](README.es.md)

Savesmith's editor for KCD2: money, skills, attributes, perk points, combos, vitals, the map and items. Requirements, setup and general credits are in the
[main README](../../README.md).

> Use it with your own saves and in single-player. Savesmith keeps the PS5's original copy before it sends anything.

## Use

From the repository root:

```powershell
python games/kcd2/tools/webui.py
```

It opens in the browser and listens only on `127.0.0.1:8765`. Pick the language at the top right.

1. **Connect.** Sign in to GarlicSaves (you type the code on its site; Savesmith never sees your password), find the PS5 and
   pair it once: on the PS5, Settings › System › System Software › Data Transfer › "GarlicTransfer Pairing". If you
   already paired it with GarlicTransfer, Savesmith can reuse that pairing.
2. **Download.** Leave the PS5 on its home screen with the game closed and click Download. When Savesmith asks, press the
   console's power button for one second. If several PS5 users have saves, you choose the profile. Savesmith downloads and
   decrypts the saves into `Documents/Savesmith/downloads/kcd2/` and keeps the originals in `original/`.
3. **Edit.** Choose the save and the changes, and click **Save changes**. It is saved as a copy; the download is not
   touched.
4. **Send.** Savesmith encrypts the edited save. Then it asks you to delete the KCD2 save on the PS5 (the console won't take
   the new one while the old one is there), and last you open Data Transfer on the PS5 and choose "Savesmith".

You can also open a zip that is already decrypted (for example, by GarlicTransfer) from **Open a decrypted zip by
hand**: Savesmith looks for zips in this folder and in `Documents/Savesmith/edited/kcd2/`. There is a command line: `python games/kcd2/tools/kcd2edit.py --help`.

## What is tested on a PS5

All on a "hardware 3" PS5 with firmware 14.42, in December 2026.

| Feature | Status |
|---|---|
| Money | Tested |
| Skills up to level 30, attributes | Tested; Savesmith adds the perk points of the levels gained |
| Perk points per skill, per attribute and for the main level (field 125) | Tested |
| Combos (all 30) | Tested |
| Vitals up to their maximum (health 100, nourishment 150) | Tested; above that the game puts them back |
| Fast travel to every place, fog cleared | Tested |
| Adding items, the best gear (each piece at its own top quality), every key | Tested |
| Repairing and cleaning what you wear | Untested |
| Blacksmithing recipes (all 49, quest ones included) | Tested |
| Alchemy recipes as papers to read in the game (26) | Tested. Written straight into the save they load but don't show, and one of sneak, hair o' dog, dementia, vitality crashes the game |
| Alchemist's and blacksmith's kits | Tested |
| Carry weight to the maximum (600) | Tested |
| Potions and exact materials for a recipe | Tested |
| Trophies that pop on load: Under Pressure, Weapon of Choice, Nimble Fingers, Reforged, High Noon, Overkill, Bohemian Sniper, Groschen Must Flow | Tested |
| Codex entries | Not offered: all of them at once crashed the game; two of the three thirds did too |
| Download, decryption, encryption and send-back from Savesmith | Tested |

## Item and perk tables

Savesmith ships no item or perk names. The first time, it offers to download two tables (`items.csv`, `perks.csv`) from
[kcd2-cheat](https://github.com/pryans/kcd2-cheat), at a fixed version, into `Documents/Savesmith/tables/kcd2/`. Without
them, items can still be added by their GUID.

## What is in this folder

| Path | What it is |
|---|---|
| `tools/` | `.whs` format (`whs_*.py`, `kcd2.py`), levels, editor (`kcd2edit.py`), page server (`webui.py`) and PS5 profile (`kcd2_ps5.py`) |
| `ui/` | The web page; `ui/i18n/es.json` is the Spanish translation |
| `tests/` | A test against a mock GarlicSaves |
| `FORMAT.md` | Save format and the results of the PS5 tests |
| `DESIGN.md` | What can be edited, status and next steps |
| `saves/`, `out/`, `work/` | Local saves and zips (not published) |

## Credits

- Save format: our own research, building on that of Mizkii's KCD2 save editor (MIT).

Savesmith is not affiliated with Warhorse Studios.
