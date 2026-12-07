import struct, sys
sys.path.insert(0, r"D:\Games\CarWork")
def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11; h = (h + (h << 15)) & 0xffffffff
    return h
base = ["chassis","bodyshell","boot","bonnet","bumper_f","bumper_r","plate_f","plate_r","misc_a","misc_b","misc_c","misc_d","misc_e","misc_f",
 "headlight_l","headlight_r","indicator_lf","indicator_rf","indicator_lr","indicator_rr","taillight_l","taillight_r","taillight_m","taillight_m1",
 "brakelight_l","brakelight_r","brakelight_m","reversinglight_l","reversinglight_r","foglight_l","foglight_r","foglight_rl","foglight_rr",
 "neon_l","neon_r","neon_f","neon_b","interiorlight","dashglow","sidelight_l","sidelight_r","sidelight_lr","sidelight_rr","drl_l","drl_r",
 "extralight_1","extralight_2","extralight_3","extralight_4","light_l","light_r","led_l","led_r","exhaust","exhaust_2","exhaust_3","exhaust_4"]
names = set(base)
for n in list(base):
    for suf in ("_glass", "_2", "_1", "_3", "_4", "_led", "_strip", "_glass2"):
        names.add(n + suf)
for side in ("l", "r", "lf", "rf", "lr", "rr", "m", "f", "b"):
    for p in ("headlight", "taillight", "brakelight", "indicator", "drl", "sidelight", "reversinglight", "foglight", "highbeam", "lowbeam", "led", "lightbar"):
        for suf in ("", "_glass", "_led", "_strip", "_2", "_3"):
            names.add(f"{p}_{side}{suf}")
H = {joaat(n): n for n in names}
path, N = sys.argv[1], int(sys.argv[2]); want = [int(x) for x in sys.argv[3].split(",")]
b = open(path, "rb").read()
for bi in want:
    e = b[0x110 + bi * 0x50: 0x110 + bi * 0x50 + 0x50]
    ws = struct.unpack("<20I", e)
    hit = [H[w] for w in ws if w in H]
    tag = [hex(w) for w in ws[:16]]
    print(bi, hit or "-", " ".join(f"{w:08x}" for w in ws[12:20]))
