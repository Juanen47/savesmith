"""python games/lotf/tests/test_lotf_save.py: reader, editor and transfer against a made-up save (no real one needed)."""
import json
import os
import struct
import sys
import tempfile
import time
import unittest
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from lotf_ps5 import GAME  # noqa: E402
import flows as F  # noqa: E402
import lotf_edit as E  # noqa: E402
import lotf_save as S  # noqa: E402
import lotf_trophies as R  # noqa: E402
import ps5crypt as C  # noqa: E402

text = S._text


def prop(name, kind, value, extra=b''):
    return text(name) + text(kind) + struct.pack('<ii', len(value), 0) + extra + b'\0' + value


def bag():
    rows = S._row('Potion', 3, 0) + S._row('Sword', 1, 2)
    head = text('Content') + text('StructProperty') + struct.pack('<ii', len(rows), 0) + text('Item') + bytes(17)
    return prop('Content', 'ArrayProperty', struct.pack('<i', 2) + head + rows, text('StructProperty')) \
        + prop('EquippedItems', 'ArrayProperty', struct.pack('<ii', 1, 0), text('IntProperty')) \
        + prop('EquippedGear', 'ArrayProperty', struct.pack('<26i', 25, 1, *[-1] * 24), text('IntProperty'))


def made_up(vigor=480, date='2026.12.22-18.38.57', level=3, filler=300_000, flags=None):
    """A save of three chunks, packed at a zlib level Savesmith doesn't use, as the game's own packing differs."""
    stats = prop('PlayerLevel', 'IntProperty', struct.pack('<i', 14))
    for name in ('Strength', 'Agility', 'Endurance', 'Vitality', 'Faith', 'Chaos'):
        stats += prop('Player' + name, 'IntProperty', struct.pack('<i', 10))
    if vigor:
        stats += prop('PlayerVigor', 'IntProperty', struct.pack('<i', vigor))
    data = bytes(i * i % 251 for i in range(filler))
    body = prop('World', 'ArrayProperty', struct.pack('<i', filler) + data, text('ByteProperty')) \
        + prop('PlayerName', 'StrProperty', text('Prueba')) + prop('TimePlayed', 'UInt32Property', struct.pack('<I', 163)) \
        + prop('Date', 'StrProperty', text(date)) \
        + prop('PlayerStatsData', 'StructProperty', stats + text('None'), text('PlayerStatsSave') + bytes(16)) \
        + prop('PlayerInventoryData', 'StructProperty', bag() + text('None'), text('Inventory') + bytes(16)) \
        + (b'' if flags is None else prop('WorldState', 'StructProperty', prop('WorldStateSavedData', 'StrProperty', text(flags))
                                          + text('None'), text('WorldStateSave') + bytes(16))) \
        + prop('After', 'IntProperty', struct.pack('<i', 7)) + text('None') + bytes(4)
    body = struct.pack('<i', len(body)) + body
    out = b''
    for i in range(0, len(body), 0x20000):
        raw = body[i:i + 0x20000]
        z = zlib.compress(raw, level)
        out += struct.pack('<QQB4Q', S.CHUNK_TAG, 0x20000, 3, len(z), len(raw), len(z), len(raw)) + z
    head = b'GVAS' + struct.pack('<3i3HI', 5, 522, 1008, 5, 1, 1, 0) + text('++UE5') + struct.pack('<ii', 3, 2) \
        + bytes(40) + text(S.SAVE_CLASS)
    return sealed(head + struct.pack('<i', len(out)) + out)


def sealed(b):
    return b + struct.pack('<I', zlib.crc32(b))


def made_up_zip(path, images):
    with zipfile.ZipFile(path, 'w') as z:
        for image, b in images.items():
            z.writestr(image + '/chives.json', json.dumps({'encrypted_name': image, 'original_image_size_bytes': 0x2000}))
            z.writestr(image + '/sce_sys/param.sfo', bytes(0x1b8) + b'\x11' * 8 + bytes(64))
            z.writestr(image + '/' + E.FILE, b)


class FakeGarlic:
    """client.run() without the service: a decrypted folder, or an image with the packed folder's name in it."""

    def __init__(self):
        self.jobs = []

    def alive(self):
        return True

    def run(self, operation, path, filename, out_path, fields=None, on_progress=None):
        self.jobs.append((operation, filename))
        if operation == 'decrypt':
            made_up_zip(out_path, {filename: made_up(vigor=int(Path(path).read_text()))})
            return
        with zipfile.ZipFile(path) as z:
            folder = z.namelist()[0].split('/')[0]
        with zipfile.ZipFile(out_path, 'w') as z:
            z.writestr(folder, ('edited ' + folder).encode().ljust(0x2000, b'.'))


class Save(unittest.TestCase):
    def test_reads(self):
        c = S.character(made_up())
        self.assertEqual((c.name, c.seconds, c.stats['vigor'], c.stats['level'], c.stats['radiance']),
                         ('Prueba', 163, 480, 14, 10))

    def test_no_change_is_identical(self):
        for b in (made_up(), made_up(vigor=0)):
            s = S.unpack(b)
            self.assertEqual(S.pack(s, s.body), b)
            self.assertEqual(S.with_vigor(b, S.character(b).stats['vigor']), b)

    def test_only_the_vigor_changes(self):
        b = made_up()
        out = S.with_vigor(b, 10_000)
        self.assertEqual(S.character(out).stats['vigor'], 10_000)
        old, new = S.unpack(b), S.unpack(out)
        at = old.body.index(text('PlayerVigor')) + len(text('PlayerVigor') + text('IntProperty')) + 9
        self.assertEqual(new.body, old.body[:at] + struct.pack('<i', 10_000) + old.body[at + 4:])
        self.assertEqual([a == b for a, b in zip(old.chunks, new.chunks)], [True, True, False])
        self.assertEqual(new.header, old.header)

    def test_vigor_the_game_left_out(self):
        self.assertEqual(S.unpack(S.with_vigor(made_up(vigor=0), 480)).body, S.unpack(made_up()).body)

    def test_limits(self):
        for v in (-1, S.MAX_VIGOR + 1):
            self.assertRaises(ValueError, S.with_vigor, made_up(), v)

    def test_items_go_at_the_end(self):
        b = made_up()
        self.assertEqual(S.with_items(b, []), b)
        e = S.with_items(b, [('Axe', 1, 10), ('Helm', 1, 0)])
        self.assertEqual(S.inventory(e), [('Potion', 3, 0), ('Sword', 1, 2), ('Axe', 1, 10), ('Helm', 1, 0)])
        old, new = S.unpack(b).body, S.unpack(e).body
        rows = S._row('Axe', 1, 10) + S._row('Helm', 1, 0)
        at = new.index(rows)
        rest = new[:at] + new[at + len(rows):]
        self.assertEqual(len(rest), len(old))
        self.assertLessEqual(sum(x != y for x, y in zip(rest, old)), 4 * 5)      # the count and four sizes
        self.assertEqual(S.character(e), S.character(b))
        for bad in (('Sword', 1, 0), ('Axe', 0, 0), ('Axe', 1, -1)):
            self.assertRaises(ValueError, S.with_items, b, [bad])
        self.assertRaises(ValueError, S.with_items, b, [('Axe', 1, 0)] * 2)

    def test_attributes_bring_their_level(self):
        a = made_up()
        b = S.with_attributes(a, {'strength': 99, 'agility': 9})
        was, now = S.character(a).stats, S.character(b).stats
        self.assertEqual(now, dict(was, strength=99, agility=9, level=14 + 89 - 1))
        back = S.with_attributes(b, {'strength': 10, 'agility': 10})
        self.assertEqual(S.unpack(back).body, S.unpack(a).body)
        for bad in ({'strength': 100}, {'strength': 0}, {'health': 50}):
            with self.assertRaises(ValueError):
                S.with_attributes(a, bad)

    def test_flags_change_in_place_or_go_at_the_end(self):
        a = made_up(flags='{"A.B":1,"A.B.C":0,"A.State":"A.B"}')
        b = S.with_flags(a, {'A.B': 2, 'New.One': 1})
        self.assertEqual(S.world_flags(b), '{"A.B":2,"A.B.C":0,"A.State":"A.B","New.One":1}')
        self.assertEqual(S.with_flags(b, {}), b)
        self.assertEqual((S.character(b), S.inventory(b)), (S.character(a), S.inventory(a)))
        for bad in (made_up(), made_up(flags='{"A":"x"}')):
            with self.assertRaises(S.FormatError):
                S.with_flags(bad, {'A': 1})

    def test_amounts(self):
        a = made_up()
        b = S.with_amounts(a, {'Potion': 20})
        self.assertEqual(S.inventory(b), [('Potion', 20, 0), ('Sword', 1, 2)])
        with self.assertRaises(ValueError):
            S.with_amounts(a, {'Unknown': 2})

    def test_the_item_list(self):
        self.assertGreater(len(E.ITEMS), 500)
        for asset, (name, category, top) in E.ITEMS.items():
            self.assertRegex(asset, r'^(WPN_PLA|ARM_Armor)_\w+$')
            self.assertTrue(name and category and top in (0, 5, 10))

    def test_refuses_what_it_does_not_know(self):
        b = made_up()
        bad = bytearray(b)
        bad[len(b) // 2] ^= 1
        for x in (b'', b[:100], b'GVAS', bytes(bad), b + b'\0', sealed(b[:-4].replace(b'LOTF2SaveGame', b'LOTF2MetaGame'))):
            self.assertRaises(S.FormatError, S.with_vigor, x, 1)


class Copies(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_edits_every_copy_of_one_character(self):
        src = self.dir / 'decrypted.zip'
        images = {'sdimg_Save00': made_up(date='2026.12.22-18.38.36'), 'sdimg_Save00b1': made_up(),
                  'sdimg_Save00b2': made_up(vigor=380, date='2026.12.22-18.37.35'), 'sdimg_Save01': made_up(vigor=5)}
        made_up_zip(src, images)
        self.assertEqual(E.newest(E.copies(src)['00'])[0], 'sdimg_Save00b1')
        out = E.write_copy(src, '00', lambda b: S.with_vigor(b, 9000))
        got = E.copies(out)
        self.assertEqual(list(got), ['00'])
        self.assertEqual({i: S.character(b).stats['vigor'] for i, b in got['00'].items()},
                         {'sdimg_Save00': 9000, 'sdimg_Save00b1': 9000, 'sdimg_Save00b2': 9000})
        self.assertEqual([S.character(b).date for b in got['00'].values()],
                         ['2026.12.22-18.38.36', '2026.12.22-18.38.57', '2026.12.22-18.37.35'])

    def test_download_decrypts_each_image(self):
        for i, v in (('sdimg_Save00', 1), ('sdimg_Save00b1', 2), ('sdimg_Save02', 3), ('sdimg_GeneralSave', 4)):
            (self.dir / i).write_text(str(v))
        g, out = FakeGarlic(), str(self.dir / 'decrypted.zip')
        C.decrypt_download(g, GAME, str(self.dir), out)
        self.assertEqual(g.jobs, [('decrypt', i) for i in ('sdimg_Save00', 'sdimg_Save00b1', 'sdimg_Save02')])
        got = E.copies(out)
        self.assertEqual({i: S.character(b).stats['vigor'] for c in got.values() for i, b in c.items()},
                         {'sdimg_Save00': 1, 'sdimg_Save00b1': 2, 'sdimg_Save02': 3})

    def test_send_puts_back_the_edit_and_the_originals(self):
        """All the images are deleted on the PS5, so all go back; an earlier edit of another character must not."""
        lib = self.dir / 'lib'
        saves, keep = lib / 'Saves' / 'u' / 't', lib / 'original'
        saves.mkdir(parents=True)
        keep.mkdir()
        for i in ('sdimg_Save00', 'sdimg_Save01', 'sdimg_GeneralSave'):
            (keep / i).write_text('original ' + i)
            (saves / i).write_text('an earlier edit')
        (lib / F.META).write_text(json.dumps({'console': {}, 'owner': 'u', 'title': 't', 'entryId': 1}))
        edited = lib / 'edited-x_dec.zip'
        made_up_zip(edited, {'sdimg_Save00': made_up()})
        fl, sent = F.Flows(GAME), {}
        fl.client, fl._relay = FakeGarlic(), lambda t: type('R', (), {'since': lambda s, t0: []})()
        old = F.L.upload
        self.addCleanup(setattr, F.L, 'upload', old)
        F.L.upload = lambda *a, **k: sent.update({p.name: p.read_text() for p in saves.iterdir()})
        fl.send(lib, edited)
        while fl.task['running'] and fl.task['stage'] != 'delete_save':
            time.sleep(0.01)
        self.assertEqual((fl.task['stage'], sent), ('delete_save', {}))      # nothing goes out before the player's word
        fl.save_deleted()
        while fl.task['running']:
            time.sleep(0.01)
        self.assertIsNone(fl.task['error'])
        self.assertEqual({k: v.rstrip('.') for k, v in sent.items()},
                         {'sdimg_Save00': 'edited sdimg_Save00', 'sdimg_Save01': 'original sdimg_Save01',
                          'sdimg_GeneralSave': 'original sdimg_GeneralSave'})
        self.assertEqual((keep / 'sdimg_Save00').read_text(), 'original sdimg_Save00')


class Trophies(unittest.TestCase):
    def test_reads_what_the_save_tells(self):
        q, p = R.QUEST, R.PIECE % 'MasterOfArmors'
        f = R.flags(made_up(flags=json.dumps({
            q + 'Ending.Radiant.Status': 2, q + 'Ending.Umbral.Status': 1, q + 'Beacon.FirstCleansed.Status': 2,
            p + 'CollectItem_A': 1, p + 'CollectItem_B': 1, p + 'CollectItem_C': 0})))
        r = R.read(f, 100)
        t = {x['id']: x for x in r['list']}
        self.assertEqual([t[i]['have'] for i in ('053', '054', '052', '058', '044')], [True, False, None, True, None])
        self.assertEqual((t['005']['count'], t['004']['count'], r['beacon']), (2, 0, True))
        self.assertFalse(next(x for x in R.read(f, 99)['list'] if x['id'] == '058')['have'])
        for bad in (None, '[]', '{"a"'):
            self.assertRaises(S.FormatError, R.flags, made_up(flags=bad))

    def test_marks_only_open_quests(self):
        a = R.QUEST + 'Achievement.'
        f = {a + 'Pathfinder.Status': 1, a + 'Pathfinder.Step.0.Completed': 0, a + 'NoMerci.Status': 1,
             a + 'NoMerci.Step.0.Completed': 0, a + 'WarPaint.Status': 2, a + 'WarPaint.Step.0.Completed': 1}
        b = made_up(flags=json.dumps(f, separators=(',', ':')))
        r = R.read(R.flags(b), 1)
        self.assertEqual(([t['id'] for t in r['list'] if t['can']], r['bosses']), (['001'], 1))
        self.assertEqual(R.flags(R.with_marks(b, ['001', '027', '053'])), {**f, a + 'Pathfinder.Step.0.Completed': 1})
        self.assertEqual(R.flags(R.with_marks(b, ['bosses'])), {**f, a + 'NoMerci.Step.0.Completed': 1})

    def test_the_online_ones_are_not_offered(self):
        self.assertFalse(set(R.MARK) & {t[0] for t in R.TROPHIES if 'o' in t[3]})
        self.assertLessEqual(set(R.MARK), {t[0] for t in R.TROPHIES})

    def test_the_list(self):
        ids = [t[0] for t in R.TROPHIES]
        self.assertEqual((len(ids), len(set(ids)), sum(t[2] != 'extra' for t in R.TROPHIES)), (76, 76, 62))
        self.assertLessEqual({*R.DONE, *R.PIECES, *R.LEVEL}, set(ids))
        self.assertEqual(sum('o' in t[3] for t in R.TROPHIES), 8)


class PageApi(unittest.TestCase):
    def setUp(self):
        import lotf_web
        self.web, tmp = lotf_web, tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        zips = lotf_web.Zips(GAME, ((tmp.name, 'file'),))
        self.addCleanup(setattr, lotf_web, 'ZIPS', lotf_web.ZIPS)
        lotf_web.ZIPS = zips
        # a character in slot 01 alone: the first slot may have been deleted
        made_up_zip(self.dir / 'a.zip', {'sdimg_Save01': made_up(vigor=0), 'sdimg_Save02': b'broken'})

    def test_reads_edits_and_refuses(self):
        w, q = self.web, {'zip': 'file:a.zip', 'save': '01'}
        self.assertEqual([(s['save'], s['ok']) for s in w._saves(q)], [('01', True), ('02', False)])
        self.assertEqual((w._save(q)['vigor'], w._save(q)['trophies']), (0, None))      # no flags: still editable
        self.assertTrue(w._save({**q, 'save': '02'})['problems'])
        out = w.export({**q, 'changes': {'vigor': 700}})['output']
        self.assertEqual(S.character(E.copies(out)['01']['sdimg_Save01']).stats['vigor'], 700)
        g = {x['id']: x for x in w._save(q)['gear']}
        self.assertFalse(g['WPN_PLA_SS_KnightSword']['held'])
        pick = ['WPN_PLA_SS_KnightSword', 'ARM_Armor_Head_Fortunatrix_1']
        for up, level in ((True, 10), (False, 0)):
            out = w.export({**q, 'changes': {'gear': pick * 2, 'upgraded': up}})['output']
            b = E.copies(out)['01']['sdimg_Save01']
            self.assertEqual(S.inventory(b)[-2:], [(pick[0], 1, level), (pick[1], 1, 0)])
            self.assertEqual(E.with_gear(b, pick, True), b)              # a copy that has them already stays as it is
        self.assertEqual((w._save(q)['build'], w._save(q)['fragments']), (False, 0))
        out = w.export({**q, 'changes': {'build': True, 'fragments': 20}})['output']
        b = E.copies(out)['01']['sdimg_Save01']
        self.assertEqual({k: S.equipped(b)[k] for k in E.BUILD}, E.BUILD)
        self.assertEqual((S.character(b).stats['radiance'], S.inventory(b)[-1]), (99, (E.FRAGMENT, 20, 0)))
        self.assertEqual(S.inventory(E.with_fragments(b, 5))[-1], (E.FRAGMENT, 5, 0))
        out = w.export({**q, 'changes': {'attributes': {'strength': 30}}})['output']
        self.assertEqual(S.character(E.copies(out)['01']['sdimg_Save01']).stats['level'], 34)
        before = sorted(self.dir.glob('*'))
        for bad in ({}, {'vigor': -1}, {'vigor': 'x'}, {'gear': ['Axe']}, {'trophies': ['020']}, {'attributes': {'strength': 100}}, {'fragments': 21}):
            self.assertRaises(ValueError, w.export, {**q, 'changes': bad})
        self.assertRaises(ValueError, w.export, {**q, 'save': '02', 'changes': {'vigor': 1}})
        self.assertRaises(LookupError, w.export, {**q, 'save': '09', 'changes': {'vigor': 1}})
        self.assertEqual(sorted(self.dir.glob('*')), before)

    def test_every_text_has_its_translation(self):
        import re
        ui = Path(self.web.HERE).parent / 'ui'
        core = Path(self.web.HERE).parents[2] / 'core' / 'ui' / 'i18n' / 'es.json'
        es = {**json.loads(core.read_text('utf-8')), **json.loads((ui / 'i18n' / 'es.json').read_text('utf-8'))}
        html = (ui / 'index.html').read_text('utf-8')
        used = re.findall(r"\bT\('([^']+)'", (ui / 'app.js').read_text('utf-8')) + re.findall(r'data-i18n="([^"]+)"', html) \
            + re.findall(r'data-delete-note="([^"]+)"|<title>([^<]+)', html)
        used = [u if isinstance(u, str) else u[0] or u[1] for u in used]
        groups = re.search(r'const GROUPS = \[(.*?)\n\];', (ui / 'app.js').read_text('utf-8'), re.S)[1]
        used += [x for g in re.findall(r"\['\w+', '([^']+)', '([^']*)'\]", groups) for x in g if x]
        used += [v[1] for v in E.ITEMS.values()] + ['Weapons and shields', 'Armour', '{0} to add: {1}', '{0} to add, fully upgraded: {1}']
        js = (ui / 'app.js').read_text('utf-8')
        used += [v for _, v in re.findall(r"\['(\w+)', '([^']+)'\]", re.search(r'const ATTRS = (.*)', js)[1])]
        used += re.findall(r"'([^']+)'", re.search(r'const RISKS = \[(.*?)\n\];', js, re.S)[1]) + ['Weapons', 'Rings and pendant']
        used += [x for t in R.TROPHIES for x in (t[1], t[4])]
        self.assertGreater(len(used), 180)
        self.assertEqual([u for u in used if u not in es], [])


if __name__ == '__main__':
    unittest.main()
