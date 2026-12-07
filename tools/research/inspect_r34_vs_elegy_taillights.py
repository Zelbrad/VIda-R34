import struct, sys
from collections import Counter
from pathlib import Path
import numpy as np

sys.path.insert(0, r"D:\Games\CarWork")
import pack_r34_into_elegy as p

# 1. Measure exact R34 4-round taillight centers + 2 reverse lamp centers (in Elegy space!)
gs = p.load_r34_geoms(p.R34_HI_SYS, 0)
tl_pts = {"L_out": [], "L_in": [], "R_in": [], "R_out": [], "rev_L": [], "rev_R": [], "brake_m": []}
for g in gs:
    if g["shader"] != "vehicle_lightsemissive": continue
    for v, b in zip(g["verts"], g["bones"]):
        x, y, z = v
        if b in ("taillight_l", "indicator_lr"):
            tl_pts["L_out" if x < -0.57 else "L_in"].append(v)
        elif b in ("taillight_r", "indicator_rr"):
            tl_pts["R_out" if x > +0.57 else "R_in"].append(v)
        elif b == "misc_e":
            tl_pts["rev_L" if x < 0 else "rev_R"].append(v)
        elif b == "brakelight_m":
            tl_pts["brake_m"].append(v)

print("=== Exact R34 rear lamp centers (in Elegy space) ===")
for k, pts in tl_pts.items():
    if not pts: continue
    arr = np.array(pts)
    lo, hi, c = arr.min(0), arr.max(0), arr.mean(0)
    print(f"  {k:8s} n={len(pts):4d} center=({c[0]:+.3f}, {c[1]:+.3f}, {c[2]:+.3f})  X[{lo[0]:+.3f},{hi[0]:+.3f}] Y[{lo[1]:+.3f},{hi[1]:+.3f}] Z[{lo[2]:+.3f},{hi[2]:+.3f}]")

# 2. Inspect stock Elegy 0x6e00b0 (bulbs) and 0x767840 (lenses) for 0x140/0x141 vs 0x142/0x143!
gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()
def dump_lamp_vb(vb, want_bones, label):
    nv, slots = p.parse_vb_info(gpu, vb)
    bx, by, bz, _, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, vb + 0x60)
    si = {idx: (o, (slots[j+1][2]-o)//nv if j+1<len(slots) else (8 if idx==17 else 4)) for j,(idx,tag,o) in enumerate(slots)}
    bo, bs = si[8]
    print(f"\n=== Stock Elegy {label} (VB {vb:#x}) ===")
    for wb in want_bones:
        pts_m = {}
        for i in range(nv):
            b = gpu[vb+bo+i] if bs==1 else struct.unpack_from("<H", gpu, vb+bo+i*bs)[0]
            if b != wb: continue
            pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + i*8)
            pt = (bx+((pw0>>8)&0xffffff)*sx, by+((pw0&0xff)|((pw1&0xffff)<<8))*sy, bz+((pw1>>16)&0xffff)*sz)
            s1 = gpu[vb+si[1][0]+i*4:vb+si[1][0]+(i+1)*4].hex()
            s12 = gpu[vb+si[12][0]+i*4:vb+si[12][0]+(i+1)*4].hex()
            s13 = gpu[vb+si[13][0]+i*4:vb+si[13][0]+(i+1)*4].hex()
            pts_m.setdefault(s1, []).append((pt, s12, s13))
        for s1, lst in sorted(pts_m.items()):
            arr = np.array([x[0] for x in lst])
            lo, hi = arr.min(0), arr.max(0)
            s12c = Counter(x[1] for x in lst).most_common(2)
            s13c = Counter(x[2] for x in lst).most_common(2)
            print(f"  bone {wb:#05x} s1={s1} n={len(lst):3d} X[{lo[0]:+.3f},{hi[0]:+.3f}] Y[{lo[1]:+.3f},{hi[1]:+.3f}] Z[{lo[2]:+.3f},{hi[2]:+.3f}] s12={s12c} s13={s13c}")

dump_lamp_vb(0x6e00b0, [0x140, 0x142, 0x086, 0x02e, 0x025], "Bulbs 0x6e00b0")
dump_lamp_vb(0x767840, [0x141, 0x143, 0x087, 0x02f, 0x026], "Lenses 0x767840")

# 3. Check Elegy crSkeletonData arrays in elegy_hi_cpu0.bin and elegy_mid_cpu0.bin!
for fn in ("elegy_hi_cpu0.bin", "elegy_mid_cpu0.bin"):
    c0 = (Path(r"D:\Games\CarWork\elegy") / fn).read_bytes()
    p_sk = c0.find(struct.pack("<Q", 0x50000110))
    print(f"\n=== {fn}: crSkeletonData ptr to 0x110 at {hex(p_sk) if p_sk!=-1 else None} ===")
    if p_sk != -1:
        for off in range(0, 0x30, 8):
            print(f"  +{off:02x}: {struct.unpack_from('<Q', c0, p_sk+off)[0]:#018x}")
        # Verify m_ParentIndices!
        par_exp = struct.pack("<358h", *[struct.unpack_from("<h", c0, 0x110 + i*0x50 + 0x46)[0] for i in range(358)])
        print("  m_ParentIndices at:", hex(c0.find(par_exp)) if c0.find(par_exp) != -1 else None)
