"""RSC7 resources: a 16-byte header (magic, version, two page-flag words) and a deflate stream holding the
virtual ("system") block followed by the physical ("graphics") block. Pointers are 0x5xxxxxxx (virtual) or
0x6xxxxxxx (physical) plus the offset in that block."""
import struct
import zlib

MAGIC7 = 0x37435352
MAGIC8 = 0x38435352


def size_from_flags(f):
    """Size in bytes of the block a page-flag word describes."""
    s = (((f >> 27) & 1) + (((f >> 26) & 1) << 1) + (((f >> 25) & 1) << 2) + (((f >> 24) & 1) << 3)
         + (((f >> 17) & 0x7F) << 4) + (((f >> 11) & 0x3F) << 5) + (((f >> 7) & 0xF) << 6)
         + (((f >> 5) & 0x3) << 7) + (((f >> 4) & 0x1) << 8))
    return (0x200 << (f & 0xF)) * s


def inflate(data):
    """Raw deflate (what GTA uses), then zlib, then the bytes as stored."""
    for wbits in (-15, 15):
        try:
            return zlib.decompressobj(wbits).decompress(data)
        except zlib.error:
            pass
    return bytes(data)


class Rsc:
    def __init__(self, sys_block, gfx_block, version=0, sys_flags=0, gfx_flags=0):
        self.sys, self.gfx = bytes(sys_block), bytes(gfx_block)
        self.version, self.sys_flags, self.gfx_flags = version, sys_flags, gfx_flags

    @classmethod
    def load(cls, b):
        """From a whole resource file (header included)."""
        if len(b) < 16: raise ValueError('file too small to be a resource')
        magic, version, sf, gf = struct.unpack_from('<4I', b)
        if magic == MAGIC8: raise ValueError('RSC8 (GTA V Enhanced) is not supported: use the legacy edition files')
        if magic != MAGIC7: raise ValueError('not an RSC7 resource (wrong file type, or encrypted)')
        return cls.from_stream(b[16:], version, sf, gf)

    @classmethod
    def from_stream(cls, stream, version, sf, gf):
        """From the compressed stream alone (an RPF entry has no header; its flags are in the entry)."""
        d = inflate(stream)
        n = min(size_from_flags(sf), len(d))
        return cls(d[:n], d[n:], version, sf, gf)

    def _mem(self, p, n):
        if p >> 32: raise IndexError(f'pointer 0x{p:X}')
        block = {5: self.sys, 6: self.gfx}.get((p >> 28) & 0xF)
        off = p & 0x0FFFFFFF
        if block is None or off + n > len(block): raise IndexError(f'pointer 0x{p:X} outside the resource')
        return block, off

    def bytes(self, p, n):
        b, o = self._mem(p, n); return b[o:o + n]

    def u8(self, p): b, o = self._mem(p, 1); return b[o]
    def u16(self, p): b, o = self._mem(p, 2); return struct.unpack_from('<H', b, o)[0]
    def i16(self, p): b, o = self._mem(p, 2); return struct.unpack_from('<h', b, o)[0]
    def u32(self, p): b, o = self._mem(p, 4); return struct.unpack_from('<I', b, o)[0]
    def u64(self, p): b, o = self._mem(p, 8); return struct.unpack_from('<Q', b, o)[0]
    def f32(self, p): b, o = self._mem(p, 4); return struct.unpack_from('<f', b, o)[0]
    def floats(self, p, n): b, o = self._mem(p, 4 * n); return struct.unpack_from(f'<{n}f', b, o)

    def cstr(self, p, limit=256):
        if not p: return ''
        try: b, o = self._mem(p, 1)
        except IndexError: return ''
        e = b.find(b'\0', o, o + limit)
        return b[o:e if e >= 0 else o + limit].decode('latin-1')
