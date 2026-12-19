#!/usr/bin/env python3
"""Qt4 binary resource (.rcc / qres v1) extractor and repacker.

Format (Qt 4.7/4.8 qresource.cpp):
  header: 'qres', u32 version, u32 tree_offset, u32 data_offset, u32 name_offset
  tree node (14 bytes, fixed):
    u32 name_offset
    u16 flags        (0x01 compressed, 0x02 directory)
    if dir:  u32 child_count, u32 first_child_index (node index, *14 for offset)
    else:    u16 locale_country, u16 locale_language, u32 data_offset
  name: u16 length, u32 hash, utf-16-be chars
  data: u32 length, payload
"""
import struct, sys, os, zlib


def qhash(s):
    # Qt4 qHash(QString): see src/corelib/tools/qhash.cpp
    h = 0
    for ch in s:
        h = (h << 4) + ord(ch)
        h ^= (h & 0xF0000000) >> 23
        h &= 0x0FFFFFFF
    return h


class Node:
    def __init__(self, name, is_dir, flags=0):
        self.name = name
        self.is_dir = is_dir
        self.flags = flags
        self.children = []
        self.data = None  # bytes
        self.locale = (0, 0)


def parse(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'qres', f'{path}: not qres'
    version, tree_off, data_off, name_off = struct.unpack('>IIII', b[4:20])
    assert 1 <= version <= 3, f'{path}: unsupported version {version}'
    node_size = 14 + (8 if version >= 2 else 0)

    def name_at(ofs):
        ln = struct.unpack('>H', b[name_off + ofs:name_off + ofs + 2])[0]
        raw = b[name_off + ofs + 6:name_off + ofs + 6 + ln * 2]
        return raw.decode('utf-16-be')

    nodes = {}

    def read_node(idx):
        if idx in nodes:
            return nodes[idx]
        o = tree_off + idx * node_size
        name_ofs, flags = struct.unpack('>IH', b[o:o + 6])
        n = Node(name_at(name_ofs) if idx else '', bool(flags & 2), flags)
        nodes[idx] = n
        if flags & 2:
            count, first = struct.unpack('>II', b[o + 6:o + 14])
            for i in range(first, first + count):
                n.children.append(read_node(i))
        else:
            country, language, dofs = struct.unpack('>HHI', b[o + 6:o + 14])
            n.locale = (country, language)
            ln = struct.unpack('>I', b[data_off + dofs:data_off + dofs + 4])[0]
            payload = b[data_off + dofs + 4:data_off + dofs + 4 + ln]
            if flags & 4:
                import zstandard
                payload = zstandard.ZstdDecompressor().decompress(payload)
            elif flags & 1:
                # qCompress format: u32 uncompressed size + zlib stream
                payload = zlib.decompress(payload[4:])
            n.data = payload
        return n

    return read_node(0)


def iter_files(node, prefix=''):
    p = prefix + '/' + node.name if node.name else prefix
    if node.is_dir:
        for c in node.children:
            yield from iter_files(c, p)
    else:
        yield p, node


def extract(path, outdir):
    root = parse(path)
    n = 0
    for p, node in iter_files(root):
        dest = os.path.join(outdir, p.lstrip('/'))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        open(dest, 'wb').write(node.data)
        n += 1
    return n


def build(root):
    # flatten tree depth-first (root first), fixed 14-byte nodes
    order = []

    def add(n):
        order.append(n)
        for c in n.children:
            add(c)

    add(root)
    index = {id(n): i for i, n in enumerate(order)}

    names = bytearray()
    name_offsets = {}

    def name_of(n):
        key = n.name
        if key in name_offsets:
            return name_offsets[key]
        off = len(names)
        raw = n.name.encode('utf-16-be')
        names.extend(struct.pack('>H', len(n.name)))
        names.extend(struct.pack('>I', qhash(n.name)))
        names.extend(raw)
        name_offsets[key] = off
        return off

    data = bytearray()
    tree = bytearray()
    for n in order:
        tree.extend(struct.pack('>IH', name_of(n) if n.name else 0, n.flags))
        if n.is_dir:
            first = index[id(n.children[0])] if n.children else 0
            tree.extend(struct.pack('>II', len(n.children), first))
        else:
            tree.extend(struct.pack('>HHI', *n.locale, len(data)))
            payload = n.data or b''
            if n.flags & 1:
                payload = struct.pack('>I', len(payload)) + zlib.compress(payload)
            data.extend(struct.pack('>I', len(payload)))
            data.extend(payload)
    tree_off = 20 + len(data) + len(names)
    data_off = 20
    name_off = 20 + len(data)
    return b'qres' + struct.pack('>IIII', 1, tree_off, data_off, name_off) + bytes(data) + bytes(names) + bytes(tree)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'list':
        for p, n in iter_files(parse(sys.argv[2])):
            print(f'{len(n.data):10d} {p}')
    elif cmd == 'extract':
        print(extract(sys.argv[2], sys.argv[3]), 'files')
    elif cmd == 'roundtrip':  # verify parse/build fidelity
        path = sys.argv[2]
        orig = open(path, 'rb').read()
        rebuilt = build(parse(path))
        print('identical' if rebuilt == orig else f'differs ({len(orig)} vs {len(rebuilt)})')
