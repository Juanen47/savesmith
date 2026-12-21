"""List groschen stacks in KCD2 saves: instance GUID -> amount, per save (sorted by SaveTime)."""
import sys, glob, re, struct, uuid
sys.path.insert(0, __file__.rsplit('\\', 1)[0].rsplit('/', 1)[0])
from whs_unpack import unpack

GROSCHEN = uuid.UUID('5ef63059-322e-4e1b-abe8-926e100c770e').bytes_le

def stacks(raw):
    out = []
    for m in re.finditer(re.escape(GROSCHEN), raw):
        o = m.start()
        inst = raw[o - 20:o - 4]
        if raw[o - 26:o - 24] != b'\x01\x00' or raw[o - 22:o - 20] != b'\x00\x00' or raw[o + 16:o + 22] != b'\x00\x00\x04\x00\x00\x00':
            continue
        amount = struct.unpack_from('<I', raw, o + 22)[0]
        out.append((o + 22, str(uuid.UUID(bytes_le=inst)), amount, raw[o - 24]))
    return out

if __name__ == '__main__':
    rows = []
    for f in glob.glob(sys.argv[1]):
        xml, _, raw, _ = unpack(f)
        t = int(re.search(rb'SaveTime="(\d+)"', xml).group(1))
        rows.append((t, f.replace('\\', '/').split('/')[-1], stacks(raw)))
    rows.sort()
    guids = sorted({g for _, _, s in rows for _, g, _ in s})
    seen = {g: sum(1 for _, _, s in rows if any(x[1] == g for x in s)) for g in guids}
    guids.sort(key=lambda g: -seen[g])
    print('save'.ljust(18), ' '.join(g[:8] for g in guids))
    for t, name, s in rows:
        m = {g: a for _, g, a in s}
        print(name.ljust(18), ' '.join(str(m.get(g, '')).rjust(8) for g in guids))
