"""Unpack a KCD2 .whs save: header (0xFFFFFFFF, u32 xml_len, xml), then chunks [u32 comp][u32 raw][zlib]
(comp == 0xFFFFFFFF: stored, raw bytes follow), then a 48-byte trailer starting with b"0XBP"."""
import sys, struct, zlib

def unpack(path):
    d = open(path, 'rb').read()
    magic, n = struct.unpack_from('<II', d, 0)
    assert magic == 0xFFFFFFFF, hex(magic)
    xml = d[8:8 + n]
    off = 8 + n
    chunks, out, trailer = [], bytearray(), b''
    while off < len(d):
        if d[off:off + 4] == b'0XBP':          # 48-byte trailer: '0XBP' + 44 bytes (zeros seen so far)
            trailer = d[off:]
            off = len(d)
            break
        comp, raw = struct.unpack_from('<II', d, off)
        if comp == 0xFFFFFFFF:                 # stored chunk: raw bytes, no zlib
            data = d[off + 8: off + 8 + raw]
            comp = raw
        else:
            data = zlib.decompress(d[off + 8: off + 8 + comp])
        assert len(data) == raw, (off, len(data), raw)
        chunks.append((off, comp, raw))
        out += data
        off += 8 + comp
    return xml, chunks, bytes(out), trailer

if __name__ == '__main__':
    xml, chunks, out, trailer = unpack(sys.argv[1])
    print('trailer', trailer.hex()) 
    print('chunks', len(chunks), 'raw total', len(out), 'raw sizes', sorted(set(c[2] for c in chunks)))
    if len(sys.argv) > 2:
        open(sys.argv[2], 'wb').write(out)
