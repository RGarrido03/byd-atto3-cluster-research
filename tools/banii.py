#!/usr/bin/env python3
"""Unpack / pack BYD BANII boot animations (bootanimation partition).

Layout (little endian):
  magic  6 bytes  "BANII\\0"
  u16    0x0014 (header/version field, preserved as-is)
  then repeated records:
    u32 size        (total record size, multiple of 8, includes this field)
    JPEG frame, zero padded to size - 4
"""
import struct, sys, os

MAGIC = b'BANII\x00'


def unpack(path, outdir):
    b = open(path, 'rb').read()
    assert b[:6] == MAGIC, 'not a BANII file'
    field = struct.unpack('<H', b[6:8])[0]
    pos, n = 8, 0
    os.makedirs(outdir, exist_ok=True)
    while pos + 4 <= len(b):
        ln = struct.unpack('<I', b[pos:pos + 4])[0]
        slot = b[pos + 4:pos + ln]
        end = slot.rfind(b'\xff\xd9')
        if end < 0 or not slot.startswith(b'\xff\xd8'):
            break
        open(os.path.join(outdir, f'frame-{n:03d}.jpg'), 'wb').write(slot[:end + 2])
        assert ln % 8 == 0, f'record {n} not 8-byte aligned ({ln})'
        pos += ln
        n += 1
    return field, n, len(b) - pos


def pack(frame_paths, out_path, field=0x14):
    out = bytearray(MAGIC + struct.pack('<H', field))
    for p in frame_paths:
        jpg = open(p, 'rb').read()
        ln = (4 + len(jpg) + 7) & ~7
        out += struct.pack('<I', ln)
        out += jpg + b'\x00' * (ln - 4 - len(jpg))
    open(out_path, 'wb').write(out)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'unpack':
        field, n, rest = unpack(sys.argv[2], sys.argv[3])
        print(f'field=0x{field:x} frames={n} trailing={rest}')
    elif cmd == 'pack':
        frames = sorted(os.path.join(sys.argv[2], f) for f in os.listdir(sys.argv[2]) if f.endswith('.jpg'))
        pack(frames, sys.argv[3])
        print(f'packed {len(frames)} frames -> {sys.argv[3]}')
