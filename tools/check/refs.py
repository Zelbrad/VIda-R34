import struct, sys
from pathlib import Path
W = Path(r"D:\Games\CarWork\elegy"); name = "elegy_hi"
cpu = (W/f"{name}_cpu0.bin").read_bytes()
def dump(off, n=0x40, label=""):
    ws = struct.unpack_from(f"<{n//4}I", cpu, off)
    print(f"  {label} @{off:#x}:", " ".join(f"{w:08x}" for w in ws))
for k, refs in [(15, [0x5d3a0, 0x368e0, 0x59d20, 0x5d3c0, 0x502f0]), (24, [0x5d600, 0x37420, 0x5a2c0, 0x5d620, 0x50650]), (11, [0x5d2a0, 0x363e0, 0x59aa0, 0x5d2c0, 0x50170])]:
    print(f"k{k}")
    for r in refs: dump(r, 0x40, hex(r))
