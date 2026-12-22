"""python games/eldenring/tests/test_er_save.py: the reader against a made-up save (no real save needed)."""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import er_save as S


def made_up(slot=3, version=150, name='Prueba', level=12, runes=1147, total=4427, ms=4597996,
            attrs=(13, 13, 11, 11, 16, 10, 8, 9), menu=0x1000):
    """One character with a weapon, a helmet and an ash of war, laid out like a real save."""
    b = bytearray(S.MENU_BLOCK + S.MENU_SIZE + 0x300000)
    struct.pack_into('<I', b, 0, S.MAGIC)
    struct.pack_into('<I', b, 8, S.SENTINEL)
    at = S.HEADER + slot * S.SLOT_SIZE
    struct.pack_into('<I', b, at, version)
    struct.pack_into('<Q', b, at + 8, ms)
    p = at + S.ITEMS_AT
    count = S.ITEMS_OLD if version <= 81 else S.ITEMS
    # the ash of war (index 2) goes first, then indexes 0, 1, 3...
    for handle, item, size in [(0xC0800002, 0x80000001, 8), (0x80800000, 0x006CF2A0, 21), (0x90800001, 0x10000064, 16)] \
            + [(0, 0xFFFFFFFF, 8)] * (count - 3):
        struct.pack_into('<2I', b, p, handle, item)
        p += size
    q = p + S.P_BAG + 0x9010 + 0x74 + 0x8C + 0x18
    struct.pack_into('<I', b, q, 2)                         # projectiles
    q += 4 + 2 * 8 + 0x9C + 0x0C
    b[q + 4:q + 8] = b'FACE'
    q += 0x12F + 0x6010 + 0x100
    struct.pack_into('<I', b, q, 3)                         # regions
    q += 4 + 3 * 4
    struct.pack_into('<I', b, q + 0x79, 0x1000)
    q += 0x10B1
    ids = (0x006CF2A0, 0x10000064, 0x40000073, 0x400003E9, 0x80000001)
    struct.pack_into('<2I', b, q, len(ids), 0)
    for i, item in enumerate(ids):
        struct.pack_into('<2I', b, q + 8 + 8 * i, item, 1)
    q += S.ACQUIRED_SIZE + 0x40B + 0x1A + S.FLAGS_SIZE + 1
    for size in (4, 224, 312, 312, 4):
        struct.pack_into('<I', b, q, size)
        q += 4 + size
    q += 61 + 15 + 0x20004 + 24
    struct.pack_into('<2I', b, q, version, version)
    q += 0x10 + 8 + 0x20 + 50 + 0x80
    b[q:at + S.SLOT_SIZE] = b'\xEE' * (at + S.SLOT_SIZE - q)    # leftovers after the data, as in a real slot
    struct.pack_into('<8I', b, p + S.P_ATTRS, *attrs)
    struct.pack_into('<3I', b, p + S.P_LEVEL, level, runes, total)
    struct.pack_into('<I', b, p + S.P_BAG, 2)
    struct.pack_into('<6I', b, p + S.P_BAG + 4, 0xB0000073, 1, 731, 0xB00003E9, 3, 763)
    struct.pack_into('<2I', b, p + 0x93AC, 385, 384)        # where a real save has them
    raw = name.encode('utf-16-le')
    b[p + S.P_NAME:p + S.P_NAME + len(raw)] = raw
    struct.pack_into('<I', b, S.MENU_DATA + 4, menu)
    active = S.MENU_DATA + 8 + menu
    b[active + slot] = 1
    prof = active + S.SLOTS + slot * S.PROFILE_SIZE
    b[prof:prof + len(raw)] = raw
    struct.pack_into('<3I', b, prof + 0x22, level, ms // 1000, total)
    return b, p, prof


class Reader(unittest.TestCase):
    def test_reads(self):
        for version in (81, 150):
            b, p, _ = made_up(version=version)
            c, = S.characters(b)
            self.assertEqual((c.slot, c.name, c.level, c.runes, c.runes_total, c.offset, c.problems),
                             (3, 'Prueba', 12, 1147, 4427, p, ()))
            self.assertEqual(c.attributes['dexterity'], 16)

    def test_longest_name(self):
        self.assertEqual(S.characters(made_up(name='Ñ' * 16)[0])[0].name, 'Ñ' * 16)

    def test_reports_mismatch(self):
        b, p, prof = made_up()
        struct.pack_into('<I', b, prof + 0x22, 13)
        self.assertEqual(S.characters(b)[0].problems, ('level',))

    def test_rejects_other_files(self):
        for bad in (b'', b'BND4' + bytes(0x1BA0080), bytes(0x1BA0080)):
            with self.assertRaises(S.FormatError):
                S.characters(bad)

    def test_bad_menu_length(self):
        b, _, _ = made_up()
        struct.pack_into('<I', b, S.MENU_DATA + 4, 0xFFFFFFF0)
        with self.assertRaises(S.FormatError):
            S.characters(b)


    def test_runes(self):
        b, p, prof = made_up()
        new = S.with_runes(bytes(b), 3, 5000)
        c, = S.characters(new)
        self.assertEqual((c.runes, c.runes_total, c.problems), (5000, 4427 + 3853, ()))
        same = bytearray(new)                   # nothing else changes
        same[p + 0x64:p + 0x6C] = b[p + 0x64:p + 0x6C]
        same[prof + 0x2A:prof + 0x2E] = b[prof + 0x2A:prof + 0x2E]
        self.assertEqual(same, b)
        fewer, = S.characters(S.with_runes(bytes(b), 3, 0))
        self.assertEqual((fewer.runes, fewer.runes_total), (0, 4427))
        for slot, n in ((0, 5), (3, -1), (3, S.MAX_RUNES + 1)):
            with self.assertRaises(ValueError):
                S.with_runes(bytes(b), slot, n)


    def test_attribute(self):
        b = bytes(made_up()[0])
        c, = S.characters(S.with_attribute(b, 3, 'strength', 20))
        self.assertEqual((c.attributes['strength'], c.level, c.problems), (20, 21, ()))
        for name, v in (('strength', 100), ('strength', 5), ('vigor', 20)):
            with self.assertRaises(ValueError):
                S.with_attribute(b, 3, name, v)

    def test_goods(self):
        b = bytes(made_up()[0])
        new = S.with_goods(b, 3, 10100, 10)
        c, = S.characters(new)
        self.assertEqual(S.bag(new, c)[-1], (2, 0xB0002774, 10, 769))
        again = S.with_goods(new, 3, 10100, 5)              # same row, nothing else moves
        self.assertEqual(S.bag(again, c)[-1], (2, 0xB0002774, 15, 769))
        self.assertEqual(S.bag(again, c)[:2], S.bag(b, c))
        with self.assertRaises(ValueError):
            S.with_goods(new, 3, 10100, 90)

    def test_goods_are_registered(self):
        new = S.with_goods(bytes(made_up()[0]), 3, 10100, 10)
        c, = S.characters(new)
        at = S.layout(new, c).acquired
        n = S._u32(new, at)
        ids = struct.unpack_from('<%dI' % (2 * n), new, at + 8)
        self.assertEqual(ids[::2], (0x006CF2A0, 0x10000064, 0x40000073, 0x400003E9, 0x40002774, 0x80000001))
        self.assertEqual(set(ids[1::2]), {1})

    def test_equipment(self):
        for version in (81, 150):
            b = bytes(made_up(version=version)[0])
            c, = S.characters(b)
            new = S.with_items(b, 3, [(9000025, 2, 9), (0x100249F0, 1, 1), (0x200003E8, 1, 1), (50000000, 60, 99),
                                      (0x80002710, 1, 1)])
            d, = S.characters(new)
            moved = d.offset - c.offset
            self.assertEqual((moved, d.problems, len(new)), (3 * 13 + 8, (), len(b)))
            self.assertEqual({k: v for k, v in S.held(new, d).items() if k not in S.held(b, c)},
                             {9000025: 2, 0x100249F0: 1, 0x200003E8: 1, 50000000: 60, 0x80002710: 1})
            # the rest is the same, moved: from the face to the acquired list, and from there to the end
            was, now = S.layout(b, c), S.layout(new, d)
            self.assertEqual(now.end - was.end, moved)
            self.assertEqual(new[d.offset:d.offset + S.P_BAG], b[c.offset:c.offset + S.P_BAG])
            self.assertEqual(new[now.acquired - 0x7000:now.acquired], b[was.acquired - 0x7000:was.acquired])
            self.assertEqual(new[now.flags:now.end], b[was.flags:was.end])
            slot_end = S.HEADER + 4 * S.SLOT_SIZE
            self.assertEqual(new[now.end:], b[now.end:])
            self.assertEqual(set(new[now.end:slot_end]), {0xEE})
            self.assertEqual(new[:S.HEADER + 3 * S.SLOT_SIZE + 0x20], b[:S.HEADER + 3 * S.SLOT_SIZE + 0x20])
            again = S.with_items(new, 3, [(50000000, 39, 99)])      # same record, same row
            self.assertEqual((S.characters(again)[0].offset, S.held(again, d)[50000000]), (d.offset, 99))
            with self.assertRaises(ValueError):
                S.with_items(new, 3, [(0x200003E8, 1, 1)])          # a second copy of a talisman

    def test_flasks(self):
        b, p, _ = made_up()
        c = S.characters(b)[0]
        self.assertIsNone(S.flasks(b, c))
        self.assertEqual(S.flask_upgrades(b, c), (30, 12))
        b[p + S.P_FLASKS:p + S.P_FLASKS + 2] = bytes((5, 2))
        for crimson, cerulean, level in ((1007, 1057, 3), (1006, 1057, 3), (1025, 1075, 12)):
            struct.pack_into('<I', b, p + S.P_BAG + 16, S.HANDLES[S.GOOD] | crimson)     # the flask it already has
            new = S.with_items(bytes(b), 3, [(S.GOOD << 28 | cerulean, 2, 20)])
            c = S.characters(new)[0]
            self.assertEqual(S.flasks(new, c), (7, level))
            self.assertEqual(S.flask_upgrades(new, c), (26, 12 - level))

    def test_key_items(self):
        b = bytes(made_up()[0])
        new = S.with_items(b, 3, [(S.MEMORY_STONE, 5, 8), (S.POUCH, 3, 3)])
        new = S.with_items(new, 3, [(S.MEMORY_STONE, 3, 8), (S.GOOD << 28 | 10100, 1, 999)])
        c = S.characters(new)[0]
        held, keys = S.held(new, c), c.offset + S.P_BAG + 4 + 12 * S.BAG_ROWS
        self.assertEqual((held[S.MEMORY_STONE], held[S.POUCH], new[c.offset + S.P_POUCHES]), (8, 3, 3))
        before = S._u32(b, S.characters(b)[0].offset + S.P_BAG + 4 + 12 * S.BAG_ROWS)
        self.assertEqual(S._u32(new, keys), before + 2)
        with self.assertRaises(ValueError):
            S.with_items(new, 3, [(S.MEMORY_STONE, 1, 8)])

    def test_map_fragments(self):
        b = bytes(made_up()[0])
        new = S.with_items(b, 3, [(i, 1, 1) for i in (0x40002198, 0x401EA61C, 0x40002AF8, 0x401EAFBE)])
        c = S.characters(new)[0]
        self.assertEqual([S.held(new, c)[i] for i in (0x40002198, 0x401EA61C, 0x40002AF8, 0x401EAFBE)], [1] * 4)
        self.assertEqual(len(S.bag(new, c)), len(S.bag(b, S.characters(b)[0])))     # key items: not in the common rows
        with self.assertRaises(ValueError):
            S.with_items(new, 3, [(0x40002198, 1, 1)])

    def test_fog(self):
        b = bytes(made_up()[0])
        new = S.without_fog(b, 3)
        c = S.characters(new)[0]
        self.assertFalse(S.fog_cleared(b, c))
        self.assertTrue(S.fog_cleared(new, c))
        at = S.layout(b, c).map_views
        self.assertEqual((new[:at + 0x801], new[at + 0xFC8:]), (b[:at + 0x801], b[at + 0xFC8:]))

    def test_too_many(self):
        with self.assertRaises(ValueError):
            S.with_items(bytes(made_up()[0]), 3, [(9000000, 2700, 9999)])

    def test_flags(self):
        b, blocks = bytes(made_up()[0]), {62: 10, 76: 20}
        new = S.with_flags(b, 3, [62010, 76100], blocks)
        c, = S.characters(new)
        self.assertEqual(S.flags_on(new, c, [62010, 62011, 76100], blocks), {62010, 76100})
        self.assertEqual(new[S.layout(new, c).flags + 1251], 0x20)      # 10 * 125 + 1, third bit from the top
        self.assertEqual(sum(x != y for x, y in zip(new[-0x3000000:], b[-0x3000000:])), 2)
        self.assertEqual(S.with_flags(new, 3, [62010], blocks), new)

    def test_unexpected_layout(self):
        b, p, _ = made_up()
        face = bytes(b).index(b'FACE', p)
        b[face] = 0
        with self.assertRaises(S.FormatError):
            S.with_items(bytes(b), 3, [(9000000, 1, 9)])


if __name__ == '__main__':
    unittest.main()
