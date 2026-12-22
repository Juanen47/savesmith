# Elden Ring (PS5)

**English** · [Español](README.es.md)

In development. **Play offline with an edited save**: going online with one can get the
account banned.

| You can | Tested on a PS5 |
|---|---|
| Download, decrypt and send back the save (European PS5 version) | Yes |
| See each character: level, runes, attributes, time played | Yes |
| Set the runes held | Yes |
| Raise strength, with its level | Yes |
| Raise dexterity, intelligence, faith or arcane, with their level | Not yet (same code) |
| Add a material or consumable you don't have | Yes |
| Consumables, throwables and greases at the game's own limit | Yes |
| Add more of one you already have | Yes |
| Add upgraded weapons, armour, talismans and sorceries | Yes |
| Add a whole category at once (one of each, or up to the limit) | Yes, all of them together: 2,172 of the 2,688 places |
| Add golden runes, crystal tears and the expansion's newer materials, consumables and greases | Yes |
| Add shields, ashes of war, incantations, spirit ashes and arrows | Yes |
| Get the Golden Seeds and Sacred Tears the flasks still need (14 charges, +12), and the expansion's blessings | Yes |
| Open spell slots (memory stones, up to 10) and talisman slots (pouches, up to 4) | Yes |
| Unlock the map, Lands Between and Land of Shadow | Yes |
| Add the 24 map fragments along with it | Yes |
| Clear the fog of unexplored areas | Yes |
| Unlock 362 sites of grace, by region | Yes |

Tested on 22 Dec 2026 with one character, from level 9 to 713, save version 262.

The page does it all: start Savesmith with `python core/webserver.py` and choose Elden Ring. The whole trip from the page
(download, edit and send) is tested on a PS5. The command line runs the same code:

```powershell
python games/eldenring/tools/er.py download
python games/eldenring/tools/er.py edit 0 runes=5000 strength=20 goods=10100:10
python games/eldenring/tools/er.py send <edited zip>
```

Left out on purpose: keys and quest items, bell bearings and cookbooks (tied to event flags), pots and perfumes (they
depend on the containers you carry), boss remembrances, multiplayer items and cut content.

## The save

One file, `memory.dat` (28,967,040 bytes), in `sdimg_sce_sdmemory`, and the PS5's own copy in
`sdimg_sce_bu_sce_sdmemory`. It holds the ten character slots, so deleting it on the PS5 deletes every character.
`tools/er_save.py` describes the layout. Seen in this save:

- A held item's order field is `order * 2`, plus 1 in most rows (probably "new"). The last counter is the next order.
- The other counter is 384 plus the position of the last common row in use.
- The item records before the character have different sizes, so a new weapon (+13 bytes) or armour (+8) moves the rest of
  the data. The slot has some 430 KB of leftovers at the end to grow into. `layout` walks every section up to the end
  and checks it; an unexpected version is refused.
- The game lists every item ID ever acquired, goods included; new ones are added in order.
- The map and the graces are event flags. Left out on purpose: Gatefront (Melina gives you Torrent there), the
  Roundtable Hold, boss graces and the Ashen Capital.
- Level = sum of the eight attributes - 79. Level and total runes are also in the menu's list of characters.

Item names, IDs and held limits are in `tools/items.json`. The limits are the game's, except throwables (10, Savesmith's
own) and equipment (two of each weapon, one of the rest). Event flags are in `tools/world.json`.

## Sources

[ER-Save-Editor](https://github.com/ClayAmore/ER-Save-Editor) by ClayAmore (Apache-2.0) and the notes of
[PS5SaveGame-Toolkit](https://github.com/JKamsker/PS5SaveGame-Toolkit) by JKamsker (GPL-3.0), as references for the
layout. Item IDs and English names come from ER-Save-Editor, which took them from [The Grand Archives' table](https://github.com/The-Grand-Archives/Elden-Ring-CT-TGA). Equipment, limits, event flags and the way the game writes item records come from
[EldenRing-SaveForge](https://github.com/oisis/EldenRing-SaveForge) by oisis (GPL-3.0). The code here is Savesmith's own. Not affiliated with FromSoftware or Bandai Namco.
