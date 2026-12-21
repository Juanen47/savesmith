"""Compare the player of two KCD2 saves field by field (for control pairs: one known change between A and B).

    python save_diff.py A.whs B.whs [--all]
    python save_diff.py edited.zip:save396 decrypted.zip:save399

A save is a .whs path or zip:name (the .whs inside the zip whose name contains `name`). Children are matched by id and
by their order among siblings with the same id. Prints leaves that changed, nodes only in A or B, and the unlock list's
difference. Without --all, inventory changes are summed up in one line.
"""
import argparse, os, struct, sys, tempfile, uuid, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kcd2  # noqa: E402

INVENTORY_PATH = (4865, 7)


def load(spec):
    if ':' in spec and spec.rsplit(':', 1)[0].lower().endswith('.zip'):
        zpath, name = spec.rsplit(':', 1)
        with zipfile.ZipFile(zpath) as z:
            hits = [n for n in z.namelist() if n.endswith('.whs') and 'playline0/' in n and 'sce_bu' not in n
                    and os.path.basename(n).startswith(name)]
            if len(hits) != 1:
                sys.exit('%s: %d saves match %r: %s' % (zpath, len(hits), name, hits[:5]))
            fd, tmp = tempfile.mkstemp(suffix='.whs'); os.close(fd)
            with open(tmp, 'wb') as f:
                f.write(z.read(hits[0]))
            try:
                return kcd2.KCD2Save(tmp)
            finally:
                os.remove(tmp)
    return kcd2.KCD2Save(spec)


def keyed(children):
    seen, out = {}, {}
    for c in children:
        n = seen.get(c.id, 0); seen[c.id] = n + 1
        out[(c.id, n)] = c
    return out


def show(data):
    """A short reading of a leaf: hex, and u32/f32/f64 views when the size fits."""
    h = data[:48].hex() + ('…' if len(data) > 48 else '')
    views = []
    if len(data) == 4:
        views.append('u32=%d f32=%g' % (struct.unpack('<I', data)[0], struct.unpack('<f', data)[0]))
    elif len(data) == 2:
        views.append('u16=%d' % struct.unpack('<H', data)[0])
    elif len(data) == 1:
        views.append('u8=%d' % data[0])
    elif len(data) == 8:
        views.append('u64=%d f64=%g' % (struct.unpack('<Q', data)[0], struct.unpack('<d', data)[0]))
    elif len(data) % 4 == 0 and len(data) <= 64:
        views.append('u32s=%s' % list(struct.unpack('<%dI' % (len(data) // 4), data)))
        views.append('f32s=%s' % ['%g' % v for v in struct.unpack('<%df' % (len(data) // 4), data)])
    return '%s  %s' % (h, ' '.join(views))


def diff(a, b, path, out, full):
    if a.is_container != b.is_container:
        out.append(('kind', path, 'container in one save, leaf in the other'))
        return
    if not a.is_container:
        if a.data != b.data:
            out.append(('leaf', path, 'A %s\n      B %s' % (show(a.data), show(b.data))))
        return
    if a.prefix != b.prefix:
        out.append(('prefix', path, 'A %s\n      B %s' % (a.prefix.hex(), b.prefix.hex())))
    if not full and tuple(k[0] for k in path[-2:]) == INVENTORY_PATH:
        sub = []
        diff(a, b, path, sub, True)
        if sub:
            out.append(('inventory', path, '%d changes, %d nodes in A, %d in B (use --all for details)'
                        % (len(sub), len(a.children), len(b.children))))
        return
    ka, kb = keyed(a.children), keyed(b.children)
    for k in ka.keys() | kb.keys():
        p = path + (k,)
        if k not in kb:
            out.append(('only A', p, repr(ka[k])))
        elif k not in ka:
            out.append(('only B', p, repr(kb[k])))
        else:
            diff(ka[k], kb[k], p, out, full)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--all', action='store_true', help='also list inventory changes')
    args = ap.parse_args()
    A, B = load(args.a), load(args.b)
    out = []
    diff(A.player, B.player, (), out, args.all)
    out.sort(key=lambda r: [k for k in r[1]])
    for kind, path, text in out:
        print('%-9s %s\n      %s' % (kind, ' > '.join('%d' % i if n == 0 else '%d#%d' % (i, n) for i, n in path), text))
    pa, pb = set(A.perk_entries()), set(B.perk_entries())
    print('\nunlock list: %d in A, %d in B' % (len(pa), len(pb)))
    for cat, g in sorted(pb - pa):
        print('  new in B   %s %s' % (cat, g))
    for cat, g in sorted(pa - pb):
        print('  gone in B  %s %s' % (cat, g))
    print('\n%d differences in the player' % len(out))


if __name__ == '__main__':
    main()
