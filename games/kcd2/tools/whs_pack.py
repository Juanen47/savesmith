"""Repack a KCD2 .whs: original header (0xFFFFFFFF, u32 xml_len, xml) + raw data in 32 KiB zlib chunks + trailer."""
import sys, struct, zlib
sys.path.insert(0, __file__.rsplit('\\', 1)[0].rsplit('/', 1)[0])
from whs_unpack import unpack

CHUNK = 0x8000

def pack(xml, raw, trailer, level=5):
    out = bytearray(struct.pack('<II', 0xFFFFFFFF, len(xml)) + xml)
    for i in range(0, len(raw), CHUNK):
        part = raw[i:i + CHUNK]
        c = zlib.compress(part, level)
        if len(c) >= len(part):                # incompressible: store it, as the game does
            out += struct.pack('<II', 0xFFFFFFFF, len(part)) + part
        else:
            out += struct.pack('<II', len(c), len(part)) + c
    return bytes(out + trailer)

if __name__ == '__main__':
    # usage: whs_pack.py original.whs edited.bin out.whs
    xml, _, _, trailer = unpack(sys.argv[1])
    raw = open(sys.argv[2], 'rb').read()
    open(sys.argv[3], 'wb').write(pack(xml, raw, trailer))
