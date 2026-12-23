# Lords of the Fallen (2023, PS5)

**English** · [Español](README.es.md)

Working, tested with one character. **Play offline with an edited save**: going online with one can get the account penalised.

| You can | Tested on a PS5 |
|---|---|
| Download, decrypt and send back the save (European PS5 version) | Yes |
| See each character: level, vigor, time played | Yes |
| Set the vigor held | Yes, with 10,000 |
| Trophy guide: what is missing, what can be missed and the pieces found | Yes, with one finished trophy |
| Add weapons and armour, one by one or by category | Yes, 576 pieces at once; both collection trophies popped |
| Set the attributes | Yes, all at 99 (level 541) |
| Add the 20 fragments that upgrade the Sanguinarix | Yes |
| Put on the build with the most damage in one click | In part: its weapons, armour and attributes load; equipping has been tried with the two rings |
| Have the game give the offline trophies | Yes, all but the game modifier ones, which the page doesn't offer. Read [the risks](#trophies) first |
| Rings, pendants and consumables, one by one | Not on the page |

Tested on 23 Dec 2026 with one character, first of level 14 and then of 541, and version 2.5.669 of the game, sent from the command line. The page
(start Savesmith with `python core/webserver.py` and choose Lords of the Fallen) runs the same code:

```powershell
python games/lotf/tools/lotf.py download
python games/lotf/tools/lotf.py edit 00 vigor=10000
python games/lotf/tools/lotf.py send <edited zip>
```

## The save

Each character is saved in turns in three images, `sdimg_Save00`, `sdimg_Save00b1` and `sdimg_Save00b2`; the newest isn't
always the first. Savesmith edits all three, each keeping its own state. `sdimg_GeneralSave` and its two copies hold
settings, and go back as they were downloaded. All of them have to be deleted on the PS5 before sending.

Inside each image, `ue4savegame.dpx.sav` is an Unreal Engine 5.1 save with no encryption of its own, the same as on PC:

- A plain GVAS header, the size of the packed data, zlib chunks of 128 KB and the CRC32 of everything before it.
- Unpacked, a length and a list of tagged properties. `PlayerStatsData` has the level, attributes and vigor;
  `PlayerInventoryData`, the items. The game leaves out a value of 0, so Savesmith adds the vigor when it is missing.
- Python's zlib doesn't give the same packed bytes as the game. Chunks that don't change keep the game's own, so a save
  without changes comes back identical; the ones that change load fine.

`tools/lotf_save.py` describes the layout and refuses anything that doesn't match it.

## Weapons and armour

`tools/items.json` has 218 weapons, shields and catalysts and 366 armour pieces. A new one is a row at the end of
`PlayerInventoryData.Content`, as the equipped slots point to rows by position. When the game loads the save it notes each
piece for Weapon Collector and Ironclad, and a weapon at its highest level gives Honed to Perfection at once. Eight of the
ids were corrected from LOTFCalc's own class and icon, as it had them from another table of the game.

## Trophies

**Risks of getting trophies this way.** A trophy that pops can't be taken back. Those that pop together have almost the
same time, in sight of anyone who looks at the profile. It can go against the PlayStation rules, and Sony could penalise
the account; trophy sites can remove it from their rankings. Whoever does it takes on those risks: Savesmith accepts no
liability. The online trophies aren't offered. The page asks for the risks to be accepted before it shows the option.

It writes the only step of the trophy's quest as completed (`Step.0.Completed`), and the game closes the quest and gives the
trophy on loading the save. The bosses' ones, Fallen and Utmost Insight go together, as which is which isn't known.

The three online ones (Comrades, Shared Triumph and No Mercy) have no flag in the save. The shrines of the offerings do
(`Quest.Shrine`), but marking their steps gave no trophy: the coins have to be handed in.

The PS5 keeps the trophies; the save has the game's quest flags, a JSON text in `WorldState`
(`WorldStateSavedData`), where a quest's `Status` is 2 once it is completed. The quests of the collections leave a flag
for each piece found. `tools/lotf_trophies.py` uses only the ones whose name or contents leave no doubt. The rest are
ticked by hand on the page, and the browser remembers them.

## Sources

Weapon and armour ids and names from [LOTFCalc](https://github.com/Slushie7/LOTFCalc) (MIT, see [NOTICE](../../NOTICE)).

Trophy requirements after the [trophy guide of PowerPyx](https://www.powerpyx.com/lords-of-the-fallen-2023-trophy-guide-roadmap/),
in Savesmith's own words. The totals of the collections are its own, from October 2023. Trophy names are the game's.

The layout was learnt from the [PC save editor of KhanMarshaI](https://github.com/KhanMarshaI/Lords-of-the-Fallen---Save-Editor)
and checked on a PS5 save. It has no licence, so none of its code or item list is here; it only served to double-check the ids. The code is Savesmith's own. Not
affiliated with CI Games or Hexworks.
