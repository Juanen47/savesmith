"""KCD2 save model on top of whs_tree: the player, the inventory and money.

Found in the samples (build 1.5.5, PS5):
    player entity: a node with a 32-byte prefix (its GUID twice) holding a field 0x12F9 that starts b'Dude\\0'.
                   Two such entities exist; the player is GUID 4c2dcffb-dea1-6263-72d7-b39f4db2d8b5 (same in every save).
                   The other, 4666cffb-dea1-6263-72d7-b39f4db2d666, has the same layout (likely Henry's stash).
    inventory:     player -> child 4865 -> child 7 (first child id 0: a header; then one id-1 node per item)
    item (id 1):   prefix 36 bytes = instance GUID (16, bytes_le) + u32 + class GUID (16, bytes_le),
                   then fields: id 0 = amount (u32), id 2 = flags (u32), ...
    money:         items whose class is the groschen GUID; the player's purse is the only one in the inventory
"""
import copy
import secrets
import struct
import uuid

import whs_tree as T
from whs_unpack import unpack
from whs_pack import pack

GROSCHEN = uuid.UUID('5ef63059-322e-4e1b-abe8-926e100c770e')
PLAYER_NAME_FIELD = 0x12F9
PLAYER_GUID = uuid.UUID('4c2dcffb-dea1-6263-72d7-b39f4db2d8b5')
STASH_GUID = uuid.UUID('4666cffb-dea1-6263-72d7-b39f4db2d666')
INVENTORY_PARENT = 4865
INVENTORY = 7
ITEM = 1
F_AMOUNT = 0
F_CONDITION = 1          # f32 wear: 0 = as new, grows as it gets damaged (armour 0.11 -> 0.35 over many saves);
                         # missing = as new. Negative seen on a forged sword (-0.24): better than new, scale unknown
F_FLAGS = 2              # u32, 0x00000200 on 679 of 760 items seen; bit 0 set = worn by the player
F_DIRT = 11              # f32 dirt and blood, 0 = clean .. 1 (went to 1.0 and back to 0.004 after a wash)
FLAG_EQUIPPED = 0x1
DEFAULT_FLAGS = 0x00000200


class Item:
    """An inventory item node, read and written in place."""

    def __init__(self, node):
        self.node = node

    @property
    def instance(self):
        return uuid.UUID(bytes_le=self.node.prefix[:16])

    @property
    def kind(self):
        return struct.unpack_from('<I', self.node.prefix, 16)[0]

    @property
    def cls(self):
        return uuid.UUID(bytes_le=self.node.prefix[20:36])

    def field(self, fid):
        for c in self.node.children:
            if c.id == fid and not c.is_container:
                return c
        return None

    @property
    def amount(self):
        f = self.field(F_AMOUNT)
        return struct.unpack('<I', f.data)[0] if f is not None and len(f.data) == 4 else None

    @amount.setter
    def amount(self, value):
        f = self.field(F_AMOUNT)
        if f is None or len(f.data) != 4:
            raise ValueError('item has no amount field')
        if not 0 <= value <= 0xFFFFFFFF:
            raise ValueError('amount out of range')
        f.data = struct.pack('<I', value)

    def _f32(self, fid):
        f = self.field(fid)
        return struct.unpack('<f', f.data)[0] if f is not None and len(f.data) == 4 else None

    @property
    def equipped(self):
        f = self.field(F_FLAGS)
        return f is not None and len(f.data) == 4 and bool(struct.unpack('<I', f.data)[0] & FLAG_EQUIPPED)

    @property
    def wear(self):
        """0 = as new (also when the save omits it); higher = more damaged."""
        v = self._f32(F_CONDITION)
        return 0.0 if v is None else v

    @property
    def dirt(self):
        v = self._f32(F_DIRT)
        return 0.0 if v is None else v

    def repair(self, clean=True):
        """Back to as new (and clean), in place: only rewrites values the save already holds, so its size
        doesn't change. A wear below 0 (better than new) is kept."""
        changed = False
        f = self.field(F_CONDITION)
        if f is not None and len(f.data) == 4 and struct.unpack('<f', f.data)[0] > 0:
            f.data = struct.pack('<f', 0.0); changed = True
        f = self.field(F_DIRT)
        if clean and f is not None and len(f.data) == 4 and struct.unpack('<f', f.data)[0] > 0:
            f.data = struct.pack('<f', 0.0); changed = True
        return changed

    def __repr__(self):
        return 'Item(%s, class=%s, kind=%d, amount=%s)' % (self.instance, self.cls, self.kind, self.amount)


class KCD2Save:
    def __init__(self, path):
        self.path = path
        self.xml, _, raw, self.trailer = unpack(path)
        self.tree = T.parse(raw)
        self.player = self._find_player()
        self.inventory = self._find_inventory()

    # ---- locate
    def _entity(self, guid):
        want = guid.bytes_le * 2
        found = [n for _, n in self.tree.walk() if n.is_container and n.prefix == want
                 and any(c.id == PLAYER_NAME_FIELD and not c.is_container and c.data.startswith(b'Dude\0')
                         for c in n.children)]
        if len(found) != 1:
            raise ValueError('expected one entity %s, found %d' % (guid, len(found)))
        return found[0]

    def _find_player(self):
        return self._entity(PLAYER_GUID)

    def _find_inventory(self, owner=None):
        for c in (owner or self.player).children:
            if c.id == INVENTORY_PARENT and c.is_container:
                for g in c.children:
                    if g.id == INVENTORY and g.is_container:
                        return g
        raise ValueError('player inventory not found')

    # ---- items
    def items(self):
        return [Item(n) for n in self.inventory.children if n.id == ITEM and n.is_container and len(n.prefix) == 36]

    def purses(self):
        """The groschen stacks in the player's inventory: usually one, sometimes two, none in the prologue."""
        return [i for i in self.items() if i.cls == GROSCHEN]

    def purse(self):
        purses = self.purses()
        if len(purses) != 1:
            raise ValueError('expected one groschen stack in the inventory, found %d' % len(purses))
        return purses[0]

    @property
    def money(self):
        """Total groschen the player carries (None when there is no stack to edit)."""
        purses = self.purses()
        return sum(p.amount for p in purses) if purses else None

    @money.setter
    def money(self, total):
        purses = self.purses()
        if not purses:
            raise ValueError('the player has no groschen stack to edit')
        rest = sum(p.amount for p in purses) - max(p.amount for p in purses)
        if total < rest:
            raise ValueError('total below what the other stacks hold (%d)' % rest)
        max(purses, key=lambda p: p.amount).amount = total - rest

    # The amount field holds tenths of a groschen: the game shows amount / 10 (PS5 test, 20/12/2026).
    @property
    def groschen(self):
        raw = self.money
        return None if raw is None else raw / 10

    @groschen.setter
    def groschen(self, value):
        tenths = round(value * 10)
        if abs(tenths - value * 10) > 1e-6:
            raise ValueError('groschen take at most one decimal')
        self.money = tenths

    def add_item(self, cls, amount=None, kind=1):
        """Insert a new item of class `cls` built the way most game-written items are: flags (field 2) =
        0x00000200, an amount field (0) only when given, no condition field. kind 1 is the most common
        value in player inventories (its meaning isn't known). Experimental: not tested on a PS5 yet."""
        cls = uuid.UUID(str(cls))
        # the node of the save's own instance GUIDs (the console's ID); a random multicast node if there are none
        node_hint = self.items()[0].node.prefix[10:16] if self.items() else (secrets.randbits(48) | 1 << 40).to_bytes(6, 'big')
        inst = uuid.uuid1(node=int.from_bytes(node_hint, 'big'))
        kids = []
        if amount is not None:
            if not 0 < amount <= 0xFFFFFFFF:
                raise ValueError('amount out of range')
            kids.append(T.Node(F_AMOUNT, None, struct.pack('<I', amount)))
        kids.append(T.Node(F_FLAGS, None, struct.pack('<I', DEFAULT_FLAGS)))
        node = T.Node(ITEM, kids, b'', None, inst.bytes_le + struct.pack('<I', kind) + cls.bytes_le)
        self.inventory.children.append(node)
        return Item(node)

    def add_item_like(self, template, cls=None, amount=None):
        """Insert a copy of an existing item (a new instance GUID, optionally another class and amount)."""
        node = copy.deepcopy(template.node)
        node.offset = None
        inst = uuid.uuid1(node=int.from_bytes(template.node.prefix[10:16], 'big'))
        pre = bytearray(node.prefix)
        pre[:16] = inst.bytes_le
        if cls is not None:
            pre[20:36] = uuid.UUID(str(cls)).bytes_le
        node.prefix = bytes(pre)
        item = Item(node)
        if amount is not None:
            item.amount = amount
        idx = self.inventory.children.index(template.node) + 1
        self.inventory.children.insert(idx, node)
        return item

    # ---- write
    def raw(self):
        return T.serialize(self.tree)

    def save(self, out_path):
        data = pack(self.xml, self.raw(), self.trailer)
        with open(out_path, 'wb') as f:
            f.write(data)
        return out_path


# ---- soul (RPG data): player -> 4859 -> 2343
SOUL = 4859
SOUL_CORE = 2343
F_STATS = 4997          # attributes: (u32 id, u32 value)* + 0xFFFFFFFF; ids 0-3 = strength, agility, vitality, speech; 8 = ?
F_VITALS = 5003         # 6 x f32 (current vitals; meaning of each not confirmed)
F_SKILLS = 5005         # skills: (u32 id, u32 value)* + 0xFFFFFFFF; ids as in kcd2-cheat docs/skills.csv
F_PERKS = 4990          # list of 984 records: 4984 = category (8 bytes), 4990/4985 = GUID, 4990/4989 and 4987 = flags
ATTRIBUTES = {0: 'strength', 1: 'agility', 2: 'vitality', 3: 'speech', 8: 'main_level',
              9: 'prestige'}   # 9: a guess, untested (last of the 10 slots in list 123; Legacy of the Forge's Prestige, 0-30).
# 8: its xp in 4997 (doesn't move: the level shown is worked out); points: see MAIN_LEVEL_POINTS
SKILLS = {0: 'stealth', 1: 'horsemanship', 2: 'warfare', 3: 'bard', 4: 'thievery', 6: 'alchemy', 7: 'cooking',
          8: 'craftsmanship', 10: 'fishing', 11: 'mining', 12: 'first_aid', 13: 'drinking', 14: 'survival',
          15: 'defence', 16: 'swords', 17: 'heavy_weapons', 19: 'marksmanship', 20: 'shield', 22: 'dagger',
          23: 'polearms', 24: 'unarmed', 26: 'scholarship', 27: 'tailoring', 28: 'armourer', 29: 'weaponsmithing',
          30: 'shoemaking', 31: 'gunsmith', 32: 'bowyery', 33: 'gambling', 34: 'houndmaster'}


def _read_pairs(data):
    out, p = {}, 0
    while p + 4 <= len(data):
        k = struct.unpack_from('<I', data, p)[0]
        if k == 0xFFFFFFFF:
            break
        out[k] = struct.unpack_from('<I', data, p + 4)[0]
        p += 8
    return out


def _write_pairs(pairs):
    return b''.join(struct.pack('<II', k, v) for k, v in sorted(pairs.items())) + b'\xff\xff\xff\xff'


def _soul_core(save):
    soul = next(c for c in save.player.children if c.id == SOUL and c.is_container)
    return next(c for c in soul.children if c.id == SOUL_CORE and c.is_container)


def _core_field(save, fid):
    return next(c for c in _soul_core(save).children if c.id == fid)


def get_pairs(save, fid):
    return _read_pairs(_core_field(save, fid).data)


def set_pairs(save, fid, pairs):
    _core_field(save, fid).data = _write_pairs(pairs)


def perk_entries(save):
    """[(category hex, GUID)] of the soul's unlocked list (perks, codex entries and recipes together)."""
    out = []
    for r in _core_field(save, F_PERKS).children:
        if r.id != 984 or not r.is_container:
            continue
        kids = {c.id: c for c in r.children}
        rec = kids.get(F_PERKS)
        if 4984 not in kids or rec is None or not rec.is_container:
            continue        # a record the parser split another way: it holds no perk GUID we can read
        inner = {c.id: c for c in rec.children}
        if 4985 not in inner or inner[4985].is_container or len(inner[4985].data) != 16:
            continue
        out.append((kids[4984].data.hex(), uuid.UUID(bytes_le=inner[4985].data)))
    return out


KCD2Save.attributes = property(lambda self: get_pairs(self, F_STATS))
KCD2Save.skills = property(lambda self: get_pairs(self, F_SKILLS))
KCD2Save.perk_entries = perk_entries


# ---- unspent perk points: soul core -> 4990 -> 987, tested against save396 (1 Craftsmanship point) and save399 (spent)
F_PERK_STATE = 987        # in the 4990 list: 123 = attribute points, 124 = skill points, 125 = u16 (?)
PERK_POINTS_ATTRS = 123   # u32 n (10) + n x u16, by attribute id (all zero in every sample: not confirmed)
PERK_POINTS_SKILLS = 124  # u32 n (35) + n x u16, by skill id: the points not spent yet in that skill's tree
PERK_POINTS_MAX = 0xFFFF


def _perk_state(save):
    """The 987 node with its three children as plain leaves. The tree parser can't tell them from containers (their
    content looks like empty child nodes), so they are rebuilt from the node's own bytes."""
    st = next(c for c in _core_field(save, F_PERKS).children if c.id == F_PERK_STATE)
    if st.is_container and all(not c.is_container for c in st.children) and {c.id for c in st.children} >= {123, 124}:
        return st
    out = bytearray()
    T._emit(st, out)
    body, kids, p = bytes(out[T.HDR:]), [], 0
    while p < len(body):
        nid, ln = struct.unpack_from('<HI', body, p)
        kids.append(T.Node(nid, data=body[p + T.HDR:p + T.HDR + ln]))
        p += T.HDR + ln
    if p != len(body) or {k.id for k in kids} < {123, 124}:
        raise ValueError('unexpected layout of the perk point list')
    st.children, st.prefix, st.data = kids, b'', b''
    return st


def _points_leaf(save, fid):
    return next(c for c in _perk_state(save).children if c.id == fid)


def get_perk_points(save, fid=PERK_POINTS_SKILLS):
    """{id: unspent points} for skills (default) or attributes, ids as in SKILLS / ATTRIBUTES."""
    d = _points_leaf(save, fid).data
    n = struct.unpack_from('<I', d)[0]
    if len(d) != 4 + 2 * n:
        raise ValueError('unexpected size of perk point list %d' % fid)
    return dict(enumerate(struct.unpack_from('<%dH' % n, d, 4)))


def set_perk_points(save, points, fid=PERK_POINTS_SKILLS):
    """Write {id: points}; ids not given keep their value. The list keeps its size."""
    leaf = _points_leaf(save, fid)
    cur = get_perk_points(save, fid)
    for k, v in points.items():
        if k not in cur:
            raise ValueError('id %d is outside the perk point list (0-%d)' % (k, len(cur) - 1))
        if not 0 <= int(v) <= PERK_POINTS_MAX:
            raise ValueError('perk points must be 0-%d' % PERK_POINTS_MAX)
        cur[k] = int(v)
    leaf.data = struct.pack('<I%dH' % len(cur), len(cur), *[cur[i] for i in range(len(cur))])


KCD2Save.perk_points = property(lambda self: get_perk_points(self))

# The main level's unspent perk points: 125, a lone u16 next to the two lists. 15 written there showed up in the
# game on a PS5 (21 Dec 2026); 15 in 123[8] had shown nothing.
MAIN_LEVEL_POINTS = 125


def get_main_level_points(save):
    d = _points_leaf(save, MAIN_LEVEL_POINTS).data
    if len(d) != 2:
        raise ValueError('unexpected size of field 125')
    return struct.unpack('<H', d)[0]


def set_main_level_points(save, n):
    if not 0 <= int(n) <= PERK_POINTS_MAX:
        raise ValueError('perk points must be 0-%d' % PERK_POINTS_MAX)
    get_main_level_points(save)
    _points_leaf(save, MAIN_LEVEL_POINTS).data = struct.pack('<H', int(n))


# ---- recipes: records in the unlock list (4990), the same as perks but with a category of their own
# Learnt combos sit in this category (save399: 'Combo Mittlehau meta' and 'Combo Zvedak loktem Unarmed').
COMBO_CATEGORY = bytes.fromhex('dea10eb16bbf6bfc')
RECIPE_CATEGORY = {'blacksmithing': bytes.fromhex('88e427d97b55bcac'), 'alchemy': bytes.fromhex('cfae68812d112f42')}


def add_unlock(save, category, guid):
    """Append one unlock record (984: 4984 = category, 4990 { 4985 = GUID, 4989 = 01 }), as the game writes a learnt
    recipe. It goes before the 987 node (the perk points), which closes the list. Returns False if it was there."""
    if any(g == guid for _, g in perk_entries(save)):
        return False
    lst = _core_field(save, F_PERKS)
    rec = T.Node(984, children=[
        T.Node(4984, data=bytes(category)),
        T.Node(F_PERKS, children=[T.Node(4985, data=guid.bytes_le), T.Node(4989, data=b'\x01')]),
    ])
    at = next((i for i, c in enumerate(lst.children) if c.id == F_PERK_STATE), len(lst.children))
    lst.children.insert(at, rec)
    return True


# ---- vitals: soul core -> 5003, 6 x f32. Which is which is a guess from save399 (82.6 / 184.1 / 66.5 / 57.5 / 0 / 11.9)
# and from stamina rising with vitality (150 -> 185 at test02); checked against the game in the next PS5 test.
VITALS = ('health', 'stamina', 'nourishment', 'energy', 'unknown_4', 'unknown_5')


def get_vitals(save):
    d = _core_field(save, F_VITALS).data
    if len(d) != 4 * len(VITALS):
        raise ValueError('unexpected size of the vitals field: %d' % len(d))
    return dict(zip(VITALS, struct.unpack('<6f', d)))


def set_vitals(save, values):
    cur = get_vitals(save)
    for k, v in values.items():
        if k not in cur:
            raise ValueError('unknown vital %r' % k)
        v = float(v)
        if not 0 <= v <= 100000:
            raise ValueError('a vital must be 0-100000')
        cur[k] = v
    _core_field(save, F_VITALS).data = struct.pack('<6f', *[cur[k] for k in VITALS])


KCD2Save.vitals = property(lambda self: get_vitals(self))


# ---- carry weight
# The limit isn't in the save: the game works it out (60 + 10 per strength level, plus perks). What the save does hold is
# each character's active buffs: soul 4859 -> 2344 (prefix u32 count) -> one 2055 per buff, whose 32-byte prefix is the
# buff's implementation (8 bytes, the same for every constant buff: Pack Mule's, for one) + its GUID + an instance id
# (8 bytes, the last one 01). The game's own table has a constant buff with cap+1000, 'test_huge_inventory'.
# Tested on a PS5 (22 Dec 2026): with one buff the limit shows 600, and with two as well. 600 is the game's cap.
ACTIVE_BUFFS = 2344
BUFF = 2055
CONSTANT_BUFF = bytes.fromhex('3eb288393a09f53a')
HUGE_INVENTORY = uuid.UUID('1a42e06f-41c2-4d0a-bcf7-935b0c87a56a')
CARRY_STEP = 1000
CARRY_MAX = 1               # more change nothing
CARRY_LIMIT = 600


def _soul(save):
    return next(c for c in save.player.children if c.id == SOUL and c.is_container)


def _is_huge(n):
    return n.id == BUFF and n.is_container and n.prefix[8:24] == HUGE_INVENTORY.bytes_le


def get_carry_bonus(save):
    """How many +1000 carry weight buffs the player has."""
    lst = next((c for c in _soul(save).children if c.id == ACTIVE_BUFFS and c.is_container), None)
    return sum(1 for n in lst.children if _is_huge(n)) if lst else 0


def set_carry_bonus(save, n):
    """Leave the player with n +1000 carry weight buffs (0 takes them off)."""
    if not 0 <= n <= CARRY_MAX:
        raise ValueError('the carry weight bonus goes from 0 to %d' % (CARRY_MAX * CARRY_STEP))
    soul = _soul(save)
    lst = next((c for c in soul.children if c.id == ACTIVE_BUFFS), None)
    if lst is not None and (not lst.is_container or len(lst.prefix) != 4
                            or struct.unpack('<I', lst.prefix)[0] != len(lst.children)):
        raise ValueError('the list of active buffs is not as expected')
    keep = [c for c in lst.children if not _is_huge(c)] if lst else []
    for _ in range(n):
        prefix = CONSTANT_BUFF + HUGE_INVENTORY.bytes_le + secrets.token_bytes(7) + b'\x01'
        keep.append(T.Node(BUFF, prefix=prefix, children=[
            T.Node(38119, prefix=bytes(4), children=[T.Node(0), T.Node(0)]),
            T.Node(3, children=[T.Node(43659)])]))
    if not keep:
        if lst is not None:
            soul.children.remove(lst)
        return
    if lst is None:
        lst = T.Node(ACTIVE_BUFFS, children=[])
        soul.children.append(lst)
    lst.children, lst.prefix = keep, struct.pack('<I', len(keep))


# ---- world map (found 21 Dec 2026 comparing two saves 3 minutes apart: Troskovice -> Tachov discovered)
# 500 -> 504 -> 29448 -> 13613 -> 17506: u64 n + n x (16-byte GUID, u32 state); 74 places, state 0 = hidden,
#                                       2 = discovered (fast travel). Fixed size: same in every save.
# 500 -> 504 -> 29449 -> 1 -> one child per region (trosecko, kutnohorsko): name\0 + u32 0 + u16 1600 + u32 len +
#   the explored grid: 256 cells (16 x 16), each u32 1 = fog, or u32 0 + u16 1600 + u32 len + a 16-cell sub-grid
#   whose cells are u32 1 = fog, u32 2 = explored, or u32 0 + u16 1600 + u32 8 + (u32 1, u32 bitmask) = part.
MAP_PLACES = (500, 504, 29448, 13613, 17506)
MAP_FOG = (500, 504, 29449, 1)
PLACE_DISCOVERED = 2
_GRID = 1600


def _path(save, ids):
    nodes, n = save.tree.nodes, None
    for i in ids:
        n = next((c for c in nodes if c.id == i), None)
        if n is None:
            return None
        nodes = n.children or []
    return n


def map_places(save):
    """[(guid, state)] of the places on the map (fast travel destinations)."""
    n = _path(save, MAP_PLACES)
    if n is None or n.children is not None:
        return []
    k = struct.unpack_from('<Q', n.data)[0]
    if len(n.data) != 8 + 20 * k:
        raise ValueError('unexpected size of the map place list')
    return [(uuid.UUID(bytes_le=n.data[8 + 20 * i:24 + 20 * i]), struct.unpack_from('<I', n.data, 24 + 20 * i)[0])
            for i in range(k)]


def discover_all_places(save):
    """Every place on the map to discovered; returns how many changed. Same size."""
    n = _path(save, MAP_PLACES)
    if n is None or n.children is not None:
        raise ValueError('the map place list was not found')
    d = bytearray(n.data)
    k = struct.unpack_from('<Q', d)[0]
    changed = 0
    for i in range(k):
        if struct.unpack_from('<I', d, 24 + 20 * i)[0] != PLACE_DISCOVERED:
            struct.pack_into('<I', d, 24 + 20 * i, PLACE_DISCOVERED)
            changed += 1
    n.data = bytes(d)
    return changed


def _emit_body(node):
    out = bytearray()
    T._emit(node, out)
    return bytes(out[6:])           # u16 id + u32 length, then the body


def _fog_regions(save):
    """[(child node, name, state, grid bytes or None)] per region. After the name: u32 state; 0 = a grid follows
    (u16 1600 + u32 len + grid), 2 = the whole region explored (what the game wrote after Savesmith cleared the fog)."""
    parent = _path(save, MAP_FOG)
    out = []
    for c in (parent.children if parent is not None and parent.children else []):
        body = c.data if c.children is None else _emit_body(c)
        end = body.index(b'\0')
        name = body[:end].decode('ascii', 'replace')
        state = struct.unpack_from('<I', body, end + 1)[0]
        grid = None
        if state == 0:
            n, ln = struct.unpack_from('<HI', body, end + 5)
            if n != _GRID or end + 11 + ln != len(body):
                raise ValueError('unexpected map grid for %s' % name)
            grid = body[end + 11:]
        elif end + 5 != len(body):
            raise ValueError('unexpected map state for %s' % name)
        out.append((c, name, state, grid))
    return out


def _grid_stats(grid, depth=0):
    """(explored, total) small cells: a top cell holds 16 sub cells."""
    i, done, total = 0, 0, 0
    while i < len(grid):
        tag = struct.unpack_from('<I', grid, i)[0]; i += 4
        if tag == 0:
            n, ln = struct.unpack_from('<HI', grid, i); sub = grid[i + 6:i + 6 + ln]; i += 6 + ln
            if depth == 0:
                d, t = _grid_stats(sub, 1); done += d; total += t
            else:
                done += 0.5; total += 1          # partly explored
        else:
            total += 16 if depth == 0 else 1
            done += (16 if depth == 0 else 1) if tag == 2 else 0
    return done, total


def map_explored(save):
    """{region: fraction explored}."""
    out = {}
    for _, name, state, grid in _fog_regions(save):
        if grid is None:
            out[name] = 1.0 if state == PLACE_DISCOVERED else 0.0
        else:
            d, t = _grid_stats(grid)
            out[name] = d / t if t else 0.0
    return out


def reveal_map(save):
    """Clear the fog in every region: write the region as wholly explored (name + u32 2), the form the game
    itself wrote after a save with a fully explored grid was played (21 Dec 2026). Shrinks the save."""
    regions = _fog_regions(save)
    for node, name, _, _ in regions:
        node.children = None
        node.prefix = b''
        node.data = name.encode('ascii') + b'\0' + struct.pack('<I', 2)
    return [name for _, name, _, _ in regions]


# ---- lifetime statistics: under 500/504/29448/13614, one 6009 node per stat: name\0 + u16 type + u32 len + value.
# Type 0x378f is a u32 counter (EnemiesKilled, MoneySpentInShops, SkirmishesWonWhileBleeding…); the trophies that
# count something read these.
STATS = (500, 504, 29448, 13614)
STAT_U32 = 0x378f
STAT_F64 = (0x3790, 0x37a3)     # doubles: DamageDealt, TimeSkipped… and MaximumDistanceOfCrossbowHeadshot


def _payload(n):
    """A node's payload bytes; some stats parse as containers by chance (their name splits into nodes)."""
    if not n.is_container:
        return n.data
    body = bytearray(n.prefix)
    for c in n.children:
        T._emit(c, body)
    return bytes(body)


def _stat_nodes(save):
    """(name, node, bytes after the name) of every stat."""
    box = _path(save, STATS)
    for n in (box.children if box is not None and box.is_container else []):
        d = _payload(n) if n.id == 6009 else b''
        if b'\0' in d:
            name, rest = d.split(b'\0', 1)
            if len(rest) >= 6 and name.isascii() and name.decode('ascii').isidentifier():
                yield name.decode('ascii'), n, rest


def get_stats(save):
    """{name: value} of the counters: int for the u32 ones, float for the doubles."""
    out = {}
    for name, _, rest in _stat_nodes(save):
        tag, ln = struct.unpack_from('<HI', rest, 0)
        if tag == STAT_U32 and ln == 4 and len(rest) == 10:
            out[name] = struct.unpack_from('<I', rest, 6)[0]
        elif tag in STAT_F64 and ln == 8 and len(rest) == 14:
            out[name] = struct.unpack_from('<d', rest, 6)[0]
    return out


def set_stats(save, values):
    """Rewrite counters in place (same size, same type). Returns the names written; unknown names raise."""
    left = dict(values)
    for name, n, rest in _stat_nodes(save):
        if name not in left:
            continue
        tag, ln = struct.unpack_from('<HI', rest, 0)
        v = left.pop(name)
        if tag == STAT_U32 and ln == 4 and len(rest) == 10:
            v = int(v)
            if not 0 <= v <= 0xFFFFFFFF:
                raise ValueError('stat %s out of range' % name)
            val = struct.pack('<I', v)
        elif tag in STAT_F64 and ln == 8 and len(rest) == 14:
            v = float(v)
            if not 0 <= v < 1e9:
                raise ValueError('stat %s out of range' % name)
            val = struct.pack('<d', v)
        else:
            raise ValueError('stat %s is not a counter' % name)
        n.children, n.prefix = None, b''          # write it back as the leaf it is
        n.data = name.encode('ascii') + b'\0' + rest[:6] + val
    if left:
        raise ValueError('unknown stats: %s' % ', '.join(sorted(left)))
    return sorted(values)
