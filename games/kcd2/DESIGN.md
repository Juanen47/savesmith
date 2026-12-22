# KCD2 editor: what can be edited and next steps

**English** · [Español](DESIGN.es.md)

Kingdom Come: Deliverance II (`PPSA21704`/`PPSA21705`). Status on 21 Dec 2026. The file format is in
[FORMAT.md](FORMAT.md); the transfer with the PS5, in [core/TRANSFER.md](../../core/TRANSFER.md).

## Goal

Let the player change any part of the save as they like, as Save Garage does for GTA VI: from safe, tested edits to an
editor of all the data for advanced users.

## Practices, taken from Save Garage

- Every edit carries a label: **Tested on PS5**, **Experimental** or **May break the save**.
- A copy of the originals before anything is touched; the save is encrypted **before** you are asked to delete the
  one on the console.
- Limits as the game writes them, except for the edits marked "beyond the game".
- The editor of all the data, marked as dangerous.

## Status

| Feature | Status | How |
|---|---|---|
| Money | ✅ Tested on PS5 | u32 in tenths of a groschen in the player's record |
| Skills | ✅ Tested up to 30 | Experience in `5005`; the game works out the level when it loads |
| Attributes | 🟡 Tested up to 28 | Experience in `4997`. Strength raises carry weight (about +9 per level), vitality health |
| Adding items | 🟡 Untested on PS5 | Insert a record in the inventory and recompute the parents' lengths |
| Perk points | ✅ Tested on PS5 | Unspent points per skill in `4990 > 987 > 124`, found with the A/B pair (396 → 399) |
| Attribute perk points | 🟡 In the editor, untested on PS5 | `4990 > 987 > 123`, by attribute id; zero in every save seen |
| Recipes | ✅ Tested on PS5 | Blacksmithing: records in `4990` (blacksmithing + quest groups). Alchemy: as the 'Recipe for…' items, read in the game; written to `4990` they don't show, and one of sneak/hair o' dog/dementia/vitality crashes the game |
| Codex entries | 🔴 Dropped | Category `46ce11b0…`; the 198 missing ones crash the game, and so do thirds 1 and 2 (3 loads). Not in the UI |
| Vitals (god mode) | 🟡 In the editor, untested on PS5 | `5003`, 6 × f32. Health, stamina, nourishment and energy are a guess to check |
| Unlocking perks | 🔴 Pending | Add `984` records to the `4990` list. Risk: perks that exclude each other |
| Trophies | 🟡 Partial | The PS5 doesn't let anyone write them. Counter trophies pop when the game loads the save (8 tested) |

## Roadmap

1. **Perk points at will.** Done in the editor (Perk points tab); waiting for the PS5 test.
2. **God mode.** Identify the vitals in `5003` (health, stamina, nourishment, energy…) with a save of known values, and
   try values above the maximum, labelled experimental.
3. **Item catalogue by category.** Read the names and categories (weapons, armour, potions, food, books…) from the
   game's tables, and show the catalogue by category. The tables belong to the game: Savesmith doesn't publish them; the
   player builds them locally.
4. **Perks.** Unlock them from a list, with their names and warnings about perks that exclude each other. Cap the
   perk points of each skill at the perks it has left: needs the perk → skill table, which is in the game's tables
   (`perk__kcd2.xml`), not in the save.
4b. **Recipes.** Unlock every blacksmithing and alchemy recipe: they sit in the same unlock list (categories
   `88e427d9…` and `cfae6881…`). Free materials can't be done from the save (each recipe's needs are in the game's
   tables); the closest is adding materials to the inventory.
4c. **Weapon damage.** Not in the save: an item keeps its class, condition and flags, and its damage comes from the
   game's tables. One-hit kills go through strength, weapon skills and perks instead.
5. **Editor of all the data.** The save's whole TLV tree, with names for the known fields and raw value editing.
   Labelled "May break the save".
6. **Trophies.** Map each trophy to the conditions the save can set up.
7. **Codex and feats.** Codex entries (general, characters, society, crafts, events, locations) live in the same unlock
   list as recipes and combos (e.g. "Camping", "Hunting", "Locks"). Find how each category's feats are stored and
   whether they can be completed.

## Next PS5 test

**Recipes, kits and codex (21 Dec 2026).** "Al salir 38" with the 49 blacksmithing recipes, both kits and 26 alchemy
recipe papers: all fine, and the papers once read go into the book. Codex: see the table above.

**Trophies (21 Dec 2026).** The game checks the statistics counters (500/504/29448/13614, one 6009 node each) when it
loads a save. Exit save 39 with counters set at the goal popped Under Pressure, Weapon of Choice, Nimble Fingers,
Reforged, High Noon and Overkill on load. Fancy Fighting (EnemiesKilledWithCombo) and Without Protection
(EnemyShieldsDestroyed) were already unlocked on that account, so still unproven. Original Gunslinger and Shiny need
the action in the game. Second test: Bohemian Sniper popped on load; Jack of All Trades didn't (the archery contest
has no counter). Groschen Must Flow didn't pop at 16,293 nor going from 9,990 past 10,000 because
MoneySpentInShops counts tenths of a groschen: with 100,000 it popped on load. The other trophies are awarded by scripts in the game's files at the moment of the action;
the save keeps no trophy list or progress, so they can't be forced. Been There, Done That
(QuestsCompleted at 200) and Lights Out (stealth kill counters) didn't pop. Prepared but not tested: Lent (meat and kill
counters back to 0) and Hic-Hic-Boom (the items it needs).

**Combos and keys (21 Dec 2026): work on a PS5.** All 30 combos (category dea10eb16bbf6bfc, the 'meta' entry when
there is one) and the 76 missing keys, in one save.

**Best gear (21 Dec 2026): loads on a PS5.** Items created from scratch (no copy to start from) work. Each piece
came at its top quality (armour and bow gold, sword and crossbow silver). **Main level:** 15 points in 123[8] showed
nothing; **field 125 works** (15 points showed up in the main level's tree).

**Map (21 Dec 2026): works on a PS5.** Every place shows up for fast travel and the fog is gone. Next: the main
level's own perks (level 29 with a single perk in that branch): find where its points are kept.

**Result of the split test (21 Dec 2026):** autosave393 (every recipe) crashes the game; god mode, strength perk points
and vitals at 100 load. The game cuts vitals back to its maximum on load (100; nourishment up to 150), so god mode
was removed and vitals are capped. The inserted recipe records are built exactly like the game's own, and the unlock
list has no count, so the cause is either one of the recipe GUIDs (DLC or quest recipes) or the payload growing in
size: no edit tested so far changed the save's size. Next test: one save with a single base-game recipe added, and
another with one common item added (a size change somewhere else).

**Derived stats** (carry weight, charisma, conspicuousness, noise, visibility, speed) are not stored in the save: the
game works them out from attributes, perks, gear and active buffs. The PC save editor by Mizkii shows them, but with
fixed values that it neither reads nor writes; PC carry-weight mods change the game tables (Tables.pak), which a PS5
save can't reach. From the save they can only be raised indirectly: strength (carry weight, and +1 charisma every 5
points) and perks such as Mule, which need the same record insertion as recipes.

**21 Dec 2026: the game crashed** with the save below (god mode + recipes + strength points together). Next: the
zip `edited-bisect-20261221-103707_dec.zip` holds one change per save: save399 god mode, autosave393 every recipe,
autosave391 5 strength perk points, autosave390 nourishment and energy at 100 (within the game's limits).


Save: `edited-save399-20261221-010534_dec.zip` (download `20261221-003641`). On top of the 399 it has god mode (health,
stamina and energy at 1000, nourishment at 100), every blacksmithing and alchemy recipe, and 5 strength perk points.
1. It loads. 2. Health, stamina, nourishment and energy: which shows 1000, and does it stay after a while or after
sleeping? 3. The recipe book (blacksmithing and alchemy) lists every recipe. 4. Strength shows 5 perk points to spend.
5. Save, load again, and check that it all stayed.

## Sources

| Source | What it gives | Limits |
|---|---|---|
| [Mizkii/KCD_2_SaveGAme_Editor](https://github.com/Mizkii/KCD_2_SaveGAme_Editor) (MIT) | Container spec (no MD5 on PS5; there is one on PC). Stash = the `playerMasterChest_` entity. Lifetime statistics | Looks for byte patterns; attributes, skills, carry weight and perks aren't really written |
| [pryans/kcd2-cheat](https://github.com/pryans/kcd2-cheat) (no license) | Tables of items, perks, skills and buffs with their GUIDs | No license: local use for analysis only, not redistributed |
