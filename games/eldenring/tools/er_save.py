"""Read Elden Ring's PS5 save, memory.dat (decrypted), and change runes, attributes, items, the map and graces.

Layout: a 0x70-byte header, ten 0x280000-byte character slots, then the menu data with the list of characters. Unlike the
PC's ER0000.sl2 there is no BND4 container and no MD5 per slot. Inside a slot the item records have different sizes, so
the character data is found by walking them, never at a fixed offset.

Sources of the layout: ClayAmore/ER-Save-Editor (Apache-2.0) for the slot, and the notes of JKamsker/PS5SaveGame-Toolkit
(GPL-3.0) for the PS5 file. oisis/EldenRing-SaveForge (GPL-3.0) documents how the game itself writes item records, its
list of acquired items and the event flags. This code is Savesmith's own.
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
P_FLASKS = 0xF9                                 # u8, u8: charges of the crimson and the cerulean flask
P_POUCHES = 0xBE                                # u8: talisman slots beyond the first, 0-3
MEMORY_STONE, POUCH = 0x4000272E, 0x40002738
# key items, kept in their own rows: these two, the map fragments and the crystal tears of both lands
KEY_ITEMS = {MEMORY_STONE, POUCH, *range(0x40002198, 0x400021AB), *range(0x401EA618, 0x401EA61D),
             *range(0x40002AF8, 0x40002B18), *range(0x401EAF78, 0x401EAFBF, 10)}
SEEDS, MOST_CHARGES = (1, 1, 2, 2, 3, 3, 4, 4, 5, 5), 14     # Golden Seeds for each charge after the first four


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


# ---------- the rest of the slot
# After the held inventory come sections of known size, two of them after a count. `layout` walks them all to the end of
# the data and checks landmarks on the way, so an unexpected version raises instead of being written to.
ACQUIRED_SIZE, ACQUIRED_MOST, FLAGS_SIZE = 8 + 7000 * 16, 7000, 0x1BF99F


@dataclass(frozen=True)
class Layout:
    map_views: int              # the menu data's last view of each map
    acquired: int               # every item ID ever held: u32 count, u32, then (ID, 1) rows
    flags: int                  # event flags
    end: int                    # end of the data; what follows in the slot is leftovers the game doesn't read


def layout(b, c):
    end_of_slot = HEADER + (c.slot + 1) * SLOT_SIZE

    def number(at, most):
        if at + 4 > end_of_slot or _u32(b, at) > most:
            raise FormatError('the character data is not laid out as expected')
        return _u32(b, at)
    p = c.offset + P_BAG + 0x9010 + 0x74 + 0x8C + 0x18          # spells, quick items, gestures
    p += 4 + 8 * number(p, 200_000) + 0x9C + 0x0C               # projectiles, equipment, physick
    if b[p + 4:p + 8] != b'FACE':
        raise FormatError('the character data is not laid out as expected')
    p += 0x12F + 0x6010 + 0x100                                 # face, storage box, gestures
    p += 4 + 4 * number(p, 20_000)                              # regions
    views = p + 0x7D
    if _u32(b, p + 0x79) != 0x1000:
        raise FormatError('unexpected size of the map data')
    acquired = p + 0x10B1
    number(acquired, ACQUIRED_MOST)
    flags = acquired + ACQUIRED_SIZE + 0x40B + 0x1A             # tutorials, deaths and last grace
    p = flags + FLAGS_SIZE + 1
    for most in (0x10000, 0x10000, 0x100000, 0x100000, 0x100000):       # world state, each with its size first
        p += 4 + number(p, most)
    p += 61 + 15 + 0x20004 + 12 + 12                            # position, spawn point, network, weather, time
    if p + 0x10 + 8 + 0x20 + 50 + 0x80 > end_of_slot or _u32(b, p) != c.version or _u32(b, p + 4) != c.version:
        raise FormatError('the character data does not end as expected')
    p += 0x10 + 8 + 0x20                                        # versions, account, PS5 activity
    if any(b[p + 3:p + 50]):
        raise FormatError('the character data does not end as expected')
    return Layout(views, acquired, flags, p + 50 + 0x80)


# ---------- event flags: `blocks` gives the position of each group of 1000 flags
def _flag(blocks, flag):
    return blocks[flag // 1000] * 125 + flag % 1000 // 8, 0x80 >> flag % 8


def flags_on(b, c, flags, blocks):
    at = layout(b, c).flags
    return {f for f in flags for o, bit in [_flag(blocks, f)] if b[at + o] & bit}


def with_flags(b, slot, flags, blocks):
    """A copy with these event flags set; flags already set stay as they are and none is ever cleared."""
    at = layout(b, _editable(b, slot)).flags
    out = bytearray(b)
    for f in flags:
        o, bit = _flag(blocks, f)
        if not 0 <= o < FLAGS_SIZE:
            raise ValueError('unknown flag %d' % f)
        out[at + o] |= bit
    return bytes(out)


# The Land of Shadow stays black, even with its flags, until the menu has a view of that map. SaveForge found the values
# in saves that had been there; only that map's own view is written here, and only if it is empty.
SHADOW_VIEW, SHADOW_VALUES = 0x48, struct.pack('<4fB', 3037, 1869, 7880, 7803, 1)


def with_shadow_view(b, slot):
    at = layout(b, _editable(b, slot)).map_views + SHADOW_VIEW
    if any(b[at:at + 17]):
        return b
    return b[:at] + SHADOW_VALUES + b[at + 17:]



# Where the character has been: one bit a piece of the map, set once seen. What follows it in the same block (two
# coordinates and a number) is not part of it.
SEEN = slice(0x801, 0xFC8)


def fog_cleared(b, c):
    at = layout(b, c).map_views
    return set(b[at + SEEN.start:at + SEEN.stop]) == {0xFF}


def without_fog(b, slot):
    """A copy with every piece of the map seen."""
    at = layout(b, _editable(b, slot)).map_views
    return b[:at + SEEN.start] + b'\xFF' * (SEEN.stop - SEEN.start) + b[at + SEEN.stop:]


# ---------- items, by their full ID: the top digit is the kind
WEAPON, ARMOUR, TALISMAN, GOOD, ASH = 0, 1, 2, 4, 8
HANDLES = {WEAPON: 0x80000000, ARMOUR: 0x90000000, TALISMAN: 0xA0000000, GOOD: GOODS, ASH: 0xC0000000}
SIZES = {WEAPON: 21, ARMOUR: 16, ASH: 8}        # kinds with an item record of their own
AMMO = range(50_000_000, 60_000_000)            # weapons by their ID, but held in stacks
EMPTY = (0, 0xFFFFFFFF, b'')


def _records(b, c):
    """The item records as {index: (handle, ID, rest)}. The low half of a handle is the item's index. The game writes
    ashes of war first, by index, then a record or an empty one for every other index; anything else is refused."""
    count = ITEMS_OLD if c.version <= LAST_OLD_VERSION else ITEMS
    p, rows, used = HEADER + c.slot * SLOT_SIZE + ITEMS_AT, [], {}
    for _ in range(count):
        handle, item = struct.unpack_from('<2I', b, p)
        size = SIZES.get(item >> 28, 8) if handle else 8
        rows.append((handle, item, bytes(b[p + 8:p + size])))
        p += size
    for r in rows:
        if r[0]:
            i = r[0] & 0xFFFF
            if i in used or i >= count or HANDLES.get(r[1] >> 28) != r[0] & 0xF0000000 or r[1] >> 28 not in SIZES:
                raise FormatError('unexpected item record')
            used[i] = r
    if p != c.offset or [r[:1] + r[2:] for r in _in_order(used, count)] != [r[:1] + r[2:] for r in rows]:
        raise FormatError('the item records are not in the expected order')
    return used, count


def _in_order(used, count):
    ashes = {i for i in used if used[i][1] >> 28 == ASH}
    return [used[i] for i in sorted(ashes)] + [used.get(i, EMPTY) for i in range(count) if i not in ashes]


def _acquire(rows, item):
    """Add an ID to the acquired list where the game would: in order, with ashes of war in a group of their own."""
    if item in rows:
        return
    first = next((i for i, r in enumerate(rows) if r >> 28 == ASH), len(rows))
    start, end = (first, len(rows)) if item >> 28 == ASH else (0, first)
    for i in range(end - 1, start, -1):         # an old save may have an unsorted part before the last one
        if rows[i - 1] > rows[i]:
            start = i
            break
    rows.insert(next((i for i in range(start, end) if rows[i] > item), end), item)


def held(b, c):
    """What the character carries, {full ID: amount}. Weapons keep their upgrade and affinity in the ID."""
    used, _ = _records(b, c)
    at, out = c.offset + P_BAG, {}
    keys = at + 4 + 12 * BAG_ROWS + 4
    kinds = {h: k for k, h in HANDLES.items()}
    for handle, n in [r[1:3] for r in bag(b, c)] + [struct.unpack_from('<2I', b, keys + 12 * i) for i in range(KEY_ROWS)]:
        kind = kinds.get(handle & 0xF0000000)
        if not handle or kind is None:
            continue
        item = used[handle & 0xFFFF][1] if kind in SIZES and handle & 0xFFFF in used else kind << 28 | handle & 0x0FFFFFFF
        out[item] = out.get(item, 0) + n
    return out


def flasks(b, c):
    """(charges of both flasks together, their upgrade 0-12), or None if they don't look as expected."""
    charges = b[c.offset + P_FLASKS] + b[c.offset + P_FLASKS + 1]
    levels = set()
    for _, h, _, _ in bag(b, c):
        n = (h & 0x0FFFFFFF) - 1000             # crimson 1000-1025 and cerulean 1050-1075: two IDs a level, empty and full
        if h & 0xF0000000 == HANDLES[GOOD] and 0 <= n % 50 <= 25 and 0 <= n < 100:
            levels.add(n % 50 // 2)
    return (charges, levels.pop()) if len(levels) == 1 and 4 <= charges <= MOST_CHARGES else None


def flask_upgrades(b, c):
    """(Golden Seeds, Sacred Tears) still needed to take the flasks to 14 charges and +12."""
    charges, level = flasks(b, c) or (4, 0)
    return sum(SEEDS[charges - 4:]), 12 - level


def with_items(b, slot, items):
    """A copy with [(full ID, amount to add, most held)] added. Goods and ammunition go to their row if there is one;
    anything else gets a row for each copy. New weapons, armour and ashes of war get a record too, which makes the data
    after the records longer: it moves over the unused end of the slot."""
    c = _editable(b, slot)
    where, used_rows = layout(b, c), bag(b, c)
    used, count = _records(b, c)
    n = _u32(b, where.acquired)
    raw = struct.unpack_from('<%dI' % (2 * n), b, where.acquired + 8)
    marks, acquired = dict(zip(raw[::2], raw[1::2])), list(raw[::2])
    if len(marks) != n or 0 in marks:           # older versions may use longer rows
        raise FormatError('the list of acquired items is not laid out as expected')
    counters = _bag_counters(c)
    last, order = struct.unpack_from('<2I', b, counters)
    at = c.offset + P_BAG
    key_at = at + 4 + 12 * BAG_ROWS + 4         # after the count of key items
    keys = {h: i for i in reversed(range(KEY_ROWS)) for h in [_u32(b, key_at + 12 * i)]}       # 0: the first free row
    if _u32(b, key_at - 4) != sum(1 for i in range(KEY_ROWS) if _u32(b, key_at + 12 * i)):
        raise FormatError('the count of key items does not match')
    rows = {h: [i, amount] for i, h, amount, _ in used_rows}
    place, total = used_rows[-1][0] + 1, len(used_rows)
    generation = next((r[0] & 0x00FF0000 for r in used.values()), 0x00800000)
    free = iter([i for i in range(count) if i not in used])
    out = bytearray(b)
    for item, amount, most in items:
        kind = item >> 28
        stack = kind == GOOD or kind == WEAPON and item in AMMO
        if kind not in HANDLES or not item & 0x0FFFFFFF:
            raise ValueError('unknown item')
        handle = HANDLES[kind] | item & 0x0FFFFFFF
        if kind in SIZES:                       # ammunition already held keeps its record
            handle = next((r[0] for r in used.values() if stack and r[1] == item and r[0] in rows), 0)
        if item in KEY_ITEMS and handle not in rows:
            new, row = handle not in keys, keys.get(handle, keys.get(0))
            if row is None:
                raise ValueError('there is no room for more key items')
            have = 0 if new else _u32(out, key_at + 12 * row + 4)
            if amount < 1 or have + amount > most:
                raise ValueError('the character can hold 1-%d of it' % most)
            struct.pack_into('<I', out, key_at + 12 * row + 4, have + amount)
            if new:
                struct.pack_into('<I', out, key_at + 12 * row, handle)
                struct.pack_into('<I', out, key_at + 12 * row + 8, order * 2 + 1)
                struct.pack_into('<I', out, key_at - 4, _u32(out, key_at - 4) + 1)
                order += 1
                _acquire(acquired, item)
                keys = {h: i for i in reversed(range(KEY_ROWS)) for h in [_u32(out, key_at + 12 * i)]}
            if item == POUCH:                   # the slots it opens are kept apart from the item
                out[c.offset + P_POUCHES] = have + amount
            continue
        if handle in keys and handle:
            raise ValueError('this item is kept with the key items')
        row = rows.get(handle)
        if amount < 1 or amount + (row[1] if stack and row else 0) > most or kind == TALISMAN and row:
            raise ValueError('the character can hold 1-%d of it' % most)
        if stack and row:
            row[1] += amount
            struct.pack_into('<I', out, at + 4 + 12 * row[0] + 4, row[1])
            continue
        _acquire(acquired, item)
        for _ in range(1 if stack else amount):
            if kind in SIZES:
                index = next(free, None)
                if index is None:
                    raise ValueError('the character can hold no more equipment')
                handle = HANDLES[kind] | generation | index
                used[index] = (handle, item, bytes(SIZES[kind] - 8))
            if place >= BAG_ROWS:
                raise ValueError('the inventory is full')
            rows[handle] = [place, amount if stack else 1]
            struct.pack_into('<3I', out, at + 4 + 12 * place, handle, rows[handle][1], order * 2 + 1)
            place, total, order, last = place + 1, total + 1, order + 1, KEY_ROWS + place
    if len(acquired) > ACQUIRED_MOST:
        raise ValueError('the list of acquired items is full')
    struct.pack_into('<I', out, at, total)
    struct.pack_into('<2I', out, counters, last, order)
    struct.pack_into('<I', out, where.acquired, len(acquired))
    struct.pack_into('<%dI' % (2 * len(acquired)), out, where.acquired + 8, *(x for i in acquired for x in (i, marks.get(i, 1))))
    first = HEADER + slot * SLOT_SIZE + ITEMS_AT
    records = b''.join(struct.pack('<2I', h, i) + rest for h, i, rest in _in_order(used, count))
    grown = first + len(records) - c.offset
    if where.end + grown > HEADER + (slot + 1) * SLOT_SIZE:
        raise ValueError('no room left in the save for more equipment')
    # the data moves as one piece; the leftovers after it stay where they are
    out[first:where.end + grown] = records + out[c.offset:where.end]
    out = bytes(out)
    after = _editable(out, slot)                # read it all again before handing it over
    layout(out, after), bag(out, after), _records(out, after)
    return out


def with_goods(b, slot, item, amount, most=99):
    """A copy with `amount` more of a material or consumable, by its ID without the kind."""
    if not 0 < item < 0x10000000:
        raise ValueError('unknown item')
    return with_items(b, slot, [(GOOD << 28 | item, amount, most)])
