import struct
from pathlib import Path

buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin").read_bytes()
hits = []
for off in range(0, len(buf) - 0x70, 8):
    ic, fc, vc, ipf = struct.unpack_from("<IIHH", buf, off + 0x58)
    if ipf == 3 and 10 <= fc <= 200000 and ic == fc * 3 and 10 <= vc <= 65535:
        vb_p, = struct.unpack_from("<Q", buf, off + 0x18)
        ib_p, = struct.unpack_from("<Q", buf, off + 0x38)
        if (vb_p >> 28) == 5 and (ib_p >> 28) == 5:
            hits.append((off, vc, fc, vb_p & 0xfffffff, ib_p & 0xfffffff))
print(f"skyline_hi.yft: {len(hits)} geometry blocks | total verts={sum(h[1] for h in hits):,} | total tris={sum(h[2] for h in hits):,}")
for off, vc, fc, vbo, ibo in hits[:10]:
    u = [hex(x) for x in struct.unpack_from("<10I", buf, vbo)]
    ib_u = [hex(x) for x in struct.unpack_from("<6I", buf, ibo)]
    print(f"  geom@{off:#08x}: verts={vc:5d} tris={fc:5d}")
    print(f"    vb@{vbo:#08x}: {u}")
    print(f"    ib@{ibo:#08x}: {ib_u}")
