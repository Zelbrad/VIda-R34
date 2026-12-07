import struct
from collections import Counter
from pathlib import Path

gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()

def sample_vb_attrs(vb_off, label, z_min=-9, z_max=9, y_min=-9, y_max=9):
    hdr = struct.unpack_from("<20I", gpu, vb_off)
    slots = sorted([(idx, x & 0xff, (x >> 8)*2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    bias = struct.unpack_from("<3f", gpu, vb_off + 0x60)
    swiz, = struct.unpack_from("<I", gpu, vb_off + 0x6c)
    scale = struct.unpack_from("<3f", gpu, vb_off + 0x70)
    # Find vertices in target region (e.g. roof center for clean paint!)
    picked = []
    for i in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb_off + 0x80 + i*8)
        a = scale[0]*(pw0>>8) + bias[0]
        b = scale[1]*(((pw1&0xffff)<<8)|(pw0&0xff)) + bias[1]
        c = scale[2]*(pw1>>16) + bias[2]
        x, y, z = (c,b,a) if swiz==0 else ((b,c,a) if swiz==1 else (a,b,c))
        if z_min <= z <= z_max and y_min <= y <= y_max:
            picked.append(i)
    print(f"\n=== {label} @ {vb_off:#08x} ({nv} v, {len(picked)} in region) ===")
    for k, (idx, tag, off) in enumerate(slots):
        if idx in (0, 2, 11, 17): continue
        st = (slots[k+1][2] - off) // nv if k + 1 < len(slots) else 4
        cnt = Counter(gpu[vb_off+off+i*st : vb_off+off+(i+1)*st].hex() for i in picked[:2000])
        top3 = cnt.most_common(3)
        print(f"  slot[{idx:2d}] ({st}B): top3={top3}")

# Paint: center of roof (Z > 0.90)
sample_vb_attrs(0x340880, "PAINT VB1 (roof center)", z_min=0.90, y_min=-1.0, y_max=0.3)
sample_vb_attrs(0x4ddc90, "PAINT VB3 (roof center)", z_min=0.90, y_min=-1.0, y_max=0.3)
# Glass: windshield (Z > 0.65, Y > 0.0)
sample_vb_attrs(0x74e880, "GLASS VB9 (windshield)", z_min=0.65, y_min=0.0, y_max=1.0)
# Lights: headlights (Y > 1.5) & taillights (Y < -1.8)
sample_vb_attrs(0x767840, "LIGHTS VB10 (taillights)", y_min=-2.3, y_max=-1.8)
# Dark trim / chassis: VB0
sample_vb_attrs(0x000000, "DARK TRIM VB0 (front grille)", y_min=1.5, y_max=2.1)
sample_vb_attrs(0x6e00b0, "EXT TRIM VB8 (bumper trim)", y_min=1.5, y_max=2.2)
