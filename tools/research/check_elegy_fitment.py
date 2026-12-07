import struct
from collections import Counter
from pathlib import Path

# 1. Check bone indices in elegy_hi VB 0x340880 (and elegy_mid VB 0x3a48b0)
egpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()
def check_bones(vb_off, name):
    hdr = struct.unpack_from("<20I", egpu, vb_off)
    slots = sorted([(idx, x & 0xff, (x >> 8)*2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    for k, (idx, tag, off) in enumerate(slots):
        if idx == 8:
            st = (slots[k+1][2] - off) // nv
            cnt = Counter(egpu[vb_off+off+i*st : vb_off+off+(i+1)*st].hex() for i in range(nv))
            print(f"{name} VB {vb_off:#08x} slot[8] ({st}B) top8: {cnt.most_common(8)}")

for off, nm in [(0x340880, "PAINT VB1"), (0x74e880, "GLASS VB9"), (0x767840, "LIGHTS VB10"), (0x000000, "TRIM VB0")]:
    check_bones(off, nm)

# 2. Check exact wheel hub positions in elegy_hi vs R34 skyline_hi.yft!
# In elegy_hi VB1 (0x340880), find the lowest points along the wheel-arch cutouts (|X| > 0.78, Z in [0.15, 0.35])
# OR find wheel_lf / wheel_lr / wheel_rf / wheel_rr bone positions in R34 skyline_hi.yft crSkeletonData!
buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin").read_bytes()
def p5(off):
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

# Print R34 skeleton bone names & positions (crSkeletonData @ drw+0x18)
drw = p5(0x30)
skel = p5(drw + 0x18)
# In GTA 5 crSkeletonData: +0x20 = Bones ptr, +0x5e = BonesCount (u16)
bones_ptr = p5(skel + 0x20)
bcnt, = struct.unpack_from("<H", buf, skel + 0x5e)
print(f"\nR34 crSkeletonData @ {skel:#x}: {bcnt} bones")
# Each crBoneData is 0x50 bytes: +0x00 = quat(16), +0x10 = trans(12), ..., +0x38 = name ptr
for bi in range(bcnt):
    bo = bones_ptr + bi * 0x50
    np = p5(bo + 0x38)
    if not np: continue
    nm = buf[np : buf.find(b"\x00", np)].decode("ascii", "replace")
    if any(k in nm for k in ("wheel_", "chassis", "door_", "bonnet", "boot")):
        tx, ty, tz = struct.unpack_from("<3f", buf, bo + 0x10)
        print(f"  R34 bone[{bi:2d}] {nm:20s}: ({tx:+.3f}, {ty:+.3f}, {tz:+.3f})")

# Find Elegy wheel arch centers from elegy_hi VB1 (0x340880) vertices near outer fender lip (|X| > 0.82, Z in [0.10, 0.35])
hdr = struct.unpack_from("<20I", egpu, 0x340880)
slots = sorted([(idx, x & 0xff, (x >> 8)*2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
nv = (slots[1][2] - 0x80) // 8
bias = struct.unpack_from("<3f", egpu, 0x340880 + 0x60)
scale = struct.unpack_from("<3f", egpu, 0x340880 + 0x70)
fy, ry = [], []
for i in range(nv):
    pw0, pw1 = struct.unpack_from("<2I", egpu, 0x340880 + 0x80 + i*8)
    x = scale[0]*(pw0>>8) + bias[0]
    y = scale[1]*(((pw1&0xffff)<<8)|(pw0&0xff)) + bias[1]
    z = scale[2]*(pw1>>16) + bias[2]
    if abs(x) > 0.85 and 0.15 < z < 0.32:
        if 0.8 < y < 1.9: fy.append((y, z))
        if -1.9 < y < -0.8: ry.append((y, z))
print(f"\nElegy fender arch vertices: front Y=[{min(p[0] for p in fy):+.3f}..{max(p[0] for p in fy):+.3f}] (mid={(min(p[0] for p in fy)+max(p[0] for p in fy))/2:+.3f}) | rear Y=[{min(p[0] for p in ry):+.3f}..{max(p[0] for p in ry):+.3f}] (mid={(min(p[0] for p in ry)+max(p[0] for p in ry))/2:+.3f})")
