"""Read Elden Ring's PS5 save, memory.dat (decrypted), and change runes, attributes and simple items.

Layout: a 0x70-byte header, ten 0x280000-byte character slots, then the menu data with the list of characters. Unlike the
PC's ER0000.sl2 there is no BND4 container and no MD5 per slot. Inside a slot the item records have different sizes, so
the character data is found by walking them, never at a fixed offset.

Sources of the layout: ClayAmore/ER-Save-Editor (Apache-2.0) for the slot, and the notes of JKamsker/PS5SaveGame-Toolkit
(GPL-3.0) for the PS5 file. This code is Savesmith's own.
"""
import struct
from dataclasses import dataclass

MAGIC, SENTINEL = 0x2C9C01CB, 0x7F7F7F7F
HEADER, SLOTS, SLOT_SIZE = 0x70, 10, 0x280000
MENU_BLOCK = HEADER + SLOTS * SLOT_SIZE         # 0x1900070: version, then the menu data at +0x14C (u32, u32 length)
MENU_SIZE = 0x60000
MENU_DATA = MENU_BLOCK + 0x14C
PROFILE_SIZE = 0x24C                            # one entry per slot in the list of characters
ITEMS_AT, ITEMS, ITEMS_OLD, LAST_OLD_VERSION = 0x20, 0x1400, 0x1400 - 2, 81
ATTRIBUTES = ('vigor', 'mind', 'endurance', 'strength', 'dexterity', 'intelligence', 'faith', 'arcane')
P_ATTRS, P_LEVEL, P_RUNES, P_RUNES_TOTAL, P_NAME, P_CLASS, P_END = 0x34, 0x60, 0x64, 0x68, 0x94, 0xB7, 0x1B0


class FormatError(ValueError):
    pass


@dataclass(frozen=True)
class Character:
    slot: int
    version: int
    name: str
    level: int
    runes: int
    runes_total: int            # runes earned over the whole game
    seconds: int                # time played
    attributes: dict
    offset: int                 # where its data starts in the file
    profile: int                # where its entry in the menu's list starts
    problems: tuple             # checks that failed; a character with any must not be edited


def _u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def _name(b, o):
    raw = bytes(b[o:o + 32]).decode('utf-16-le', 'replace')
    return raw.split('\0', 1)[0]


def _player_offset(b, slot, version):
    """Walk the slot's item records (8 bytes; 21 for a weapon, 16 for armour) to the character data after them."""
    p, end = slot + ITEMS_AT, slot + SLOT_SIZE - P_END
    for _ in range(ITEMS_OLD if version <= LAST_OLD_VERSION else ITEMS):
        if p > end:
            raise FormatError('the item records run past the slot')
        item = _u32(b, p + 4)
        kind = item & 0xF0000000
        p += 21 if item and kind == 0 else 16 if kind == 0x10000000 else 8
    if p > end:
        raise FormatError('the item records run past the slot')
    return p


def characters(b):
    """The characters in use, checked against the copy of their name, level and time in the menu's list."""
    if len(b) < MENU_BLOCK + MENU_SIZE or _u32(b, 0) != MAGIC or _u32(b, 8) != SENTINEL:
        raise FormatError('not an Elden Ring PS5 save (memory.dat)')
    active = MENU_DATA + 8 + _u32(b, MENU_DATA + 4)
    profiles = active + SLOTS
    if profiles + SLOTS * PROFILE_SIZE > MENU_BLOCK + MENU_SIZE:
        raise FormatError('unexpected size of the menu data')
    out = []
    for i in range(SLOTS):
        if b[active + i] > 1:
            raise FormatError('unexpected value in the list of characters')
        if not b[active + i]:
            continue                    # may still hold a deleted character
        slot, prof = HEADER + i * SLOT_SIZE, profiles + i * PROFILE_SIZE
        version = _u32(b, slot)
        p = _player_offset(b, slot, version)
        attrs = dict(zip(ATTRIBUTES, struct.unpack_from('<8I', b, p + P_ATTRS)))
        name, level = _name(b, p + P_NAME), _u32(b, p + P_LEVEL)
        runes, total = _u32(b, p + P_RUNES), _u32(b, p + P_RUNES_TOTAL)
        seconds = struct.unpack_from('<Q', b, slot + 8)[0] // 1000
        bad = []
        if not name or name != _name(b, prof):
            bad.append('name')
        if level != _u32(b, prof + 0x22):
            bad.append('level')
        if not all(1 <= v <= 99 for v in attrs.values()) or sum(attrs.values()) - 79 != level:
            bad.append('attributes')
        if seconds != _u32(b, prof + 0x26):
            bad.append('time')
        if total != _u32(b, prof + 0x2A) or runes > total:
            bad.append('runes')
        out.append(Character(i, version, name, level, runes, total, seconds, attrs, p, prof, tuple(bad)))
    return out


MAX_RUNES = 999_999_999


def _editable(b, slot):
    c = next((c for c in characters(b) if c.slot == slot), None)
    if c is None:
        raise ValueError('no character in slot %d' % slot)
    if c.problems:
        raise ValueError('this character does not pass the checks: ' + ', '.join(c.problems))
    return c


def with_runes(b, slot, runes):
    """A copy of the save where the character in `slot` holds `runes`. What it gains also goes into the total earned,
    which the save keeps twice (character and menu list), as if the runes had been earned by playing."""
    c = _editable(b, slot)
    if not 0 <= runes <= MAX_RUNES:
        raise ValueError('runes must be 0-%d' % MAX_RUNES)
    total = min(c.runes_total + max(0, runes - c.runes), 0xFFFFFFFF)
    out = bytearray(b)
    struct.pack_into('<2I', out, c.offset + P_RUNES, runes, total)
    struct.pack_into('<I', out, c.profile + 0x2A, total)
    return bytes(out)


# Vigor, mind and endurance also set the maximum health, FP and stamina, which the save stores: not written yet.
SAFE_ATTRIBUTES = ('strength', 'dexterity', 'intelligence', 'faith', 'arcane')


def with_attribute(b, slot, name, value):
    """A copy with one attribute changed, and the level that goes with it (their sum minus 79) in both of its places."""
    c = _editable(b, slot)
    if name not in SAFE_ATTRIBUTES:
        raise ValueError('attribute must be one of ' + ', '.join(SAFE_ATTRIBUTES))
    if not c.attributes[name] <= value <= 99:
        raise ValueError('%s must be %d-99' % (name, c.attributes[name]))     # below the class minimum isn't possible
    level = c.level + value - c.attributes[name]
    out = bytearray(b)
    struct.pack_into('<I', out, c.offset + P_ATTRS + 4 * ATTRIBUTES.index(name), value)
    struct.pack_into('<I', out, c.offset + P_LEVEL, level)
    struct.pack_into('<I', out, c.profile + 0x22, level)
    return bytes(out)


# Held inventory: u32 count, 2688 rows, u32 count of key items, 384 rows, then two counters. A row is (handle, amount,
# order * 2 + 1 if new to the player). Counters: the last row in use (384 + its position) and the next order number.
# Goods (materials, consumables) have no item record: their handle is their ID with 0xB at the top.
P_BAG, BAG_ROWS, KEY_ROWS, GOODS = 0x3A4, 2688, 384, 0xB0000000


def bag(b, c):
    """The held rows in use, [(position, handle, amount, order)]; raises if the counters don't add up."""
    at = c.offset + P_BAG
    n, last, order = _u32(b, at), *struct.unpack_from('<2I', b, _bag_counters(c))
    rows = [(i, *struct.unpack_from('<3I', b, at + 4 + 12 * i)) for i in range(BAG_ROWS)]
    used = [r for r in rows if r[1]]
    if len(used) != n or not n:
        raise FormatError('the item count does not match the inventory')
    if last != KEY_ROWS + used[-1][0] or max(r[3] for r in used) // 2 >= order:
        raise FormatError('the inventory counters do not match its rows')
    return used


def _bag_counters(c):
    return c.offset + P_BAG + 4 + 12 * BAG_ROWS + 4 + 12 * KEY_ROWS


def with_goods(b, slot, item, amount, most=99):
    """A copy with `amount` more of a material or consumable: added to its row, or as a new row after the last one."""
    c = _editable(b, slot)
    used = bag(b, c)
    at, handle = c.offset + P_BAG, GOODS | item
    if not 0 < item < 0x10000000:
        raise ValueError('unknown item')
    keys = at + 4 + 12 * BAG_ROWS + 4
    if any(_u32(b, keys + 12 * i) == handle for i in range(KEY_ROWS)):
        raise ValueError('this item is kept with the key items')
    row = next((r for r in used if r[1] == handle), None)
    if not 0 < amount + (row[2] if row else 0) <= most or amount < 1:
        raise ValueError('the character can hold 1-%d of it' % most)
    out = bytearray(b)
    if row:
        struct.pack_into('<I', out, at + 4 + 12 * row[0] + 4, row[2] + amount)
        return bytes(out)
    i, n = used[-1][0] + 1, len(used)
    if i >= BAG_ROWS:
        raise ValueError('the inventory is full')
    last, order = struct.unpack_from('<2I', b, _bag_counters(c))
    struct.pack_into('<3I', out, at + 4 + 12 * i, handle, amount, order * 2 + 1)
    struct.pack_into('<I', out, at, n + 1)
    struct.pack_into('<2I', out, _bag_counters(c), last + 1, order + 1)
    return bytes(out)
