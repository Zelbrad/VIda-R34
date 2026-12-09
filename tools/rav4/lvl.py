"""Reading chunks of levels.rpf: one zlib stream at a known offset, decoded to a known size."""
import zlib


def chunk(f, off, size):
    f.seek(int(off, 16) if isinstance(off, str) else off)
    o = zlib.decompressobj(15); out = b''
    while len(out) < size and not o.eof:
        blk = f.read(1 << 20)
        if not blk: break
        out += o.decompress(blk)
    if len(out) != size:
        raise SystemExit(f'chunk at {off}: decoded {len(out)} bytes, expected {size} (a different game version?)')
    return out
