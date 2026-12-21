"""Draws savesmith.ico from the same shapes as games/kcd2/ui/icon.svg (no image library needed).

Run: python packaging/make_icon.py
"""
import math
import os
import struct
import zlib

BG = (0x15, 0x12, 0x2e)
STOPS = ((0.0, (0xc2, 0x26, 0x4b)), (0.55, (0xe8, 0x62, 0x3a)), (1.0, (0xf2, 0xa5, 0x41)))
GOLD = (0xf2, 0xa5, 0x41)


def grad(t):
    t = min(1.0, max(0.0, t))
    for (a, ca), (b, cb) in zip(STOPS, STOPS[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * k for i in range(3))
    return STOPS[-1][1]


def seg_d(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(tuple(u ** 3 * p0[k] + 3 * u * u * t * p1[k] + 3 * u * t * t * p2[k] + t ** 3 * p3[k] for k in range(2)))
    return out


# the SVG's paths, in its 64-unit box
ANVIL = [(14, 40), (50, 40), (46, 48), (18, 48), (14, 40)]
DOME = bezier((20, 40), (20, 32), (25, 26), (32, 26)) + bezier((32, 26), (39, 26), (44, 32), (44, 40))[1:]
SPARKS = [((32, 10), (32, 20)), ((24, 14), (27, 20)), ((40, 14), (37, 20))]
STROKE = [(a, b) for a, b in zip(ANVIL, ANVIL[1:])] + [(a, b) for a, b in zip(DOME, DOME[1:])]


def in_rrect(x, y, r=14):
    cx, cy = min(max(x, r), 64 - r), min(max(y, r), 64 - r)
    return 0 <= x <= 64 and 0 <= y <= 64 and math.hypot(x - cx, y - cy) <= r


def pixel(x, y):
    """RGBA of one point of the 64-unit box."""
    if not in_rrect(x, y):
        return (0, 0, 0, 0)
    if min(seg_d(x, y, *a, *b) for a, b in STROKE) <= 2.0:
        return (*grad(x / 64), 255)
    if min(seg_d(x, y, *a, *b) for a, b in SPARKS) <= 1.5:
        return (*GOLD, 255)
    return (*BG, 255)


def render(size, ss=4):
    rows = []
    for j in range(size):
        row = bytearray([0])
        for i in range(size):
            acc = [0.0] * 4
            for sj in range(ss):
                for si in range(ss):
                    r, g, b, a = pixel((i + (si + .5) / ss) * 64 / size, (j + (sj + .5) / ss) * 64 / size)
                    acc[0] += r * a; acc[1] += g * a; acc[2] += b * a; acc[3] += a
            a = acc[3] / (ss * ss)
            row += bytes([round(acc[0] / acc[3]) if acc[3] else 0, round(acc[1] / acc[3]) if acc[3] else 0,
                          round(acc[2] / acc[3]) if acc[3] else 0, round(a)])
        rows.append(bytes(row))
    raw = zlib.compress(b''.join(rows), 9)
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)) + \
        chunk(b'IDAT', raw) + chunk(b'IEND', b'')


def main():
    sizes = (16, 24, 32, 48, 64, 256)
    pngs = [render(s, 4 if s < 128 else 2) for s in sizes]
    head = struct.pack('<HHH', 0, 1, len(sizes))
    off, dirs = 6 + 16 * len(sizes), b''
    for s, p in zip(sizes, pngs):
        dirs += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(p), off)
        off += len(p)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'savesmith.ico')
    with open(out, 'wb') as f:
        f.write(head + dirs + b''.join(pngs))
    with open(out[:-4] + '-256.png', 'wb') as f:
        f.write(pngs[-1])
    print(out)


if __name__ == '__main__':
    main()
