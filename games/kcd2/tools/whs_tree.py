"""KCD2 save data (decompressed .whs payload) as a tree of TLV nodes.

Layout seen so far:
    u32 version (23)
    node*            top level: 501 (header), 500 (world), 506 (empty)
    trailing bytes   (1 byte in the samples)

A node is  u16 id | u32 length | payload.  A payload is either a container (an optional fixed prefix, then a run of
nodes that fills the rest exactly) or an opaque leaf. Prefixes seen: two 16-byte GUIDs before an entity's fields. Nothing in the bytes says which, so `parse` guesses: a payload that splits cleanly into nodes is a
container. A guess can only be wrong in one direction that matters (a real container read as a leaf, so its children
can't be reached); a leaf read as a container still serialises to the same bytes. `serialize(parse(x)) == x` is the
invariant, checked over every sample save.

Lengths are recomputed on serialisation, so inserting or resizing a node anywhere fixes every ancestor's length.
"""
import struct

HDR = 6
MIN_CHILD_SPAN = 6          # a container must hold at least one whole node
PREFIXES = (0, 1, 2, 4, 8, 16, 17, 20, 24, 32, 33, 36)   # fixed prefix lengths tried, shortest first


class Node:
    __slots__ = ('id', 'children', 'data', 'offset', 'prefix')

    def __init__(self, nid, children=None, data=b'', offset=None, prefix=b''):
        self.id = nid
        self.children = children      # list[Node] for a container, None for a leaf
        self.data = data              # leaf payload
        self.prefix = prefix          # container: bytes before its first child
        self.offset = offset          # where the node started in the parsed buffer (None for new nodes)

    @property
    def is_container(self):
        return self.children is not None

    def size(self):
        return HDR + (len(self.prefix) + sum(c.size() for c in self.children) if self.is_container else len(self.data))

    def walk(self, path=()):
        yield path + (self,), self
        if self.is_container:
            for c in self.children:
                yield from c.walk(path + (self,))

    def __repr__(self):
        kind = '%d children' % len(self.children) if self.is_container else '%d bytes' % len(self.data)
        return 'Node(id=%d, %s, @%s)' % (self.id, kind, self.offset)


def _split(buf, start, end):
    """(id, start, end) of the nodes that exactly fill buf[start:end], or None if they don't."""
    out, p = [], start
    while p < end:
        if end - p < HDR:
            return None
        nid, ln = struct.unpack_from('<HI', buf, p)
        q = p + HDR + ln
        if q > end:
            return None
        out.append((nid, p, q))
        p = q
    return out


def _parse_range(buf, start, end, depth, max_depth):
    nodes = []
    for nid, p, q in _split(buf, start, end):
        body_start = p + HDR
        kids, pre = None, 0
        if depth < max_depth:
            for pre in PREFIXES:
                if q - body_start - pre >= MIN_CHILD_SPAN and _split(buf, body_start + pre, q):
                    kids = _parse_range(buf, body_start + pre, q, depth + 1, max_depth)
                    break
        if kids is None:
            nodes.append(Node(nid, None, bytes(buf[body_start:q]), p))
        else:
            nodes.append(Node(nid, kids, b'', p, bytes(buf[body_start:body_start + pre])))
    return nodes


class Save:
    def __init__(self, version, nodes, tail):
        self.version = version
        self.nodes = nodes
        self.tail = tail

    def walk(self):
        for n in self.nodes:
            yield from n.walk()


def parse(buf, max_depth=64):
    version = struct.unpack_from('<I', buf, 0)[0]
    # top level: nodes until what is left can't be one (the trailing byte(s))
    p, spans = 4, []
    while len(buf) - p >= HDR:
        nid, ln = struct.unpack_from('<HI', buf, p)
        if p + HDR + ln > len(buf):
            break
        spans.append((p, p + HDR + ln))
        p += HDR + ln
    nodes = _parse_range(buf, 4, p, 0, max_depth)
    return Save(version, nodes, bytes(buf[p:]))


def _emit(node, out):
    if node.is_container:
        body = bytearray(node.prefix)
        for c in node.children:
            _emit(c, body)
        out += struct.pack('<HI', node.id, len(body)) + body
    else:
        out += struct.pack('<HI', node.id, len(node.data)) + node.data


def serialize(save):
    out = bytearray(struct.pack('<I', save.version))
    for n in save.nodes:
        _emit(n, out)
    return bytes(out + save.tail)


def find_containing(save, offset):
    """Path (root first) of the deepest nodes whose span covers a byte offset of the parsed buffer."""
    best = None
    for path, n in save.walk():
        if n.offset is not None and n.offset <= offset < n.offset + n.size():
            if best is None or len(path) > len(best):
                best = path
    return best or ()


if __name__ == '__main__':
    import sys
    buf = open(sys.argv[1], 'rb').read()
    s = parse(buf)
    out = serialize(s)
    total = sum(1 for _ in s.walk())
    conts = sum(1 for _, n in s.walk() if n.is_container)
    print('version', s.version, 'top', s.nodes, 'tail', s.tail.hex())
    print('nodes', total, 'containers', conts, 'round-trip', out == buf)
