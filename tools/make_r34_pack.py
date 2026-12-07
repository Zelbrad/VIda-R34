"""Build the public VIda-R34 pack: car files + manifest with relative paths + readme + guide, and its zip.
Nothing private: no paths of this PC in any file that goes out."""
import re
import shutil
import zipfile
from pathlib import Path

WORK = Path(r"D:\Games\CarWork")
OUT = WORK / "release" / "VIda-R34"          # the GitHub repo's folder
PACK = OUT / "pack" / "VIda-R34"             # what the zip holds (players unpack it into VIda\cars\)
VERSION = "1.0"

if OUT.exists():
    shutil.rmtree(OUT)
(PACK / "car" / "mods").mkdir(parents=True)

lines = []
n = 0
for line in (WORK / "ganado" / "patches.txt").read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    arch, off, size, path = line.split("\t")
    src = Path(path)
    if "elegy" not in src.name:            # the R35 (Drafter) lines stay out
        continue
    sub = "car/mods" if src.parent.name == "mods_collapsed_v2" else "car"
    dst = PACK / sub / src.name
    shutil.copyfile(src, dst)
    assert dst.stat().st_size == int(size), (src, size)
    lines.append("\t".join((arch, off, size, sub.replace("/", "\\") + "\\" + src.name)))
    n += 1
assert n == 248, n
head = [
    f"# VIda car pack: Nissan Skyline GT-R (BNR34) on the '90 Elegy, version {VERSION}.",
    "# Read by VIda (options.ini: car = cars\\VIda-R34). Tab-separated: archive, offset, size, file (from this folder).",
    "# The game's files on disk are not touched: VIda serves these files when the game reads those places.",
]
(PACK / "patches.txt").write_text("\n".join(head + lines) + "\n", encoding="utf-8")

README = r"""# VIda-R34: Nissan Skyline GT-R R34 for GTA 6 (VIda)

<!-- Video: on GitHub, drag "r34.mp4" into this README in the web editor; GitHub puts its player link here. -->

A Nissan Skyline GT-R (BNR34) in GTA 6, in place of the **Annis '90 Elegy**: every '90 Elegy in the game, on the street or spawned, becomes the R34.

- Full body at three levels of detail, glass, working head/tail/brake/reverse/fog lights
- GTA 6 interior (dash, gauges, steering wheel, seats, door cards) fitted inside the R34 body
- GTA 6 engine bay, suspension and wheel arches; Annis Allander exhaust tips
- The game's own GTA 6 wheels and tyres

**Needs VIda (LARP edition) 1.3 or later.** It only works through VIda: it does not change your game files.

## Install

1. Download `VIda-R34-""" + VERSION + r""".zip` from the Releases page.
2. Unpack it into your VIda folder so you have `VIda\cars\VIda-R34\patches.txt`.
3. In VIda's `options.ini`, set:
   ```ini
   car = cars\VIda-R34
   ```
4. Start the game with your usual VIda launcher. Find a '90 Elegy on the street, or spawn `elegy` with a trainer.

To remove it: `car = off` (or delete the folder). Nothing else changes.

## Known issues

- Doors, hood and trunk don't open and the steering wheel doesn't turn yet.
- With a trainer that puts you straight into a spawned car (Menyoo): once you step out you can't get back in. That is GTA 6's car keys, for every spawned car, not this mod. In Menyoo: Vehicle Options > Keyless / Immobilizer Bypass.

## Credits

- **Original GTA 5 mod:** [Nissan Skyline GT-R (BNR34) by y97y / YCA](https://www.gta5-mods.com/es/vehicles/nissan-skyline-gt-r-bnr34-yca-y97y). The y97y mod's readme credits the original model to Turn 10 Studios (Forza Motorsport 4).
- **Ported to GTA 6** for VIda: body, lights and glass from the GTA 5 mod; interior, engine bay, suspension, wheels and exhaust tips are GTA 6's own ('90 Elegy, Annis Allander).

Nissan and Skyline GT-R are trademarks of Nissan. Not affiliated with Rockstar Games, Take-Two, Nissan or Turn 10.

## Make your own

How it was done, file formats, offsets and every pitfall we hit: [GTA6_VEHICLE_MODDING_GUIDE.md](GTA6_VEHICLE_MODDING_GUIDE.md). Free to use.
"""
(OUT / "README.md").write_text(README, encoding="utf-8")
(PACK / "README.txt").write_text(
    "VIda-R34 " + VERSION + ": Nissan Skyline GT-R (BNR34) in place of the '90 Elegy, for VIda (LARP edition) 1.3 or later.\n\n"
    "Install: put this folder in your VIda folder as cars\\VIda-R34, then in VIda's options.ini set:\n"
    "    car = cars\\VIda-R34\n"
    "Remove: car = off.\n\n"
    "Original GTA 5 mod: Nissan Skyline GT-R (BNR34) by y97y / YCA\n"
    "https://www.gta5-mods.com/es/vehicles/nissan-skyline-gt-r-bnr34-yca-y97y\n"
    "(its readme credits the original model to Turn 10 Studios, Forza Motorsport 4)\n",
    encoding="utf-8")
shutil.copyfile(WORK / "GTA6_VEHICLE_MODDING_GUIDE.md", OUT / "GTA6_VEHICLE_MODDING_GUIDE.md")
vid = Path(r"C:\Users\XXX\Videos\2026-12-07 15-00-46 github.mp4")
shutil.copyfile(vid, OUT / "r34.mp4")

zpath = OUT / f"VIda-R34-{VERSION}.zip"
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in sorted(PACK.rglob("*")):
        if f.is_file():
            z.write(f, Path("cars") / f.relative_to(PACK.parent))
print("files", n, "zip", round(zpath.stat().st_size / 2**20, 1), "MiB")

# leak check over every text file that goes out
BS = chr(92)
# Words that must not go out: your drive paths, user name, email... (fill in your own)
PRIVATE_WORDS = ["users" + re.escape(BS) + "XXX", "your-email@example.com"]
bad = re.compile(r"(?i)\b[a-z]:" + re.escape(BS) + "|" + "|".join(PRIVATE_WORDS))
for f in [OUT / "README.md", PACK / "README.txt", PACK / "patches.txt", OUT / "GTA6_VEHICLE_MODDING_GUIDE.md"]:
    t = f.read_text(encoding="utf-8")
    hits = [(k, m.group()) for k, l in enumerate(t.splitlines(), 1) for m in bad.finditer(l)]
    print(f.name, "leaks:", hits[:5], "BOM:", t.startswith("\ufeff"))
