# KCD2 save format (PS5, `.whs`)

**English** · [Español](FORMAT.es.md)

Worked out on `Kingdom_Come_Deliverance_II_PPSA21704_dec.zip` (build `1.5.5p-15316-release_1_5`, 20 Dec 2026).

## PS5 container (already decrypted by GarlicSaves)
- `sdimg_playline0/`: the saves (`autosaveNNN`, `permanentNNN`, `saveNNN`, `exit.whs`) + `sce_sys/` (param.sfo, keystone, icon0.png).
- `sdimg_sce_bu_playline0/`: the system's backup copy. Same files, same size.
- `sdimg_profiles/`: `profile.xml` (settings, no game state).
- `chives.json`: decryption metadata (title, PFS image size, permissions). Needed to encrypt again.

## `.whs` file
| Offset | Size | Content |
|---|---|---|
| 0 | 4 | `FF FF FF FF` |
| 4 | 4 | `xml_len` (u32 LE) |
| 8 | xml_len | `<C_SaveGameDescription>` XML (type, id, date, build, DLCs, location) |
| … | … | Blocks: `u32 comp`, `u32 raw`, zlib data. `comp == 0xFFFFFFFF` = an uncompressed block of `raw` bytes |
| end−48 | 48 | Trailer: `0XBP` + 44 bytes (zero in every sample) |

- 32 KiB blocks (`0x8000`); the last one shorter.
- **No inner encryption** and no visible hash in the trailer.
- Uncompressed data: 4–14 MB. Warhorse's own binary serialisation, with name tables (`strength`, `agility`,
  `vitality`, `speech`, `money`, `inventory`…) and embedded XML blocks with the quest state.

## Uncompressed data: a TLV tree
```
u32 version (23)
node 501 (header, 238 B) | node 500 (world, everything else) | node 506 (empty)
1 trailing byte (0x62)
```
- **Node** = `u16 id | u32 length | content`. The content is a **container** (optional fixed prefix + children that fill
  it exactly) or an opaque **leaf**. Nothing marks which is which: `tools/whs_tree.py` works it out (prefixes tried: 0,
  1, 2, 4, 8, 16, 17, 20, 24, 32, 33, 36 bytes).
- Writing recomputes every length, so inserting a node or changing its size fixes all of its parents.
- Round trip **identical byte for byte** on all 96 saves (`tools/selftest.py`).

### Path to the player (the same in every save)
```
500 → 504 → 29448 → 13609 → 4449 (list of ~6,300 entities) → 4446 (entity)
```
- Entity = a 32-byte prefix (its GUID twice) + fields. Field `0x12F9` is the internal name.
- **Player**: GUID `4c2dcffb-dea1-6263-72d7-b39f4db2d8b5`, name `Dude` (as in KCD1). Children 4857, 4859, 4863, 4864?, 4865, 4867.
- Another `Dude` entity: `4666cffb-dea1-6263-72d7-b39f4db2d666`, with the same structure. Probably Henry's stash (not confirmed).
- **Inventory**: player → 4865 → 7. First child `id 0` (a header with a GUID and a u32 that is not the item count),
  then one `id 1` node per item.
- **Item** (`id 1`): 36 B prefix = instance GUID + u32 (type/category, not confirmed) + class GUID; fields `0` =
  amount, `2` = flags… Instance GUIDs are v1 UUIDs whose node is the console's
  hardware ID (the same in every item of a save).
- Insertion tested: cloning an item adds its size to the 8 ancestor containers and the save reads back fine.
  **Untested on PS5**: the game may keep counters or indexes elsewhere.

## The player's soul (RPG): player → 4859 → 2343
Found by looking for the perk GUIDs of `refs/kcd2-cheat/docs/perks.csv` inside the player entity.

| Field | Content |
|---|---|
| `4997` | **Attributes**: `(u32 id, u32 value)` pairs + `FF FF FF FF`. Ids 0 strength, 1 agility, 2 vitality, 3 speech, 8 unknown |
| `5005` | **Skills**: `(u32 id, u32 value)` pairs + `FF FF FF FF`. Ids from `skills.csv` (0 stealth, 1 horsemanship, 2 warfare, 16 swords, 34 houndmaster…). A skill with no experience has no entry |
| `5003` | 6 × f32 (82.6 / 156.0 / 66.5 / 57.5 / 0 / 6): current vitals. Guess: health, stamina, nourishment, energy, ?, ?. Stamina fits: 156 → 184.1 after test02 raised vitality (max 150 → 185) |
| `4990` | **Unlock list**: `984` records with `4984` = category (8 B), `4990/4985` = GUID, `4989`/`4987` = flags. Mixes perks, codex entries (category `46ce11b01fda7a9a`) and recipes (`88e427d9…` blacksmithing, `cfae6881…` alchemy). A recipe record is just `984 { 4984 = category, 4990 { 4985 = GUID, 4989 = 01 } }`; the category does not say the perk's skill |
| `4990` → `987` | **Unspent perk points**: `123` (u32 n = 10 + n × u16, by attribute id, not confirmed) and `124` (u32 n = 35 + n × u16, **by skill id**: the points not spent yet in that skill's tree). Found with control saves 396 (1 Craftsmanship point) and 399 (the point spent on Seven-League Boots) |
| 4859 → `2344` | **Active buffs** (missing when there are none): prefix `u32 count`, then one `2055` per buff. Its 32-byte prefix = implementation (8 B; `3eb288393a09f53a` = constant buff) + buff GUID + instance id (8 B ending in 01). The carry weight limit isn't in the save (60 + 10 per strength level + perks); the game's `test_huge_inventory` buff (`1a42e06f-…`, cap+1000) added here raises it, up to the game's cap of 600 (tested on PS5; a second one adds nothing) |
| 4859 → `2342` | 11 × f64 (1861.6 / 25722.8 / …): not identified |

- Attribute and skill values **grow through the game** (strength: 90,377 in save038 → 569,681 in save396). They are
  experience, not levels. Nearly all are multiples of 64 → probably fixed point.
- **Tested on PS5 (test02)**: the game works the level out from the experience when it loads. Measured data in
  `tools/levels.py`. Skills: 1.15 M → 24, 1.65 M → 28, **1.8 M → 30 (cap)**. Attributes: 0.9 M → 18, 1.2 M → 22,
  1.6 M → 26, 2.2 M → 28. The main level went up by itself from 17 to 26 (id 8 of 4997 did not change).
  Strength 15 → 18: carry weight 322 → 349 (about +9 per level). Stamina 150 → 185.
- **Raising experience gives NO perk points**: it stayed at 1 point and 109/277 perks. Perks have to be added to the
  4990 list, or the point counter found.
- A skill with no entry in 5005 shows at level 5 (polearms). Shield and dagger have entries but the game's screens don't
  show them.
- Perk categories seen (save396): `becbca9079a78ad4` (65, general perks), `dea10eb16bbf6bfc` (17),
  `2abfa1777218d99d` (14, combat/mastery), `71030bfa19d631fe` (4, dog), `fe9c23bbfef0cdb0` (Magister Dimicator).
- Other parts of the player: `4865/6` (equipment or outfits, not analysed), `2344` (2 `2055` records), `2348/4976`
  (hair and beard: `m_hair_barber_02`, `m_beard_04`).

## Money (groschen)
Money is an inventory item whose class is the GUID `5ef63059-322e-4e1b-abe8-926e100c770e` (the same as in KCD1), stored
as binary little-endian (`bytes_le`). Each stack of coins is a record:

```
01 00 | u32 len | instance GUID (16) | u32 ? | groschen class GUID (16) | 00 00 | 04 00 00 00 | u32 amount
```

- `len = 0x38`: **the player's money**. There is one per save and its value follows the progress (104 in permanent025
  → ~6,000 in save078 → 29,262 in exit.whs). The instance GUID changes now and then.
- `len = 0x2e`: other stacks (loot, chests, NPCs). They come and go.
- `tools/money_scan.py "path/*.whs"` lists the stacks of each save.
- **Tested on PS5 (test01, 20 Dec 2026)**: save396 with the u32 changed from 19908 to 77777 loaded, and the game showed
  about 7,777.8 groschen. The u32 is in **tenths of a groschen** (the game shows value / 10, rounded). `KCD2Save.groschen`
  works in groschen with one decimal. On 21 Dec 2026 a save edited to 8,888.8 and sent back by Savesmith loaded with 8,888.8.
- That load also confirms that **the game takes a re-compressed .whs** (another zlib), with no checksum in the way.

## Tools
- `tools/whs_unpack.py save.whs out.bin`: decompresses.
- `tools/whs_pack.py original.whs edited.bin out.whs`: packs again with the original header and trailer.
- Round trip checked on all 96 saves: the uncompressed data is identical. The compressed bytes are not (another zlib
  implementation), and the PS5 loads it all the same.

## Pending
1. Check on the PS5 that the perk points Savesmith writes show up and can be spent.
2. Confirm which of the 6 values of `5003` is each vital (health, stamina, nourishment…).
3. Find out whether the `sce_bu_` copy has to change too or `playline0` is enough (for now Savesmith edits `playline0`, and
   the PS5 loads the save).
