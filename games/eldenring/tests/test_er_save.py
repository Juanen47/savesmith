"""python games/eldenring/tests/test_er_save.py: the reader against a made-up save (no real save needed)."""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import er_save as S


def made_up(slot=3, version=150, name='Prueba', level=12, runes=1147, total=4427, ms=4597996,
            attrs=(13, 13, 11, 11, 16, 10, 8, 9), menu=0x1000):
    b = bytearray(S.MENU_BLOCK + S.MENU_SIZE + 0x300000)
    struct.pack_into('<I', b, 0, S.MAGIC)
    struct.pack_into('<I', b, 8, S.SENTINEL)
    at = S.HEADER + slot * S.SLOT_SIZE
    struct.pack_into('<I', b, at, version)
    struct.pack_into('<Q', b, at + 8, ms)
    p = at + S.ITEMS_AT
    count = S.ITEMS_OLD if version <= 81 else S.ITEMS
    for item, size in [(0x006CF2A0, 21), (0x10000064, 16), (0x80000001, 8)] + [(0, 8)] * (count - 3):
        struct.pack_into('<I', b, p + 4, item)
        p += size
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


if __name__ == '__main__':
    unittest.main()
