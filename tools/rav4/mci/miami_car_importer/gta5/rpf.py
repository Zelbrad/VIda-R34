"""RPF7 archives as OpenIV writes them for mods (table of contents not encrypted). Archives encrypted with the
game's own keys (the game's files, some old mods) are refused: the keys are the game's, not ours."""
import struct
import zlib
from .rsc import inflate, Rsc

MAGIC = 0x52504637
OPEN, NONE = 0x4E45504F, 0
BLOCK = 512


class Entry:
    def __init__(self, name, path, directory):
        self.name, self.path, self.directory = name, path, directory
        self.offset = self.size = self.usize = 0
        self.resource = self.encrypted = False
        self.sys_flags = self.gfx_flags = 0
        self.version = 0

    def __repr__(self): return f'Entry({self.path!r})'


class Rpf:
    def __init__(self, data, name='archive.rpf', base=0):
        """`data` is the whole archive (bytes); `base` is where it starts when it sits inside another archive."""
        self.data, self.name, self.base = data, name, base
        magic, count, names_len, enc = struct.unpack_from('<4I', data, base)
        if magic != MAGIC: raise ValueError(f'{name}: not an RPF7 archive')
        if enc not in (OPEN, NONE):
            raise ValueError(f'{name}: encrypted with the game\'s keys; only OpenIV (unencrypted) archives can be read')
        raw = [struct.unpack_from('<2I', data, base + 16 + 16 * i) for i in range(count)]
        names = bytes(data[base + 16 + 16 * count: base + 16 + 16 * count + names_len])
        def nm(o):
            e = names.find(b'\0', o); return names[o:e if e >= 0 else None].decode('latin-1')
        self.entries = []
        kids = {}
        for i, (y, x) in enumerate(raw):
            rec = base + 16 + 16 * i
            if x == 0x7FFFFF00:
                e = Entry(nm(y), '', True)
                _, _, first, n = struct.unpack_from('<4I', data, rec)
                kids[i] = (first, n)
            else:
                lo = struct.unpack_from('<Q', data, rec)[0]
                if x & 0x80000000:
                    e = Entry(nm(y & 0xFFFF), '', False); e.resource = True
                    e.size = int.from_bytes(data[rec + 2:rec + 5], 'little')
                    e.offset = int.from_bytes(data[rec + 5:rec + 8], 'little') & 0x7FFFFF
                    e.sys_flags, e.gfx_flags = struct.unpack_from('<2I', data, rec + 8)
                    e.version = (((e.sys_flags >> 28) & 0xF) << 4) + ((e.gfx_flags >> 28) & 0xF)
                else:
                    e = Entry(nm(lo & 0xFFFF), '', False)
                    e.size = (lo >> 16) & 0xFFFFFF; e.offset = (lo >> 40) & 0xFFFFFF
                    e.usize, enc_t = struct.unpack_from('<2I', data, rec + 8)
                    e.encrypted = bool(enc_t)
            self.entries.append(e)
        def walk(i, prefix):
            first, n = kids[i]
            for j in range(first, first + n):
                e = self.entries[j]
                e.path = prefix + e.name
                if e.directory:
                    e.path += '/'; walk(j, e.path)
        if self.entries: walk(0, '')
        self.files = [e for e in self.entries if not e.directory]

    def read(self, e):
        """The file's content. A resource comes back as a loaded `Rsc`; a binary file as bytes."""
        if e.encrypted: raise ValueError(f'{e.path}: encrypted with the game\'s keys')
        start = self.base + e.offset * BLOCK
        if e.resource:
            size = e.size
            if size == 0xFFFFFF:     # larger than 16 MiB: the real size is spread over the resource's header
                h = self.data[start:start + 16]
                size = h[7] | (h[14] << 8) | (h[5] << 16) | (h[2] << 24)
            if size == 0: raise ValueError(f'{e.path}: empty resource')
            return Rsc.from_stream(self.data[start + 16:start + size], e.version, e.sys_flags, e.gfx_flags)
        size = e.size or e.usize
        blob = self.data[start:start + size]
        return inflate(blob) if e.size else bytes(blob)

    def nested(self, e):
        """An .rpf file inside this archive, opened without copying it."""
        start = self.base + e.offset * BLOCK
        return Rpf(self.data, e.path, start)
