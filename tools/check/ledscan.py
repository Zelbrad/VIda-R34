import struct, sys, numpy as np
from pathlib import Path
name = sys.argv[1]
cpu = Path(rf"D:\Games\CarWork\drafter\{name}.bin").read_bytes() if "drafter" in name else Path(rf"D:\Games\CarWork\elegy\{name}.bin").read_bytes()
n = len(cpu) // 4
f = np.frombuffer(cpu[:n * 4], dtype="<f4")
hits = []
for i in range(n - 2):
    x, y, z = f[i], f[i + 1], f[i + 2]
    if not (np.isfinite(x) and np.isfinite(y) and np.isfinite(z)): continue
    if 0.05 < abs(x) < 1.0 and 1.5 < abs(y) < 2.6 and 0.05 < z < 0.9 and abs(x) > 1e-3:
        hits.append((i * 4, float(x), float(y), float(z)))
# group into runs of nearby offsets
runs = []
for h in hits:
    if runs and h[0] - runs[-1][-1][0] <= 0x40: runs[-1].append(h)
    else: runs.append([h])
print(name, len(cpu), "hits", len(hits), "runs", len(runs))
for r in runs:
    if len(r) >= 3 or True:
        print(f"  {r[0][0]:#08x}..{r[-1][0]:#08x} n={len(r):3d} first=({r[0][1]:.3f},{r[0][2]:.3f},{r[0][3]:.3f}) last=({r[-1][1]:.3f},{r[-1][2]:.3f},{r[-1][3]:.3f})")
