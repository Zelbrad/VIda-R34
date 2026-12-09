# RAV4 GR Sport on the Allander

A second car with the guide's method: the "2026 Toyota RAV4 GR Sport" GTA 5 mod (by Edik, libertycity.net) on the
Karin Allander, shipped as a VIda car pack (`cars\VIda-RAV4`, `car = cars\VIda-RAV4`). The packer is
`../pack_r34_into_elegy.py`; these scripts are the RAV4 side (host tables, parts, interior, culling, pack).

No game data and no part of the mod is here: `extract.py` reads your own `levels.rpf` and your own copy of the mod.

## Needs
Python 3.10+ with `numpy`, `scipy`, `fast-simplification`, `trimesh`, `embreex` (`Pillow` for `rend.py`).

## Run
```
set GTA6_LEVELS_RPF=C:\...\levels.rpf
set RAV4_DLC_RPF=C:\...\rav4sport\dlc.rpf
python extract.py      # the Allander's hi / mid / lo pages (offsets in data/chunks.json) and the RAV4 hi model
python run.py          # work\out\car\*.bin, about 2 minutes
python make_pack.py    # work\pack\cars\VIda-RAV4\ and VIda-RAV4-1.0.zip (9 pages, 156 collapsed tuning parts)
```
With the R34: merge both `patches.txt` into one folder (different hosts, no shared lines).

## Files
| file | |
|---|---|
| `extract.py` | the Allander's three resources from `levels.rpf`, the RAV4 model from the mod's `dlc.rpf` |
| `build.py` | the RAV4 on the Allander (wheel centres, 12 cm body shift), split into paint, doors, hood, trim, glass, lamps, lenses, emblems |
| `cull.py` | rays from 64 directions: drops faces nobody sees (also with doors, hood, tailgate open), turns round faces seen only from behind, doubles faces seen from both sides |
| `lod_build.py` | each Allander draw (hi, both mid sets, lo) packed with the packer; stock engine bay, suspension and wheels kept |
| `interior.py` | RAV4 dash, seats, steering wheel, door cards, headliner in the Allander's interior draws |
| `skelpatch.py` | plate and exhaust bones moved: bone record, default and inverse-bind matrices, and the world-position copies |
| `make_pack.py` | the pack as the R34's: manifest, readme, car\, car\mods\, zip |
| `mci/` | readers from miami-car-importer (MIT) |

## Notes for the guide
- The Allander's skeleton keeps a second world-position copy of some bones (plates, lights) outside the record,
  default and inverse-bind arrays; the plate only moves when that copy is rewritten too (`skelpatch.py`).
- Moving the lamp bones moved the lamp geometry in game, so the RAV4 keeps the Allander's light bones.
- Trim in the stock draws can come out in the car's secondary colour (the Allander's brown cladding): still open.
