import struct, zlib, re
from pathlib import Path

lvl = Path(r"D:\Games\XXX\levels.rpf")
out = Path(r"D:\Games\CarWork\elegy")
out.mkdir(parents=True, exist_ok=True)

lods = [
    ("elegy_hi",  (0x1139f54010, 113606), (0x1139f6fbe0, 2772), (0x1139f706c0, 4203728)),
    ("elegy_mid", (0x113a3d4010, 121490), (0x113a3f1ab0, 4385), (0x113a3f2be0, 4123300)),
    ("elegy_lo",  (0x1139c01010, 220690), (0x1139c36e30, 5174), (0x1139c38270,   84355)),
]

def dump_and_inspect(name, c0_info, c1_info, g0_info):
    with lvl.open("rb") as f:
        f.seek(c0_info[0]); cpu0 = zlib.decompress(f.read(c0_info[1]), 15)
        f.seek(c1_info[0]); cpu1 = zlib.decompress(f.read(c1_info[1]), 15)
        f.seek(g0_info[0]); gpu0 = zlib.decompress(f.read(g0_info[1]), 15)
    (out / f"{name}_cpu0.bin").write_bytes(cpu0)
    (out / f"{name}_cpu1.bin").write_bytes(cpu1)
    (out / f"{name}_gpu0.bin").write_bytes(gpu0)
    cpu = cpu0 + cpu1
    print(f"\n================ {name}: cpu={len(cpu):,} B | gpu={len(gpu0):,} B ================")

    # Find ALL VBs (42 40 00 00) and Meshlet IBs
    vbs = {}
    ibs = []
    for coff in range(0, len(cpu) - 8, 8):
        v, = struct.unpack_from("<Q", cpu, coff)
        if (v >> 28) == 6 and (v & 0x0fffffff) < len(gpu0):
            goff = v & 0x0fffffff
            if gpu0[goff:goff+4] == b"\x42\x40\x00\x00":
                hdr = struct.unpack_from("<20I", gpu0, goff)
                offs = sorted((x >> 8) * 2 for x in hdr[1:18] if x != 0)
                nv = (offs[0] - 0x80) // 8 if offs and offs[0] > 0x80 else 0
                bias = struct.unpack_from("<3f", gpu0, goff + 0x60)
                swiz, = struct.unpack_from("<I", gpu0, goff + 0x6c)
                scale = struct.unpack_from("<3f", gpu0, goff + 0x70)
                # Compute actual AABB of this VB (quick sample every max(1, nv//200))
                mins, maxs = [1e9]*3, [-1e9]*3
                step = max(1, nv // 200)
                for i in range(0, nv, step):
                    w0, w1 = struct.unpack_from("<2I", gpu0, goff + 0x80 + i*8)
                    a = scale[0]*(w0>>8) + bias[0]
                    b = scale[1]*(((w1&0xffff)<<8)|(w0&0xff)) + bias[1]
                    c = scale[2]*(w1>>16) + bias[2]
                    p = (c,b,a) if swiz==0 else ((b,c,a) if swiz==1 else (a,b,c))
                    for k in range(3):
                        if p[k] < mins[k]: mins[k] = p[k]
                        if p[k] > maxs[k]: maxs[k] = p[k]
                vbs[goff] = (coff, nv, swiz, mins, maxs)
            else:
                w0, w1, w2 = struct.unpack_from("<3I", gpu0, goff)
                nm, nt = w0 & 0x1ffff, w1
                if 1 <= nm <= 4096 and 1 <= nt <= 500000 and 1 <= w2 <= 200000:
                    vi_off = goff + 12 + nm*16 + nt*4
                    if vi_off + w2*2 <= len(gpu0):
                        max_vi = max(struct.unpack_from(f"<{w2}H", gpu0, vi_off))
                        ibs.append((coff, goff, nm, nt, w2, max_vi))

    # Print paired VBs sorted by triangle count descending!
    paired = []
    for coff, ib, nm, nt, w2, max_vi in ibs:
        match = [g for g, (_, nv, _, _, _) in vbs.items() if nv == max_vi + 1]
        if not match:
            match = [g for g, (_, nv, _, _, _) in vbs.items() if max_vi < nv <= max_vi + 64]
        vb = match[0] if match else None
        paired.append((nt, vb, ib, nm, w2, max_vi))

    tot_t = sum(x[0] for x in paired)
    print(f"Found {len(vbs)} VBs, {len(ibs)} Meshlet IBs (total {tot_t:,} tris):")
    for nt, vb, ib, nm, w2, max_vi in sorted(paired, reverse=True):
        if vb is not None:
            _, nv, swiz, mn, mx = vbs[vb]
            aabb = f"X=[{mn[0]:+.2f},{mx[0]:+.2f}] Y=[{mn[1]:+.2f},{mx[1]:+.2f}] Z=[{mn[2]:+.2f},{mx[2]:+.2f}]"
            # Check if looks like a wheel/rim (small centered around 0,0,0 with width ~0.25m, radius ~0.35m)
            tag = " [WHEEL?]" if (mx[0]-mn[0] < 0.45 and mx[1]-mn[1] < 0.9 and mx[2]-mn[2] < 0.9 and abs(mn[1]+mx[1]) < 0.2 and abs(mn[2]+mx[2]) < 0.2) else ""
            print(f"  VB {vb:#08x} ({nv:5d} v, sw={swiz}) <-> IB {ib:#08x} ({nt:5d} t, {nm:3d} m, {w2:5d} vi) | {aabb}{tag}")
        else:
            print(f"  VB     NONE          <-> IB {ib:#08x} ({nt:5d} t, {nm:3d} m, {w2:5d} vi, max_v={max_vi})")

    # Check if 'wheel' appears in CPU strings
    wstrs = list(dict.fromkeys(m.group(0)[:-1].decode("ascii") for m in re.finditer(rb"[A-Za-z0-9_]*wheel[A-Za-z0-9_]*\x00", cpu, re.I)))
    print(f"  Wheel-related CPU strings: {wstrs[:15]}")

for name, c0, c1, g0 in lods:
    dump_and_inspect(name, c0, c1, g0)
