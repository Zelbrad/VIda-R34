"""Finding drawables, models and geometries in a decoded GTA VI resource (.zft / .zdr).

A decoded resource is a virtual block (structures; pointers 0x50000000 + offset) followed by a physical block
(buffers; pointers 0x60000000 + offset). Its virtual size comes from the archive's table of contents
(vicerpf `ls --json` prints it as "virtual").

The geometry walk is a Python port of the one in vicerpf's src/model.rs (MIT, github.com/0x000NULL/vicerpf):
drawables are found by shape (shader group at +0x10, model list at +0x50, lower detail lists at +0x58..+0x68);
a model's geometries at +0x08 (count +0x10); a geometry's vertex buffer at +0x08 (data pointer +0x18 into the
physical block, declaration +0x40).
"""
import struct

VIRTUAL, PHYSICAL = 0x50000000, 0x60000000


class Resource:
    """Read helpers over the bytes of a decoded resource."""

    def __init__(self, data, virtual_size):
        self.d, self.virt = data, virtual_size

    def u16(self, o): return struct.unpack_from('<H', self.d, o)[0]
    def u32(self, o): return struct.unpack_from('<I', self.d, o)[0]
    def u64(self, o): return struct.unpack_from('<Q', self.d, o)[0]
    def f32(self, o): return struct.unpack_from('<f', self.d, o)[0]

    def v(self, o):
        """The virtual pointer at o, as an offset into the data (None if it is not one)."""
        if o + 8 > len(self.d): return None
        p = self.u64(o)
        return p - VIRTUAL if VIRTUAL <= p < VIRTUAL + self.virt else None

    def p(self, o):
        """The physical pointer at o, as an offset into the data (None if it is not one)."""
        if o + 8 > len(self.d): return None
        p = self.u64(o)
        return self.virt + p - PHYSICAL if PHYSICAL <= p < PHYSICAL + len(self.d) - self.virt else None

    def geometry_like(self, g):
        vb = self.v(g + 8)
        if vb is None: return False
        vd = self.p(vb + 0x18)
        if not vd or self.v(vb + 0x40) is None: return False
        ml = self.v(g + 0x40)
        if ml is None: return False
        mb = self.v(ml)
        return mb is not None and self.p(mb + 0x18) is not None

    def models(self, lst):
        a = self.v(lst)
        if a is None: return None
        n = self.u16(lst + 8)
        if n == 0 or n > 64: return None
        ms = [self.v(a + 8 * i) for i in range(n)]
        if any(m is None for m in ms): return None
        for m in ms:
            ga, gn = self.v(m + 8), self.u16(m + 0x10)
            if ga is None or gn == 0 or gn > 1024: return None
            for i in range(gn):
                g = self.v(ga + 8 * i)
                if g is None or not self.geometry_like(g): return None
        return ms


def meshlet_extent(r, ml):
    """Bytes a meshlet buffer really holds, which for a few small ones is more than its declared length: their
    vertex references are 4 bytes each, and the declared length counts only part of them."""
    md = r.p(ml + 0x18)
    declared = r.u32(ml + 8) * r.u16(ml + 0xC)
    cnt, ntri, nref = r.u16(md), r.u32(md + 4), r.u32(md + 8)
    base = 12 + 16 * cnt + 4 * ntri
    if declared > 0 and base + 2 * nref > declared: return max(declared, base + 4 * nref)
    return declared


def used_vertices(r, g):
    """How many vertices the geometry's triangles use: its highest meshlet vertex reference + 1."""
    ml = r.v(r.v(g + 0x40))
    md = r.p(ml + 0x18)
    md_len = r.u32(ml + 8) * r.u16(ml + 0xC)
    cnt, ntri, nref = r.u16(md), r.u32(md + 4), r.u32(md + 8)
    refs = md + 12 + 16 * cnt + 4 * ntri
    wide = 12 + 16 * cnt + 4 * ntri + 2 * nref > max(md_len, 1) and md_len > 0
    w = 4 if wide else 2
    nref = min(nref, max(0, (len(r.d) - refs) // w))    # a small buffer that ends the block: read what is there
    top = max(struct.unpack_from('<%d%s' % (nref, 'I' if wide else 'H'), r.d, refs)) if nref else -1
    return top + 1


def geometries(r):
    """Every geometry, in file order (the index into this list is the geometry number used everywhere):
    (drawable offset, geometry offset, vertex data offset, declaration offset, vertex count, vertex buffer)."""
    out = []
    for o in range(0, max(0, r.virt - 0x60), 16):
        lst = r.v(o + 0x50)
        if lst is None: continue
        ms = r.models(lst)
        if not ms: continue
        sg = r.u64(o + 0x10)
        if r.v(o + 0x10) is None and sg != 0: continue
        # the high-detail list at +0x50; lower levels of detail, when present, follow it
        for lod in (0x58, 0x60, 0x68):
            more = r.v(o + lod)
            more = r.models(more) if more is not None else None
            if more: ms = ms + more
        for m in ms:
            ga, gn = r.v(m + 8), r.u16(m + 0x10)
            for i in range(gn):
                g = r.v(ga + 8 * i)
                vb = r.v(g + 8)
                vd, decl = r.p(vb + 0x18), r.v(vb + 0x40)
                out.append((o, g, vd, decl, used_vertices(r, g), vb))
    return out


# packed positions: 64 bits a vertex, fields of 24, 24 and 16 bits
ORDER = {0: [2, 1, 0], 1: [1, 2, 0], 2: [0, 1, 2]}  # model axis k comes from field ORDER[k]
LIMITS = [0xFFFFFF, 0xFFFFFF, 0xFFFF]


def fields(q):
    return [(q >> 8) & 0xFFFFFF, (((q >> 32) & 0xFFFF) << 8) | (q & 0xFF), q >> 48]


def pack(f, q=0):
    a, b, c = f
    return ((a & 0xFFFFFF) << 8) | (b & 0xFF) | (((b >> 8) & 0xFFFF) << 32) | ((c & 0xFFFF) << 48)
