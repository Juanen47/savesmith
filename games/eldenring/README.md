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
| Add more of one you already have | Not yet |

Tested on 22 Dec 2026 with one level 9 character, save version 262.

The page does it all: start Savesmith with `python core/webserver.py` and choose Elden Ring. The page's own download and
send for this game are still to be tested on a PS5; the test above used the command line, which runs the same code:

```powershell
python games/eldenring/tools/er.py download
python games/eldenring/tools/er.py edit 0 runes=5000 strength=20 goods=10100:10
python games/eldenring/tools/er.py send <edited zip>
```

## The save

One file, `memory.dat` (28,967,040 bytes), in `sdimg_sce_sdmemory`, and the PS5's own copy in
`sdimg_sce_bu_sce_sdmemory`. It holds the ten character slots, so deleting it on the PS5 deletes every character.
`tools/er_save.py` describes the layout. Seen in this save:

- A held item's order field is `order * 2`, plus 1 in most rows (probably "new"). The last counter is the next order.
- The other counter is 384 plus the position of the last common row in use.
- Level = sum of the eight attributes - 79. Level and total runes are also in the menu's list of characters.

Item names and IDs are in `tools/goods.json`, with limits (99 or 10) set by Savesmith, not read from the game.

## Sources

[ER-Save-Editor](https://github.com/ClayAmore/ER-Save-Editor) by ClayAmore (Apache-2.0) and the notes of
[PS5SaveGame-Toolkit](https://github.com/JKamsker/PS5SaveGame-Toolkit) by JKamsker (GPL-3.0), as references for the
layout. Item IDs and English names come from ER-Save-Editor, which took them from [The Grand Archives' table](https://github.com/The-Grand-Archives/Elden-Ring-CT-TGA). The code here is Savesmith's own. Not affiliated with FromSoftware or Bandai Namco.
