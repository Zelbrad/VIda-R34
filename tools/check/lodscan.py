"""Look for LOD-distance-like float runs (2+ increasing round floats 5..2000) in Elegy cpu0 files."""
import struct, sys
from pathlib import Path
W = Path(r"D:\Games\CarWork\elegy")
for name in ("elegy_lo_cpu0.bin", "elegy_hi_cpu0.bin", "elegy_mid_cpu0.bin"):
    b = (W / name).read_bytes()
    n = len(b) // 4
    f = struct.unpack_from(f"<{n}f", b, 0)
    def ok(v): return 4.0 <= v <= 3000.0 and abs(v - round(v * 4) / 4) < 1e-4
    hits = []
    for i in range(n - 3):
        if ok(f[i]) and ok(f[i + 1]) and f[i] < f[i + 1]:
            j = i
            while j + 1 < n and ok(f[j + 1]) and f[j] <= f[j + 1]: j += 1
            if j - i >= 1 and (i == 0 or not ok(f[i - 1])):
                hits.append((i * 4, [f[k] for k in range(i, min(j + 1, i + 8))]))
    print(f"== {name}: {len(hits)} runs")
    for off, vals in hits[:60]:
        print(f"  {off:#08x}: {vals}")
