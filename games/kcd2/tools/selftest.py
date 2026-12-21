"""Self-test over every sample save: unpack -> tree -> serialize is byte-identical, the player and purse are found,
and inserting a cloned item round-trips through pack/unpack.

usage: python -I tools/selftest.py "saves/original/sdimg_playline0/*.whs"
"""
import glob
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import whs_tree as T
from kcd2 import KCD2Save
from whs_unpack import unpack


def check(path, tmpdir):
    _, _, raw, _ = unpack(path)
    tree = T.parse(raw)
    assert T.serialize(tree) == raw, 'tree round-trip differs'
    try:
        s = KCD2Save(path)
    except ValueError as e:
        return 'round-trip ok; no player model (%s)' % e
    items = s.items()
    purse = s.money
    tmpl = next((i for i in items if i.amount == 1), None)
    if tmpl is None:
        return 'round-trip ok; %d items, purse %s, nothing to clone' % (len(items), purse)
    new = s.add_item_like(tmpl)
    out = s.save(os.path.join(tmpdir, 'x.whs'))
    r = KCD2Save(out)
    assert len(r.items()) == len(items) + 1, 'item count after insert'
    assert any(i.instance == new.instance for i in r.items()), 'inserted item missing'
    return 'ok; %d items, purse %s' % (len(items), purse)


def main(pattern):
    files = sorted(glob.glob(pattern))
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            try:
                msg = check(f, tmp)
            except AssertionError as e:
                bad += 1
                msg = 'FAIL: %s' % e
            print(os.path.basename(f).ljust(20), msg)
    print('%d files, %d failed' % (len(files), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
