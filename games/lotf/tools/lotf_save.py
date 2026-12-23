"""Read a Lords of the Fallen (2023) save, ue4savegame.dpx.sav (decrypted), and change its stats, inventory and flags.

Layout, the same on PS5 and PC: an Unreal GVAS header, the size of the packed data, that data in zlib chunks of 128 KB,
and the CRC32 of everything before it. Unpacked, it is a length and a list of tagged properties, each with its own size.
An edit changes only the bytes of its property (and the sizes around it when the property is new), and every chunk that
stays the same keeps the bytes the game wrote, so a save without changes comes back identical.
"""
import json
import re
import struct
import zlib
from dataclasses import dataclass

CHUNK_TAG, ZLIB = 0x222222229E2A83C1, 3
SAVE_CLASS = '/Script/LOTF2.LOTF2SaveGame'
MAX_VIGOR = 999_999_999                         # Savesmith's own limit
STATS = {'PlayerLevel': 'level', 'PlayerVigor': 'vigor', 'PlayerStrength': 'strength', 'PlayerAgility': 'agility',
         'PlayerEndurance': 'endurance', 'PlayerVitality': 'vitality', 'PlayerFaith': 'radiance',
         'PlayerChaos': 'inferno', 'PlayerHealth': 'health', 'PlayerMana': 'mana', 'PlayerStamina': 'stamina'}


ATTRIBUTES = ('strength', 'agility', 'endurance', 'vitality', 'radiance', 'inferno')
MAX_ATTRIBUTE = 99
SLOTS = 25                                      # 0 and 3: weapons, 13-16: armour, 22-23: rings, 24: pendant


class FormatError(ValueError):
    pass


class _Reader:
    def __init__(self, b, at=0):
        self.b, self.at = b, at

    def take(self, n):
        if n < 0 or self.at + n > len(self.b):
            raise FormatError('the save ends too soon')
        self.at += n
        return self.b[self.at - n:self.at]

    def num(self, fmt):
        return struct.unpack('<' + fmt, self.take(struct.calcsize('<' + fmt)))[0]

    def text(self):
        n = self.num('i')
        raw = self.take(n if n >= 0 else -2 * n)
        return raw[:-1].decode('latin-1') if n >= 0 else raw[:-2].decode('utf-16-le')


@dataclass(frozen=True)
class Tag:
    name: str
    type: str
    size_at: int                # where its size is written
    start: int                  # where its value starts
    end: int


def _tags(b, at, end):
    """The properties between `at` and `end`, and where the 'None' that closes them starts."""
    r, out = _Reader(b, at), []
    while True:
        here = r.at
        name = r.text()
        if name == 'None':
            if r.at > end:
                raise FormatError('a property runs past its end')
            return out, here
        kind, size_at = r.text(), r.at
        size = r.num('i')
        r.take(4)
        if kind == 'StructProperty':
            r.text()
            r.take(16)
        elif kind == 'BoolProperty':
            r.take(1)
        elif kind in ('ByteProperty', 'EnumProperty', 'ArrayProperty', 'SetProperty'):
            r.text()
        elif kind == 'MapProperty':
            r.text()
            r.text()
        if r.num('B'):
            r.take(16)
        start = r.at
        r.take(size)
        if r.at > end:
            raise FormatError('a property runs past its end')
        out.append(Tag(name, kind, size_at, start, r.at))


@dataclass(frozen=True)
class Save:
    header: bytes
    chunks: tuple               # (unpacked, as the game wrote it) of each chunk
    block: int                  # most unpacked bytes in a chunk

    @property
    def body(self):
        return b''.join(raw for raw, _ in self.chunks)


def unpack(b):
    r = _Reader(b)
    if r.take(4) != b'GVAS' or r.num('i') != 5:
        raise FormatError('not a Lords of the Fallen save')
    r.take(4 + 4 + 10)                          # package versions, engine version
    r.text()                                    # engine branch
    r.take(4)
    r.take(20 * r.num('i'))                     # custom versions
    if r.text() != SAVE_CLASS:
        raise FormatError('not a character of Lords of the Fallen')
    header = b[:r.at]
    end = r.num('i') + r.at
    if end + 4 != len(b) or struct.unpack('<I', b[end:])[0] != zlib.crc32(b[:end]):
        raise FormatError('the save does not match its checksum')
    chunks, block = [], 0
    while r.at < end:
        at = r.at
        tag, size, method, packed, full = r.num('Q'), r.num('Q'), r.num('B'), r.num('Q'), r.num('Q')
        if (tag, method) != (CHUNK_TAG, ZLIB) or not 0 < full <= size or chunks and size != block \
                or (r.num('Q'), r.num('Q')) != (packed, full):
            raise FormatError('unexpected packed data')
        block = size
        try:
            raw = zlib.decompress(r.take(packed))
        except zlib.error:
            raise FormatError('unexpected packed data') from None
        if len(raw) != full:
            raise FormatError('unexpected packed data')
        chunks.append((raw, b[at:r.at]))
    s = Save(header, tuple(chunks), block)
    body = s.body
    if r.at != end or len(body) < 4 or struct.unpack_from('<i', body)[0] != len(body) - 4:
        raise FormatError('unexpected size of the data')
    return s


def pack(s, body):
    """The file of save `s` with its data changed to `body`."""
    out = []
    for i in range(0, len(body), s.block):
        raw, k = body[i:i + s.block], i // s.block
        if k < len(s.chunks) and s.chunks[k][0] == raw:
            out.append(s.chunks[k][1])
            continue
        z = zlib.compress(raw)
        out.append(struct.pack('<QQB4Q', CHUNK_TAG, s.block, ZLIB, len(z), len(raw), len(z), len(raw)) + z)
    data = b''.join(out)
    b = s.header + struct.pack('<i', len(data)) + data
    return b + struct.pack('<I', zlib.crc32(b))


@dataclass(frozen=True)
class Character:
    name: str
    date: str                   # when it was saved, as the game writes it: 2026.12.22-18.38.57
    seconds: int                # time played
    stats: dict


def _stats(body):
    """The property PlayerStatsData, the ones inside it by name, and where their 'None' starts."""
    top, _ = _tags(body, 4, len(body))
    found = [t for t in top if t.name == 'PlayerStatsData']
    if len(found) != 1 or found[0].type != 'StructProperty':
        raise FormatError('the save has no character stats')
    inner, close = _tags(body, found[0].start, found[0].end)
    if any(t.name in STATS and t.type != 'IntProperty' for t in inner):
        raise FormatError('unexpected character stats')
    return found[0], {t.name: t for t in inner}, close


def character(b):
    body = unpack(b).body
    top = {t.name: t for t in _tags(body, 4, len(body))[0]}
    _, stats, _ = _stats(body)

    def text(name):
        return _Reader(body, top[name].start).text() if name in top else ''
    return Character(text('PlayerName'), text('Date'),
                     struct.unpack_from('<I', body, top['TimePlayed'].start)[0] if 'TimePlayed' in top else 0,
                     # the game leaves out a value of 0
                     {v: struct.unpack_from('<i', body, stats[k].start)[0] if k in stats else 0 for k, v in STATS.items()})


def world_flags(b):
    """The JSON text where the game keeps its quests and their steps."""
    body = unpack(b).body
    for t in _tags(body, 4, len(body))[0]:
        if t.name == 'WorldState' and t.type == 'StructProperty':
            for u in _tags(body, t.start, t.end)[0]:
                if u.name == 'WorldStateSavedData' and u.type == 'StrProperty':
                    return _Reader(body, u.start).text()
    raise FormatError('the save has no quest flags')


def _text(s):
    return struct.pack('<i', len(s) + 1) + s.encode('ascii') + b'\0'


def with_vigor(b, vigor):
    """A copy of the save where the character holds `vigor`."""
    if not 0 <= vigor <= MAX_VIGOR:
        raise ValueError('vigor must be 0-%d' % MAX_VIGOR)
    s = unpack(b)
    body = bytearray(s.body)
    whole, stats, close = _stats(s.body)
    t = stats.get('PlayerVigor')
    if t:
        struct.pack_into('<i', body, t.start, vigor)
    elif vigor:
        new = _text('PlayerVigor') + _text('IntProperty') + struct.pack('<iiBi', 4, 0, 0, vigor)
        body[close:close] = new
        struct.pack_into('<i', body, whole.size_at, whole.end - whole.start + len(new))
        struct.pack_into('<i', body, 0, len(body) - 4)
    return pack(s, bytes(body))


def with_attributes(b, values):
    """A copy of the save with these attributes, {name: 1-99}, and the level that goes with them: one per point."""
    if not set(values) <= set(ATTRIBUTES) or not all(1 <= v <= MAX_ATTRIBUTE for v in values.values()):
        raise ValueError('attributes must be 1-%d' % MAX_ATTRIBUTE)
    s = unpack(b)
    now = character(b).stats
    body = bytearray(s.body)
    stats = {STATS[k]: t for k, t in _stats(s.body)[1].items() if k in STATS}
    new = dict(values, level=now['level'] + sum(v - now[k] for k, v in values.items()))
    if new['level'] < 1 or not set(new) <= set(stats):
        raise ValueError('cannot set these attributes')
    for k, v in new.items():
        struct.pack_into('<i', body, stats[k].start, v)
    return pack(s, bytes(body))


def with_flags(b, values):
    """A copy of the save with these quest flags, {name: number}: existing ones change in place, new ones go at the end."""
    s = unpack(b)
    outer = [t for t in _tags(s.body, 4, len(s.body))[0] if t.name == 'WorldState']
    inner = [t for t in _tags(s.body, outer[0].start, outer[0].end)[0] if t.name == 'WorldStateSavedData'] if len(outer) == 1 else []
    if len(inner) != 1 or inner[0].type != 'StrProperty':
        raise FormatError('the save has no quest flags')
    outer, inner = outer[0], inner[0]
    text = before = _Reader(s.body, inner.start).text()
    for k, v in values.items():
        text, n = re.subn(r'("%s"\s*:\s*)-?\d+(?=\s*[,}])' % re.escape(k), lambda m: m.group(1) + str(int(v)), text)
        if n > 1 or n == 0 and '"%s"' % k in text:
            raise FormatError('unexpected quest flag')
        if n == 0:                              # as the game separates them
            last = re.search(r'(,\s*)"[^"]+"(\s*:\s*)[^,{}]+?(\s*)}\s*$', text)
            if not last:
                raise FormatError('unexpected quest flags')
            at = last.start(3)
            text = text[:at] + last.group(1) + '"%s"' % k + last.group(2) + str(int(v)) + text[at:]
    if json.loads(text) != {**json.loads(before), **values}:
        raise FormatError('unexpected quest flags')
    wide = struct.unpack_from('<i', s.body, inner.start)[0] < 0
    new = struct.pack('<i', -(len(text.encode('utf-16-le')) // 2 + 1)) + text.encode('utf-16-le') + b'\0\0' if wide else _text(text)
    grow = len(new) - (inner.end - inner.start)
    body = bytearray(s.body)
    body[inner.start:inner.end] = new
    struct.pack_into('<i', body, inner.size_at, len(new))
    struct.pack_into('<i', body, outer.size_at, outer.end - outer.start + grow)
    struct.pack_into('<i', body, 0, len(body) - 4)
    return pack(s, bytes(body))


def with_amounts(b, amounts):
    """A copy of the save where these items, already in the inventory, have another amount: {asset: amount}."""
    s = unpack(b)
    body = bytearray(s.body)
    rows = {_Reader(s.body, r['AssetID'].start).text(): r for r in _inventory(s.body)[4]}
    for asset, n in amounts.items():
        if asset not in rows or n < 1:
            raise ValueError('cannot change %s' % asset)
        struct.pack_into('<i', body, rows[asset]['Stock'].start, n)
        struct.pack_into('<i', body, rows[asset]['UsableStock'].start, n)
    return pack(s, bytes(body))


def _row(asset, stock, level):
    """An inventory row as the game writes it, marked as new."""
    def prop(name, kind, value, extra=b''):
        return _text(name) + _text(kind) + struct.pack('<ii', len(value), 0) + extra + b'\0' + value
    return prop('AssetID', 'NameProperty', _text(asset)) \
        + b''.join(prop(k, 'IntProperty', struct.pack('<i', v)) for k, v in (('Stock', stock), ('UsableStock', stock), ('ItemLevel', level))) \
        + prop('bItemIsNew', 'BoolProperty', b'', b'\1') + prop('bItemIsLocked', 'BoolProperty', b'', b'\0') + _text('None')


def _inventory(body):
    """(PlayerInventoryData, its Content, where the size of its rows is written, where they start, [each row by name])."""
    bag = [t for t in _tags(body, 4, len(body))[0] if t.name == 'PlayerInventoryData']
    content = [t for t in _tags(body, bag[0].start, bag[0].end)[0] if t.name == 'Content'] if len(bag) == 1 else []
    if len(content) != 1 or content[0].type != 'ArrayProperty':
        raise FormatError('the save has no inventory')
    r = _Reader(body, content[0].start)
    n = r.num('i')
    if (r.text(), r.text()) != ('Content', 'StructProperty'):
        raise FormatError('unexpected inventory')
    size_at = r.at
    size = r.num('i')
    r.take(4)
    r.text()
    r.take(16 + 1)
    start = at = r.at
    if start + size != content[0].end:
        raise FormatError('unexpected inventory')
    rows = []
    for _ in range(n):
        tags, close = _tags(body, at, content[0].end)
        rows.append({t.name: t for t in tags})
        at = close + len(_text('None'))
        if [t.name for t in tags] != ['AssetID', 'Stock', 'UsableStock', 'ItemLevel', 'bItemIsNew', 'bItemIsLocked']:
            raise FormatError('unexpected inventory')
    if at != content[0].end:
        raise FormatError('unexpected inventory')
    return bag[0], content[0], size_at, start, rows


def inventory(b):
    """[(asset, stock, level)] in the order of the save; the equipped slots point to these positions."""
    body = unpack(b).body
    return [(_Reader(body, r['AssetID'].start).text(), struct.unpack_from('<i', body, r['Stock'].start)[0],
             struct.unpack_from('<i', body, r['ItemLevel'].start)[0]) for r in _inventory(body)[4]]


def equipped(b):
    """What the character wears, {slot: asset}; the slots are the positions of EquippedGear."""
    body = unpack(b).body
    items = inventory(b)
    return {i: items[n][0] for i, n in enumerate(_worn(body)[1]) if 0 <= n < len(items)}


def _worn(body):
    """Where the slots start, and the position in the inventory of what each one holds (-1: nothing)."""
    bag = _inventory(body)[0]
    gear = [t for t in _tags(body, bag.start, bag.end)[0] if t.name == 'EquippedGear']
    n = struct.unpack_from('<i', body, gear[0].start)[0] if len(gear) == 1 else -1
    if n != SLOTS or gear[0].end - gear[0].start != 4 + 4 * n:
        raise FormatError('unexpected equipment')
    return gear[0].start + 4, struct.unpack_from('<%di' % n, body, gear[0].start + 4)


def with_equipped(b, wear):
    """A copy of the save with these items, already in the inventory, equipped: {slot: asset}."""
    s = unpack(b)
    at, slots = _worn(s.body)
    where = {a: i for i, (a, _, _) in enumerate(inventory(b))}
    if not all(0 <= k < SLOTS and a in where for k, a in wear.items()):
        raise ValueError('cannot equip that')
    now = {k: n for k, n in enumerate(slots) if n not in {where[a] for a in wear.values()}}     # one slot per item
    now.update({k: where[a] for k, a in wear.items()})
    body = bytearray(s.body)
    struct.pack_into('<%di' % SLOTS, body, at, *(now.get(k, -1) for k in range(SLOTS)))
    return pack(s, bytes(body))


def with_items(b, items):
    """A copy of the save with new rows at the end of the inventory: items is [(asset, stock, level)]."""
    s = unpack(b)
    bag, content, size_at, start, rows = _inventory(s.body)
    held = {_Reader(s.body, r['AssetID'].start).text() for r in rows}
    for asset, stock, level in items:
        if asset in held or stock < 1 or level < 0:
            raise ValueError('cannot add %s' % asset)
        held.add(asset)
    new = b''.join(_row(*i) for i in items)
    body = bytearray(s.body)
    body[content.end:content.end] = new
    struct.pack_into('<i', body, content.start, len(rows) + len(items))
    struct.pack_into('<i', body, size_at, content.end - start + len(new))
    struct.pack_into('<i', body, content.size_at, content.end - content.start + len(new))
    struct.pack_into('<i', body, bag.size_at, bag.end - bag.start + len(new))
    struct.pack_into('<i', body, 0, len(body) - 4)
    return pack(s, bytes(body))
