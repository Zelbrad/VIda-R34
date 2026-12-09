"""One geometry's buffers, and laying the physical block out again after buffers change size.

Layouts (offsets from the structure; v = virtual pointer, p = physical pointer):
  geometry:       +0x08 v vertex buffer, +0x40 v meshlet object, +0x58 copy of the vertex buffer's +0x08
  vertex buffer:  +0x08 u32 length in units, +0x0C u16 unit (4), +0x18 p vertex data, +0x40 v declaration
  declaration:    u32 stream offset per slot (52 slots), u8 size at +0xD0, u8 format at +0x104
  vertex data:    header 0x80 (+0x00: 23 words offset << 7 | format, +0x60 offsets, +0x6C axis order,
                  +0x70 scales), then one stream per slot, packed: each at a multiple of 4
  meshlet object: +0x00 v buffer, +0x08 u16 meshlets, +0x0A u16 triangles,
                  +0x0C u32 (flags 0x800000FF kept) | references << 8
  meshlet buffer: +0x08 u32 length in units, +0x0C u16 unit (4), +0x18 p data
  meshlet data:   u16 count, u16 flags, u32 triangles, u32 references; 16 bytes a meshlet
                  (u16 counts, u16 radius, u16 first reference, u16 first triangle, u64 centre);
                  triangles (u32: three 7-bit indices, meshlet number << 21); references (u16 vertex numbers);
                  with flag 0x4000 a u16 bone a meshlet (0xFFFF none) right after them; zeros to a multiple
                  of 16, sized as if the references were padded to 4 bytes
"""
import struct
from .resource import Resource, geometries, meshlet_extent

SLOTS = 52


def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]


def padded(n, nref):
    """A meshlet buffer's length: the contents, 2 more bytes when the references are odd in number, to a
    multiple of 16."""
    return (n + 2 * (nref & 1) + 15) // 16 * 16


class Geometry:
    """One geometry's buffers, read from a Resource."""

    def __init__(self, r, g):
        d = r.d
        self.g, self.vb = g, r.v(g + 8)
        self.vd, self.decl = r.p(self.vb + 0x18), r.v(self.vb + 0x40)
        self.vbytes = u32(d, self.vb + 8) * u16(d, self.vb + 0xC)
        self.mo = r.v(g + 0x40)
        self.ml = r.v(self.mo)
        self.md = r.p(self.ml + 0x18)
        self.mbytes = u32(d, self.ml + 8) * u16(d, self.ml + 0xC)
        self.slots = [(k, u32(d, self.decl + 4 * k), d[self.decl + 0xD0 + k]) for k in range(SLOTS) if d[self.decl + 0xD0 + k]]
        self.slots.sort(key=lambda x: x[1])
        self.sizes = {k: z for k, _, z in self.slots}
        self.formats = {k: d[self.decl + 0x104 + k] for k, _, _ in self.slots}
        self.nvert = ((self.slots[1][1] if len(self.slots) > 1 else self.vbytes) - 0x80) // self.slots[0][2]
        md = self.md
        self.cnt, self.flags, self.ntri, self.nref = struct.unpack_from('<HHII', d, md)
        self.desc = [bytearray(d[md + 12 + 16 * k: md + 28 + 16 * k]) for k in range(self.cnt)]
        t0 = md + 12 + 16 * self.cnt
        self.tris = list(struct.unpack_from('<%dI' % self.ntri, d, t0))
        self.refs = list(struct.unpack_from('<%dH' % self.nref, d, t0 + 4 * self.ntri))
        self.hasbones = bool(self.flags & 0x4000)     # one bone a meshlet
        self.bones = list(struct.unpack_from('<%dH' % self.cnt, d, t0 + 4 * self.ntri + 2 * self.nref)) if self.hasbones else []
        # meshlet k: references [rs[k], rs[k+1]), triangles [ts[k], ts[k+1]) (the u16 starts wrap)
        self.rs, self.ts, last = [], [], (0, 0)
        for k in range(self.cnt):
            a, b = u16(self.desc[k], 4), u16(self.desc[k], 6)
            while a < last[0]: a += 1 << 16
            while b < last[1]: b += 1 << 16
            self.rs.append(a); self.ts.append(b); last = (a, b)
        self.rs.append(self.nref); self.ts.append(self.ntri)
        self.streams = {k: bytes(d[self.vd + off: self.vd + off + z * self.nvert]) for k, off, z in self.slots}
        self.header = bytearray(d[self.vd: self.vd + 0x80])

    def check(self, d):
        """Assert the buffers agree with each other (counts, offsets, meshlets)."""
        off = 0x80
        for k, o, z in self.slots:
            off = (off + 3) & ~3
            assert o == off, f'slot {k} at 0x{o:x}, expected 0x{off:x}'
            off += z * self.nvert
        off = (off + 3) & ~3
        assert off == self.vbytes, f'streams end 0x{off:x}, buffer 0x{self.vbytes:x}'
        hw = {(u32(self.header, 4 * i) >> 7) & ~3 for i in range(23) if u32(self.header, 4 * i)}
        assert hw <= {o for _, o, _ in self.slots}, f'header offsets {sorted(hw)} not in the declaration'
        assert max(self.refs) < self.nvert, f'reference {max(self.refs)} past {self.nvert} vertices'
        for k in range(self.cnt):
            nr = self.rs[k + 1] - self.rs[k]
            assert 0 < nr <= 128
            for t in range(self.ts[k], self.ts[k + 1]):
                w = self.tris[t]
                assert w >> 21 == k, f'triangle {t} says meshlet {w >> 21}, is in {k}'
                assert max(w & 127, (w >> 7) & 127, (w >> 14) & 127) < nr
        mo = u32(d, self.mo + 0xC)
        assert u16(d, self.mo + 8) == self.cnt and u16(d, self.mo + 0xA) == self.ntri & 0xFFFF and (mo >> 8) & 0x7FFFFF == self.nref
        need = 12 + 16 * self.cnt + 4 * self.ntri + 2 * self.nref + 2 * len(self.bones)
        assert self.mbytes == padded(need, self.nref), f'meshlet buffer {self.mbytes}, contents {need}'


def relayout(d, virt, new):
    """The resource with its physical block laid out again: every geometry's vertex and meshlet buffers in their
    old order, `new` (geometry offset -> (vertex data, meshlet data)) in place of some, each at a multiple of 16
    bytes, none across the end of the block's 64 KiB-multiple part (the game maps that part and the rest apart).
    Every pointer to a buffer is set again. Returns the new bytes."""
    r = Resource(d, virt)
    bufs = []                     # (old offset, bytes, pointer field)
    for o, g, *_rest in geometries(r):
        vb = r.v(g + 8); ml = r.v(r.v(g + 0x40))
        vd, md = r.p(vb + 0x18), r.p(ml + 0x18)
        if g in new:
            vdata, m = new[g]
        else:
            vdata = bytes(d[vd: vd + u32(d, vb + 8) * u16(d, vb + 0xC)])
            m = bytes(d[md: md + meshlet_extent(r, ml)])
        bufs.append((vd - virt, vdata, vb + 0x18))
        bufs.append((md - virt, m, ml + 0x18))
    olds = sorted(o for o, _, _ in bufs)
    assert len(set(olds)) == len(olds), 'a buffer shared by two geometries'
    bufs.sort(key=lambda b: b[0])
    # the boundary depends on the total, which depends on the padding at the boundary: settle it
    boundary = None
    for _ in range(8):
        at, place = 0, []
        for _, b, _ in bufs:
            at = (at + 15) & ~15
            if boundary is not None and at < boundary < at + len(b):
                at = boundary
            place.append(at); at += len(b)
        total = max((at + 15) & ~15, len(d) - virt)   # never smaller than before (some end in zero padding)
        if boundary is not None and (total & ~0xFFFF) < boundary:
            total = boundary + 16     # leaving the boundary where it was shrank the block below it: pad past it
        nb = total & ~0xFFFF
        if nb == boundary or (boundary is None and not any(p < nb < p + len(b) for p, (_, b, _) in zip(place, bufs))):
            break
        boundary = nb
    else:
        raise RuntimeError('the layout does not settle')
    assert not any(p < (total & ~0xFFFF) < p + len(b) for p, (_, b, _) in zip(place, bufs))
    phys = bytearray(total)
    out = bytearray(d[:virt])
    for p, (_, b, field) in zip(place, bufs):
        phys[p: p + len(b)] = b
        struct.pack_into('<Q', out, field, 0x60000000 + p)
    return out + phys
