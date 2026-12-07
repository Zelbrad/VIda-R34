# GTA 6 Vehicle Modding Guide (GTA 5 car mods → GTA 6, and cars built for GTA 6)

> **What this is:** the file formats and working methods found while putting a GTA 5 car mod (Nissan Skyline GT-R R34) into GTA 6 in place of the `'90 Elegy`, and a second car on the Truffade Thrax. Most of it holds for any car built for GTA 6, ported or made from scratch. Free for anyone to use, copy and improve.
>
> **Game data:** GTA 6 Xbox v1.0.2.1, run on PC through the VIda emulator. Offsets below are for that version's `levels.rpf`; another version moves them: find them again with §3.1 and §10.10.
>
> **Known open issue:** doors, hood and trunk do not open and the steering wheel does not turn on the ported car yet.
>
> Paths are written relative to your own work folder, `<work>\`.

---

## 1. Setup and Ground Rules

### What you need
| Component | Notes |
|---|---|
| GTA 6 game data | `levels.rpf` from your own copy: **read it, never write it** |
| An emulator build that swaps archive data at load time | VIda (LARP edition) car builds: `LARP_RPF_PATCH`, see §2 |
| Runtime patch manifest | `<work>\patches.txt` (§2) |
| Host car pages, extracted once from `levels.rpf` | `<work>\elegy\elegy_{hi,mid,lo}_{cpu0,cpu1,gpu0}.bin` |
| In-game spawner | Menyoo DX12 (F7), spawn `elegy` |
| Python 3 | `numpy`, `fast-simplification`, `zopfli` |
| OpenRAGE v0.8.0 *(optional)* | Read-only GTA 6 RPF9 / model / texture / XML explorer (`openrage-gui`, `openrage` CLI; see §11) |

### Ground rules
1. **Never modify `levels.rpf` on disk.** Every change goes through the runtime manifest (§2), which swaps data in RAM as the game streams it.
2. **Iterating on a car is pure Python + restarting the game.** The emulator does not need rebuilding.
3. **No UTF-8 BOMs** in the `.txt`/`.py` files the tools read.
4. **Windows PowerShell 5.1:** write multi-line Python to a `.py` file and run `py -3 <script.py>` (avoids redirection/chaining bugs).
5. **Wheels:** keep the host car's own GTA 6 rims and tyres unless you port rims (wheels live in a shared archive outside the car's `gpu0`, so collapsing the car's VBs keeps the native rotating wheels and brakes).

---

## 2. How the Runtime Archive Override Works

The emulator reads a manifest file named by an environment variable (`LARP_RPF_PATCH` in VIda LARP car builds). Every non-comment line:

```text
# Tab-separated: <archive_suffix_lower>\t<0x_hex_file_offset>\t<exact_decompressed_dst_size>\t<path_to_raw_uncompressed_bin>
levels.rpf	0x1139f706c0	8650752	<work>\elegy\elegy_hi_gpu0_r34.bin
levels.rpf	0x113a3f2be0	8781824	<work>\elegy\elegy_mid_gpu0_r34.bin
levels.rpf	0x1139c38270	196608	<work>\elegy\elegy_lo_gpu0_r34.bin
```

- **How it fires:** in the emulator's DirectStorage read path, when the game reads `(archive, offset, dst_size)` listed in the manifest, the emulator skips the zlib decompression and fills the destination with the **raw uncompressed file**.
- **No entry limit, no cost:** entries are matched by `(offset, dst_size)` and files are read only when the game streams that chunk. 250+ entries cost nothing measurable.
- **Exact size:** the replacement file MUST be byte-for-byte the decompressed size of the original stream at that offset.
- **Relative paths:** a path that is not absolute is taken from the manifest's own folder (VIda LARP 1.3+). So a car can ship as a folder that works wherever it is unpacked.
- **Every car of the model changes:** the game streams one copy of the host's pages for all its instances, so every '90 Elegy (street traffic, parked, spawned) becomes your car.

### 2.1 Shipping a car: the car pack

A car pack is a folder with the manifest and the replacement files, paths relative to the folder:

```text
cars\VIda-R34\
  patches.txt          # the manifest: header comments + one line per replaced chunk
  README.txt           # what it is, credits
  car\elegy_hi_gpu0_r34.bin, elegy_mid_gpu0_r34.bin, elegy_lo_gpu0_r34.bin     # the meshes, 3 LODs
  car\elegy_hi_cpu0_r34.bin, elegy_mid_cpu0_r34.bin, elegy_lo_cpu0_r34.bin     # the skeletons (lo cpu0 = the ROOT skeleton, §10.3)
  car\mods\*.bin       # the host's tuning-part chunks and gpu1 pages, collapsed (§3.3): 242 on the Elegy
```

```text
levels.rpf	0x1139f706c0	8650752	car\elegy_hi_gpu0_r34.bin
```

- In VIda (LARP edition 1.3+) the player turns a pack on in `options.ini`: `car = cars\VIda-R34` (the folder, or its `patches.txt`; relative to the VIda folder or a full path), `car = off` to turn it off. The launcher sets `LARP_RPF_PATCH` from it.
- The launcher takes one pack (one `car` line). Several cars at once: merge their manifests into one (each car on a different host, so no two lines replace the same chunk).
- Size: the R34 pack is 248 files, 29 MB, 10 MB zipped (the collapsed chunks are mostly zeros).
- `tools/make_r34_pack.py` builds the folder, the relative manifest and the zip from the packer's output.
- The pack holds the host's data with your changes: credit the original authors of everything in it (the GTA 5 mod, its source model) and say the player needs their own copy of the game.

---

## 3. GTA 6 RAGE9 Geometry Binary Format (100% Verified Live)

### 3.1 Locating Any Host Vehicle in `levels.rpf`
You can either scan `levels.rpf` directly for zlib streams (below) or browse/extract RPF9 entries read-only with **OpenRAGE v0.8.0** (§11).

Every GTA 6 vehicle in `levels.rpf` consists of zlib-compressed chunks (`\x78[\x01\x5e\x9c\xda]`) arranged in clusters:
- `<car>_hi`: `cpu0` + `cpu1` + **`gpu0`** (main high-detail meshes, 5–10 MB) + **optional `gpu1`** (tiny 20–60 KB second GPU page!)
- `<car>_mid`: `cpu0` + `cpu1` + **`gpu0`** (contains BOTH LOD1 mid-close AND LOD2 mid-far VBs!) + **optional `gpu1`**
- `<car>` / `<car>_lo`: `cpu0` + `cpu1` + **`gpu0`** (far-distance LOD3, ~150–250 KB, usually 3 VBs: body, glass, lights)
- `<car>_*` tuning mod parts (spoilers, widearch fenders, diffusers, exhausts, hoods, skirts, roof scoops, splitters, etc.): each has `lo`/`hi`/`mid` CPU + GPU chunks nearby in `levels.rpf`.

> **CRITICAL GOTCHA #1 — Second GPU Pages (`gpu1`) & Mod Pages That Don't Start With `42 40 00 00`:**
> On `'90 Elegy`, BOTH `elegy_hi` (`0x113a372b90`, `45,120` B) and `elegy_mid` (`0x113a7e1690`, `36,032` B) have a **second GPU page (`gpu1`)** whose first bytes are a Meshlet IB (`08 00 00 c0` / `04 00 02 c0`), with `42 40 00 00` VBs located deeper inside the chunk (e.g., Elegy's `fuel_cap` VB at `+0x9980`!).
> **Rule:** When scanning `levels.rpf` for GPU chunks to collapse, **ALWAYS check `out.find(b"\x42\x40\x00\x00") != -1`** (NOT `out[:4] == b"\x42\x40\x00\x00"`!), and collapse EVERY `<car>` / `<car>_*` GPU chunk except the 3 main `gpu0` pages you are repacking!

### 3.2 Vertex Buffer (`42 40 00 00`) Header & Slot Layout
Every RAGE9 vehicle VB starts at a 16-byte aligned offset inside `gpu0`/`gpu1` with magic `42 40 00 00` (`u32[0] = 0x00004042`).

- **`u32[0..18]` (offset `+0x00..+0x48`):** Stream slot descriptors. For each non-zero `x = hdr[slot_idx]`:
  - `tag = x & 0xff`
  - `byte_offset = (x >> 8) * 2` (relative to VB start)
  - Sort active slots by `byte_offset`. Slot `0` is always at `0x80` (8 B/vert positions), so:
    ```python
    nv = (slots[1].byte_offset - 0x80) // 8
    stride[k] = (slots[k+1].byte_offset - slots[k].byte_offset) // nv  # last slot: 8 if idx==17 else 4
    ```
- **Quantization AABB header (`+0x60..+0x7c`):**
  ```python
  bx, by, bz, swizzle, sx, sy, sz = struct.unpack_from("<3fI3f", gpu, vb_off + 0x60)
  ```
  - **ALWAYS set `swizzle = 2`** when writing repacked VBs (X = 24-bit `q0`, Y = 24-bit `q1`, Z = 16-bit `q2`).
  - When **decoding** original GTA 6 VBs, respect `swizzle`:
    - `swizzle == 0`: `(x, y, z) = (c, b, a)`
    - `swizzle == 1`: `(x, y, z) = (b, c, a)`
    - `swizzle == 2`: `(x, y, z) = (a, b, c)`
    where `a = bx + q0*sx`, `b = by + q1*sy`, `c = bz + q2*sz`.

#### Exact Slot Semantics
| Slot | Tag | Bytes/Vert | Meaning & Exact Encoding |
|---:|---|---:|---|
| **0** | `0x42` | 8 | **`quant24` Positions** at `+0x80`: `q0 = round((x-bx)/sx)` (24b), `q1 = round((y-by)/sy)` (24b), `q2 = round((z-bz)/sz)` (16b). Pack: `pw0 = (q0 << 8) | (q1 & 0xff)`, `pw1 = (q2 << 16) | ((q1 >> 8) & 0xffff)`. Decode: `q0 = (pw0 >> 8) & 0xffffff`, `q1 = ((pw1 & 0xffff) << 8) | (pw0 & 0xff)`, `q2 = (pw1 >> 16) & 0xffff`. **100% bit-exact round-trip.** |
| **2** | `0x21` | 4 | **`oct10u` Outward Vertex Normals**: `l1 = |nx|+|ny|+|nz|`; `(ox,oy,oz) = (nx,ny,nz)/l1`; if `oz < 0`: `ox, oy = (1-|oy|)*sign(ox), (1-|ox|)*sign(oy)`; `ux = clamp(round((ox*0.5+0.5)*1023), 0, 1023)`, `uy = clamp(round((oy*0.5+0.5)*1023), 0, 1023)`; word = `ux | (uy << 10) | 0x80000000`. |
| **11** | `0x27` | 4 | **Per-vertex tangent**: unsigned 10-10-10 (`x = (w & 0x3ff)/1023*2-1`, then bits 10-19, 20-29), **perpendicular to the vertex normal** (399/400 stock vertices); top 2 bits = handedness (outer vs inner glass). **Never one constant for all vertices**: that bends the normal map and gives view-dependent shine (rubber, black plastic, chrome). The packer computes it per vertex (v5b). |
| **6** | `0x26` | 4 | **Blend Weights** (present on multi-bone VBs like `0x000000`). Fill with `ff 00 00 00` (weight 1.0 on bone 0). |
| **8** | `0x00`/`0x4a` | 1, 2, or 8 | **Global Skeleton Bone Index** (NOT a local palette — indexes the vehicle's full global skeleton!). Format by stride: `1B` = `u8`, `2B` = `<H`, `8B` = `[u16 bone0, 0, 0, 0]`. |
| **1** | `0x26` | 4 | **`[R, G, B, material_palette_id]`**. Byte 3 (`mat_id`) selects the PBR material from the car's material palette (paint, black plastic, rubber, gunmetal gray, chrome, interior vinyl/leather, glass, taillight!). |
| **12** | `0x26` | 4 | **Surface/Gloss/Face Flags**. On glass: `ffff0001` = outer face, `ffff0000` = inner face. On paint: `2280803f` = clean glossy clearcoat. |
| **13** | `0x26` | 4 | **Emissive / Glass Mask / Decal Channel**. Present on glass, lights, and some LOD2/LO VBs. |
| **3, 4, 14, 15** | `0x28` or `0x42` | 4 or 8 | **UV Channels**. On `GLASS` and `LO` VBs, `slot[3]` is `8B` (`2 × float32`). Always verify `len(val) == stride`! |
| **17** | `0x42` | 8 | **Vehicle Skinning & Deformation-Cage Stream (`4 × u16`: `u0, u1, u2, u3`, decoded 2026-12-05, v5e!).** Bit 15 of `u0` selects mode: **(a) `u0 = 0x8000 | (bone_id & 0x7fff)`** = rigid bone transform with vehicle-space rest position `u1, u2, u3 = round((xyz * 0.125 + 0.5) * 65535.0)` (`[-4m, +4m]`, verified `max_lin_err = 0.00001` across 165/165 stock rigid-bone entries); **(b) `u0 & 0x8000 == 0`** = soft-body deformation cell ID + cell-local trilinear coords. **NEVER zero slot 17 on packed draws** (zeroing sets `u0 = 0` = static chassis cell 0 and freezes ALL doors, hood, trunk, steering wheel, and windows!). Zero slot 17 ONLY when collapsing unused VBs. |

### 3.3 Collapsing Unused VBs Safely
To hide any original host-car VB without touching `cpu0` or shader bindings:
```python
struct.pack_into("<3fI3f", gpu, vb_off + 0x60, 0.0, 0.0, 0.0, 2, 1e-6, 1e-6, 1e-6)
gpu[vb_off + 0x80 : vb_off + 0x80 + nv * 8] = bytes(nv * 8)
# Also zero slot 17 (damage deltas) if present!
```
All triangles collapse to degenerate point `(0, 0, 0)` and are discarded by the rasterizer at zero cost.

### 3.4 Meshlet Index Buffer (IB) Format
Every vehicle VB pairs with a Meshlet IB in `gpu0` (locate pairs by scanning `cpu0 + cpu1` for `0x6xxxxxxx` GPU pointers and matching `vb.nv == max(ib.vertex_indices) + 1`, or `max_vi < nv <= max_vi + 64`).

```text
+0x00: w0     = (hi_bits << 17) | nm_cap   # nm_cap = w0 & 0x1ffff (number of meshlets)
+0x04: nt_cap = u32                        # max packed triangles
+0x08: vi_cap = u32                        # max u16 local->global vertex indices
+0x0c: meshlet_headers[nm_cap]             # 16 bytes each (4 x u32)
       packed_tris[nt_cap]                 #  4 bytes each (u32)
       vertex_indices[vi_cap]              #  2 bytes each (u16)
```

For each active meshlet `mid` (`nv_m <= 128`, `nt_m <= 128`, starting at `cur_vi`, `cur_t`):
```python
m0 = ((nv_m - 1) & 0x7f) | (((nt_m - 1) & 0x7f) << 7) | (((cur_vi >> 16) & 1) << 14) | (((cur_t >> 16) & 1) << 15) | (0x4900 << 16)
m1 = (cur_vi & 0xffff) | ((cur_t & 0xffff) << 16)
m2 = 0x00800800   # bounding center XY (neutral)
m3 = 0x00000800   # bounding center Z + cone culling DISABLED!
# Packed triangle (local indices i0, i1, i2 in 0..nv_m-1):
packed = (i0 & 0x7f) | ((i1 & 0x7f) << 7) | ((i2 & 0x7f) << 14) | ((mid & 0x7ff) << 21)
```
For unused trailing meshlets (`len(meshlets)..nm_cap-1`): write `(0x3c00 << 16, min(cur_t, nt_cap-1) << 16, 0x00800800, 0x00000800)` and zero unused `packed_tris` / `vertex_indices`.

> **CRITICAL:** Always validate every packed IB offline before testing in-game: assert `len(verts) <= nv_cap`, `len(meshlets) <= nm_cap`, `tot_t <= nt_cap`, `tot_vi <= vi_cap`, and decode every single `packed_tri` back to verify `mid < nm_cap`, `bvi + loc < vi_cap`, and `gv < nv_cap`.

---

## 4. Complete Reference Map: GTA 6 `'90 Elegy` (`elegy`) Host Vehicle

You can port **any 2-door coupe / sports car** (Skyline, Supra, RX-7, Silvia, NSX, M3, Porsche 911, etc.) directly onto `'90 Elegy` immediately using these already-verified tables — **zero reverse-engineering needed!** (For a 4-door sedan/SUV/truck, run the same inspection on that host car's `cpu0`/`gpu0`.)

### 4.1 `levels.rpf` Offsets & Sizes for `'90 Elegy`
| Chunk | `levels.rpf` Offset | Decompressed Size (`dst_size`) | Role |
|---|---:|---:|---|
| `elegy_hi` `gpu0` | `0x1139f706c0` | `8,650,752` B | Close-up HQ meshes (all 7 active VBs) |
| `elegy_hi` `gpu1` | `0x113a372b90` | `45,120` B | **COLLAPSE!** Contains Elegy's `fuel_cap` + plate light |
| `elegy_mid` `gpu0` | `0x113a3f2be0` | `8,781,824` B | Medium-distance LOD1 + LOD2 (14 active VBs) |
| `elegy_mid` `gpu1` | `0x113a7e1690` | `36,032` B | **COLLAPSE!** Contains MID `fuel_cap` + tiny trim |
| `elegy_lo` `gpu0` | `0x1139c38270` | `196,608` B | Far-distance LOD3 (body + glass + taillights) |
| All 71 `elegy_*` tuning mods (`0x1139c40000..0x113ab90000`) | 240 chunks | various | **COLLAPSE ALL!** Eliminates stray spoilers, widearch panels, diffusers, exhausts, roof scoops, skirts |

### 4.2 `'90 Elegy` VB ↔ IB Architecture (Simultaneous Passes vs Sub-LODs!)

> **CRITICAL GOTCHA #2 — NEVER Double-Pack Simultaneous Passes!**
> In `elegy_hi`, `0x340880` (Paint) and `0x4ddc90` (Exterior Black/Gray Trim) **draw simultaneously**. Putting a copy of the painted body into `0x4ddc90` causes massive white/gray camo Z-fighting across every panel! Each VB MUST hold **disjoint triangles** (zero overlap).

#### `elegy_hi` (`elegy_hi_gpu0.bin`, 33 total VBs — collapse all 33, pack these 7):
| Role | VB Offset | IB Offset | Max Verts | Max Tris | Max Meshlets | Max VI | `slot[8]` Stride |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Primary Glossy Paint** (body, doors, hood, trunk, wing) | `0x340880` | `0x70ef50` | `18,618` | `26,856` | `213` | `22,184` | `2B` (`u16`) |
| **Exterior Matte Black Plastic / Rubber / Gunmetal Gray** | `0x4ddc90` | `0x77f180` | `11,917` | `11,805` | `101` | `12,322` | `2B` (`u16`) |
| **Chrome (HL bowls, badges, exhaust) + Black Underbody** | `0x000000` | `0x5f4c10` | `56,832` | `53,062` | `474` | `58,578` | `8B` (`4×u16`) |
| **Full Cabin Interior + Turning Steering Wheel** | `0x423d60` | `0x734f50` | `15,541` | `17,123` | `143` | `16,829` | `1B` (`u8`) |
| **Double-Sided Cabin Windows + Clear Headlight Lenses** | `0x74e880` | `0x8223c0` | `1,762` | `1,954` | `16` | `1,818` | `2B` (`u16`) |
| **Emissive Headlight, Fog, Reverse & Taillight Bulbs** | `0x6e00b0` | `0x8109d0` | `3,556` | `3,402` | `30` | `3,654` | `2B` (`u16`) |
| **Red Translucent Outer Taillight Lenses** (5 mm out from the bulb along the lamp's normals, §10.3) | `0x767840` | `0x8251b0` | `1,786` | `1,800` | `16` | `1,856` | `2B` (`u16`) |

> **CRITICAL GOTCHA #3 — Doors only swing in the stock DOOR draws (found 2026-12-05, v5):**
> A draw only animates the bones its stock model uses. The stock paint VB `0x340880` has the hood `0x0B` and boot `0x17`, but **no door bones**,
> so door panels packed there stay shut in game. The stock Elegy draws its doors separately (draw `k` = VB pointer at cpu `0x59338 + k*0xa0`, IB pointer at `0x4fd28 + k*0x60`):
> | LOD | Door outer panels (paint, bones `0x43`/`0x4E`, `slot[8]` 1B) | Door trim + mirrors (bones `0x43`/`0x4E`, `slot[8]` 8B, has `slot[6]`) | Door cards (bones **`0x44`/`0x4F`**, 1B) |
> |---|---|---|---|
> | HI | `0x6afa20` -> `0x7e4570` (4,044v / 5,775t / 46m) | `0x56f4a0` -> `0x7c1f80` (9,109v / 8,452t) | `0x67bc40` -> `0x7fbdf0` (4,333v / 4,913t) |
> | MID-1 | `0x652010` -> `0x7fa690` | `0x555b20` -> `0x7f3e10` | `0x69f350` -> `0x81bea0` |
> | MID-2 | `0x7a5ac0` -> `0x84f030` (7 meshlets: use the GTA 5 car's LOD1 doors) | `0x727720` -> `0x842fd0` (`slot[8]` 2B) | `0x77d9e0` -> `0x84c660` |
> Seats have their own draws too (HI `0x647430` -> `0x809e40`, bones `0x9c`/`0x9f` left, `0xa2`/`0xa5` right). `pack_fit()` in the packer shrinks a budget until a draw's caps hold.

#### `elegy_mid` (`elegy_mid_gpu0.bin`, 54 total VBs — collapse all 54, pack 7 LOD1 + 7 LOD2):
| Role | LOD1 VB → IB (`nv` / `nt`) | LOD2 VB → IB (`nv` / `nt`) |
|---|---|---|
| **Primary Paint** | `0x3a48b0` → `0x6e3610` (`15,143v` / `18,752t`) | `0x5dd840` → `0x800db0` (`4,549v` / `4,031t`) |
| **Exterior Black / Gray Trim** | `0x4da140` → `0x78b4a0` (`10,124v` / `8,381t`) | `0x619850` → `0x811ff0` (`4,282v` / `2,884t`) |
| **Chrome + Underbody** | `0x000000` → `0x59c070` (`47,271v` / `41,196t`) | `0x2b47b0` → `0x73b080` (`15,362v` / `10,586t`) |
| **Interior + Steering Wheel** | `0x45d6d0` → `0x75fa80` (`10,417v` / `9,537t`) | `0x67b090` → `0x828210` (`2,793v` / `1,941t`) |
| **Glass + HL Cover Lenses** | `0x74d7c0` → `0x833970` (`1,281v` / `1,462t`) | `0x7ed3f0` → `0x85e2f0` (`466v` / `405t`) |
| **Emissive Light Bulbs** | `0x713590` → `0x835b80` (`1,522v` / `1,318t`) | `0x7d15a0` → `0x85cd80` (`563v` / `393t`) |
| **Red Taillight Lenses** | `0x76eb00` → `0x849730` (`1,130v` / `936t`) | `0x7dfb50` → `0x85ed50` (`512v` / `372t`) |

#### `elegy_lo` (`elegy_lo_gpu0.bin`, 3 total VBs — pack all 3!):
| Role | VB → IB | Max Verts / Tris / Meshlets | Notes |
|---|---|---:|---|
| **Far Body + Dark Grille** | `0x000000` → `0x027330` | `2,766v` / `2,016t` / `22m` | `slot[3]` is **`8B`**! Use `ATTR_LO_PAINT` (`0x00`) + `ATTR_LO_DARK` (`0x23`) |
| **Far Tinted Windows** | `0x02aa20` → `0x02cb20` | `104v` / `72t` / `1m` | Prevents body-colored windshields from 80m+ away! |
| **Far Red Taillights** | `0x02c230` → `0x02cd30` | `40v` / `16t` / `1m` | Build clean red quads (e.g. 2–4 quads = 4–8 tris) right at taillight positions |

### 4.3 `'90 Elegy` Global Skeleton Bone IDs & Physical Dimensions
- **Wheelbase:** Front axle `Y = +1.314 m`, Rear axle `Y = -1.328 m` → **wheelbase = `2.642 m`**, midpoint `Y = -0.007 m`.
- **Track / Width:** Outer fender width ~`1.86–1.93 m` (`X = ±0.93 m`).
- **Door front hinge:** `Y = +0.730 m`; **Hood hinge:** `Y = +0.740 m`; **Steering wheel center:** `X = -0.37 m, Y = +0.30 m, Z = +0.47 m` (LHD).

| Part | Elegy Bone ID | Notes |
|---|---:|---|
| Chassis / bodyshell / bumpers / skirts | `0x0006` | Static body root |
| Hood (`bonnet`) | `0x000B` | Opens upward from `Y ≈ +0.74` |
| Trunk (`boot`) + trunk-mounted rear wing | `0x0017` | Opens upward; bind wing to `0x0017` so wing lifts with trunk! |
| Driver Door (`door_dside_f`) + left mirror/handle/door card | `0x0043` | Swings open from `Y ≈ +0.73`; fits `1B` interior VB too! |
| Passenger Door (`door_pside_f`) + right mirror/handle/door card | `0x004E` | Swings open from `Y ≈ +0.73`; fits `1B` interior VB too! |
| Driver Door Window (`window_lf`) | `0x004C` | Swings open with left door & rolls down! |
| Passenger Door Window (`window_rf`) | `0x0057` | Swings open with right door & rolls down! |
| Rear Left / Right Quarter Glass (`window_lr` / `window_rr`) | `0x014C` / `0x014D` | Fixed quarter windows |
| Front Windshield / Rear Window (`windscreen` / `windscreen_r`) | `0x014E` / `0x014F` | Shatterable windscreens |
| Cabin Interior Root | `0x008B` | Use inside `0x423d60` / `0x45d6d0` / `0x67b090` |
| **Steering Wheel (`steeringwheel`)** | **`0x00AB`** | **Rotates left/right when Jason steers!** |
| Headlights (Outer Low-Beam L/R, Inner High-Beam L/R) | `0x007B` / `0x0082`, `0x0079` / `0x0080` | Emissive bulb VB (`0x6e00b0`) |
| Taillights Emissive Bulbs (Outer L/R, Inner L/R) | `0x0140` / `0x0146`, `0x0142` / `0x0144` | Emissive bulb VB (`0x6e00b0`); **`0x140`/`0x146` light on both running + brake** (`0x142`/`0x144` stay dark on brake — bind all 4 circles to `0x140`/`0x146` so all 4 light up together!) |
| Taillight Outer Red Lenses (Outer L/R, Inner L/R) | `0x0141` / `0x0147`, `0x0143` / `0x0145` | Translucent red Fresnel lens VB (`0x767840`); bind all 4 lenses to `0x141`/`0x147` and run **per-circle radial projection** in `stock_lamp_transfer` |
| Reverse Light (White, L) & Rear Fog (Red, R) | `0x002E` / `0x002F`, `0x0025` / `0x0026` | `0x002E`/`0x002F` = `reversinglight_l` (white); `0x0025`/`0x0026` = `foglight_rr` (red fog). Bind **both** L+R reverse lamps to `0x002E` (bulb) + `0x002F` (clear lens) for dual white reverse lights! |
| **Skeleton `cpu0` Patching (`crSkeletonData`)** | HI `0x1139f54010` (`393,216 B`), MID `0x113a3d4010` (`458,752 B`) | `m_Bones=0x110` (`358×0x50`, `+0x10` local trans, `+0x44` next_sib, `+0x46` parent), `m_DefaultTransforms=0x70f0` (`Mat34V`), `m_InverseBindMatrices=0xca70` (`Mat34V`, preserve W col!), `m_ParentIndices=0x2a730` (HI) / `0x2f250` (MID). Move `0x140/0x142/0x144/0x146` + `_glass` children so real-time taillight coronas sit dead center in the new car's lamps! |

### 4.4 Verified `'90 Elegy` PBR Material Attribute Recipes (Copy-Paste Ready!)
Each dict maps `{slot_idx: bytes.fromhex(...)}` (verified across HI, MID-1, MID-2, LO):

| Material | Target VB(s) | `slot[1]` (`mat_id` = byte 3) | Key UV/Surface Slots (`11, 12, 13, 3, 4, 14, 15`) |
|---|---|---|---|
| **Glossy Primary Car Paint** | `0x340880`, `0x3a48b0`, `0x5dd840` | `fefefe00` (`0x00`) | `11:00002020`, `12:2280803f`, `3:5500b61f`, `4:5500b61f`, `14:0400fb1f`, `15:0100ff1f` |
| **Matte Black Exterior Plastic** (grilles, front lip, diffuser, vents, wipers) | `0x4ddc90`, `0x4da140`, `0x619850` | `00000009` (`0x09`) | (v5b, stock grille sample) `11:00fa93fb`, `12:7180803f`, `13:ffffffff`, `3:2600e41f`, `4:5f02af1b`, `14:0400fb1f`, `15:0100ff1f` |
| **Matte Black Window Rubber Seal** | `0x4ddc90`, `0x4da140`, `0x619850` | `0000000c` (`0x0c`) | (v5b, stock window rubber sample) `11:d641f1f0`, `12:4180ff96`, `13:ffffffff`, `3:fa07740f`, `4:6a14e306`, `14:0400fb1f`, `15:0100ff1f` |
| **Gunmetal Gray** (air inlets, intercooler) | `0x4ddc90`, `0x4da140`, `0x619850` | `0000001e` (`0x1e`) | `11:33ae41f3`, `12:4e80803f`, `13:ffffffff`, `3:b806980f`, `4:6301bd1f`, `14:0300fb1f`, `15:0100ff1f` |
| **Bright Chrome / Silver** (headlight bowls, badges, exhaust tips) | `0x000000`, `0x2b47b0` | `0000001f` (`0x1f`) | `11:00002020`, `12:4680803f`, `3:0700df1f`, `4:400a971f`, `14:0400fb1f`, `15:0100ff1f` |
| **Matte Black Underbody** | `0x000000`, `0x2b47b0` | `0d08ea09` (`0x09`) | `11:ff1318e0`, `12:6280803f`, `3:c11e780f`, `4:7a007c1f`, `14:0400fb1f`, `15:0100ff1f` |
| **Dark Charcoal Interior Vinyl** (dash, console, door cards) | `0x423d60`, `0x45d6d0`, `0x67b090` | `0000052d` (`0x2d`) | `11:f25b86dd`, `12:0080803f`, `13:ffffffff`, `3:41088e1c`, `4:06f1870e`, `14:0400fb1f`, `15:0100ff1f` |
| **Dark Charcoal Leather** (seats, steering wheel) | `0x423d60`, `0x45d6d0`, `0x67b090` | `00001f2c` (`0x2c`) | `11:f7a376e0`, `12:0080803f`, `13:ffffffff`, `3:ca197b03`, `4:ebf0920e`, `14:0400fb1f`, `15:0100ff1f` |
| **Clear Windshield Glass (Outer / Inner)** | `0x74e880`, `0x74d7c0`, `0x7ed3f0` | `5d0dffff` (`0xff`) | `11:ffe9c02e` (in:`ffe9c0ee`), `12:ffff0001` (in:`ffff0000`), `13:35feff00`, **`3:a5a3023f603d173e`** (`8B`!), `4:ba0eeb09`, `14:6d0b9a13`, `15:0008a903` |
| **Clear Side / HL Cover Glass (Outer / Inner)** | `0x74e880`, `0x74d7c0`, `0x7ed3f0` | `65b3ffff` (`0xff`) | `11:ff010020` (in:`ff0100e0`), `12:ffff0001` (in:`ffff0000`), `13:36000001`, **`3:a28af53ed048063e`** (`8B`!), `4:4012210e`, `14:f50fd018`, `15:e2065b0d` |
| **Emissive Headlight / Fog / Reverse Bulb** | `0x6e00b0`, `0x713590`, `0x7d15a0` | `00000017` (`0x17`) | `11:e8f9afdf`, `12:0080803f`, `13:ffff0002`, `3:6406b40b`, `4:aa00671f`, `14:0400fb1f`, `15:00100020` |
| **Emissive Taillight / Brake Bulb** | `0x6e00b0`, `0x713590`, `0x7d15a0` | `00000017` (`0x17`) | **Do NOT use `0x0b` (unlit reflector) or one arbitrary UV**; v5f/v5i filters stock `0x6e00b0` to `only_mat=0x17` and copies the brightest filament center onto every vertex of the lamp disc (`stock_lamp_transfer`) |
| **Red Translucent Taillight Outer Lens** | `0x767840`, `0x76eb00`, `0x7dfb50`, `LO 0x02c230` | `3fff05ff` (`0xff`) | `11:ff0308e0`, `12:0e00006d`, `13:6d008000`, `3:ec03ff13`, `4:9921651d`, `14:63f7991d`, `15:0100ff1f` (fallback only; v5i projects **each individual circle** onto stock `0x141`/`0x147` concentric Fresnel lens attributes) |
| **LO Far Paint / LO Dark Grille / LO Glass** | `LO 0x000000`, `LO 0x02aa20` | `fefefe00` / `00000023` / `687dffff` | See `ATTR_LO_PAINT`, `ATTR_LO_DARK`, `ATTR_LO_GLASS` in `pack_r34_into_elegy.py` (`slot[3]` is **`8B`**!) |

---

## 5. Unpacking & Parsing Any GTA 5 `.yft` Vehicle Mod (Pure Python)

### 5.1 Unpacking `.yft` from a GTA 5 Mod Archive
1. Extract the `.rar`/`.zip` (use `tar -xf` or `7z`).
2. If the mod ships inside `dlc.rpf` (nested `RPF7` archive), extract `<car>_hi.yft` and `<car>.yft` from the inner `vehicles.rpf` (Note: `RPF7` uses AES-256 ECB / NG encryption on vanilla files, **but add-on `dlc.rpf` mods are almost always unencrypted `OPEN` (`enc == 0x4E45504F`)!**).
3. Decompress each **RSC7** `.yft` file into raw `.sys.bin` (`gfx` is 0 bytes for `.yft`!):
   ```python
   import struct, zlib
   raw = Path("mycar_hi.yft").read_bytes()
   assert raw[:4] == b"RSC7"
   ver, sys_flags, gfx_flags = struct.unpack_from("<3I", raw, 4)
   # Standard RSC7 page-size formula:
   def rsc7_size(flags):
       base = 0x2000 << (flags & 0xf)
       return ((((flags>>4)&1)*16 + ((flags>>5)&3)*8 + ((flags>>7)&15)*4 +
                ((flags>>11)&63)*2 + ((flags>>17)&127) + ((flags>>24)&15)*0.5) * base)
   data = zlib.decompress(raw[16:], -15)  # Raw deflate (wbits=-15)!
   Path("mycar_hi.yft.sys.bin").write_bytes(data)
   ```

### 5.2 Parsing `fragType` → Drawable → Shaders, Skeleton, Geoms & Exact Per-Vertex Bones
All internal pointers in `.sys.bin` have top nibble `5` (`(v >> 28) == 5`, offset = `v & 0x0fffffff`):
- `drw = p5(0x30)` (`fragDrawable`)
- **Shader Group:** `sg = p5(drw + 0x10)`; shader list `(sh_ptr, sh_cnt)` at `sg + 0x10`; each shader `so = p5(sh_off + si*8)` contains its JOAAT shader name hash among `u32[0..8]` (`vehicle_paint1..7`, `vehicle_vehglass`, `vehicle_vehglass_inner`, `vehicle_lightsemissive`, `vehicle_mesh`, `vehicle_badges`, `vehicle_interior`, `vehicle_interior2`, `vehicle_dash_emissive`, `vehicle_decal`, `vehicle_licenseplate`, etc.).
- **Skeleton:** `skel = p5(drw + 0x18)`; `bones_ptr = p5(skel + 0x20)`; `bone_cnt = u16(skel + 0x5E)`; for each bone `bi`: name string ptr at `bones_ptr + bi*0x50 + 0x38`.
- **LODs (`lod_idx = 0..3`):** `lod = p5(drw + 0x50 + lod_idx*8)`; model list ptr at `lod`; `m_off = p5(ml_ptr)`; geometry list `(g_ptr, g_cnt)` at `m_off + 0x08`; shader index array `sm_off = p5(m_off + 0x20)` (`u16[gi]`).
- **Each `grmGeometryQB` (`go = p5(g_off + gi*8)`):**
  - `vb_off = p5(go + 0x18)`: `stride = u16(vb + 0x08)`, `vd = p5(vb + 0x10)`, `vc = u32(vb + 0x18)`
  - `ib_off = p5(go + 0x38)`: `ic = u32(ib + 0x08)`, `id = p5(ib + 0x10)` (`u16` triangle list!)
  - **Bone palette:** `bi_ptr = p5(go + 0x68)`, `bi_cnt = u16(go + 0x72)` (`u16[]` mapping local bone byte → skeleton bone index!)
  - **Per-vertex layout (common strides `52`, `60`, `68`):**
    - `+0..12`: `pos = <3f`
    - `+12..16`: `w = [u8; 4]` (BlendWeights)
    - `+16..20`: `b = [u8; 4]` (BlendIndices) → **CRITICAL: GTA 5 stores the primary weight in `lane = argmax(w)` (usually byte `+18`, NOT `+16`!)**:
      ```python
      lane = max(range(4), key=lambda k: w[k])
      b_local = buf[off + 16 + lane]
      real_bone = struct.unpack_from("<H", buf, bi_ptr + b_local * 2)[0] if (bi_ptr and b_local < bi_cnt) else b_local
      ```
    - `+20..32`: `normal = <3f`

### 5.3 Five GTA 5 Mod Inspection Checks You MUST Run Before Packing Any New Car
Run a 2-second inspection script on `<newcar>_hi.yft.sys.bin` and `<newcar>.yft.sys.bin` to check:
1. **Unrecognized shader hashes (`sh_*`):** Many GTA 5 mods use custom/enveff shader names for the **entire interior** (seats, dashboard, steering wheel, door cards). Print ALL geoms grouped by `sh_idx` with `(vc, tc, X/Y/Z bbox, top bones)` so **zero interior geometry is ever silently skipped!**
2. **Wheelbase & Scale Alignment:** Measure the new car's `wheel_lf`/`wheel_rf` `Y` and `wheel_lr`/`wheel_rr` `Y` (or wheel-arch centers in `bodyshell`) and compute exact `(X_SCALE, Y_SCALE, Z_SCALE, Y_SHIFT, Z_SHIFT)` so:
   - Front & rear axles match host car (`Elegy`: front `+1.314`, rear `-1.328`, wheelbase `2.642 m`).
   - Outer fender width slightly covers the host car's tires (`Elegy` needs `~1.92 m` outer width so rear tires sit flush, not poking out!).
   - Door front hinge (`door_dside_f` max `Y`) aligns close to Elegy's `+0.730 m`, and steering wheel (`steeringwheel` `X`) matches LHD (`X ≈ -0.36 m`).
3. **Alpha-Cutout Grille Sheets (`vehicle_badges` / `vehicle_mesh`):** Raycast the center of the front upper grille and lower bumper intake. If a `vehicle_badges` or flat overlay geom spans the whole bumper opening (like `g[25]` on the R34), **DROP IT** so it doesn't render as a solid opaque wall — keep only real 3D emblems!
4. **Headlight Reflector Bowls vs Black Trim vs Air Inlets:** Identify which `vehicle_mesh` geom indices sit inside the headlight housings (`Y > front_axle`, `Z ≈ 0.20..0.40`) → assign **bright chrome (`0x1f`)**! Identify front bumper air inlets / intercooler → **gunmetal gray (`0x1e`)**! Identify front lip, upper grille, hood vents, wipers, mirror bases → **matte black (`0x09`)**!
5. **Glass Split:** Inside `vehicle_vehglass`, separate by bone:
   - `bodyshell` rubber window frame/seal → **matte black rubber (`0x0c`)** in exterior trim VB!
   - `headlight_l` / `headlight_r` cover lenses → **clear glass** (`ATTR_GLASS_SIDE_OUT`, bone `0x0006`)!
   - Cabin windows (`windscreen`, `windscreen_r`, `window_lf`, `window_rf`, `window_lr`, `window_rr`) + `vehicle_vehglass_inner` → **ZERO decimation** into glass VB with outer (`ffff0001`) + inner (`ffff0000`) flags and per-window bones!
   - Drop static `hub_*`, `wheel*`, `suspension_*`, and `vehicle_licenseplate` so native GTA 6 wheels/brakes & live Leonida plate show cleanly.

---

## 6. Mesh Fidelity & Crease-Normal Engineering (How to Beat GTA 5 Visuals!)

Follow these four rules inside your packer (all already implemented cleanly in `pack_r34_into_elegy.py`):

1. **Simplify Each Moving Bone Group Independently:** Group paint & trim by `(part_name, target_elegy_bone)` before calling `fast_simplification.simplify`. Never weld doors, hood, or trunk to the chassis, or opening a door will stretch triangles across the car!
2. **Cap Flat Accessories (e.g., Rear Wing) So Body Curves Get Full Poly Budget:** Separate `misc_c` (rear wing) from `boot` (trunk lid) during simplification (both still map to `B_BOOT = 0x0017`) and cap the wing to `~2,000` tris so curved fenders, trunk seams, fuel door, hood, and bumpers get **`24,000+` tris** out of Elegy's `26,856`-tri HI budget!
3. **High-Precision QEM + 35° Crease-Angle Normal Splitting (CRITICAL FOR FIDELITY!):**
   - Use **`agg=2`** for HI paint (`agg=3` for MID-1 paint). Higher `agg` (6+) creates jagged trunk/wheel-arch silhouettes.
   - **NEVER** leave all normals globally smooth-averaged across `0°–180°`! After QEM, run `split_crease_normals(s_pts, s_fcs, crease_deg=35.0)` (connected components of incident faces around each vertex where `dot(fn_a, fn_b) >= cos(35°)`): gentle curves stay silky smooth while every 90° panel seam (trunk lid, fuel door, doors, hood, bumper creases) gets **razor-sharp split normals**.
   - Reserve `v_budget_pre = int(target_verts * 0.88)` before splitting so the split vertex count lands cleanly under `nv_cap` (`18,618` in HI).
4. **Zero Decimation on Cabin Windows:** Never QEM-simplify cabin glass (`windscreen`, `windscreen_r`, `window_lf/rf/lr/rr`) — QEM chews thin curved window edges into jagged sawtooth teeth.

---

## 7. One-Shot Workflow Checklist for a New Car

To port **any new GTA 5 car mod** in a single clean pass:

1. **Unpack the mod:** Extract `<car>_hi.yft` and `<car>.yft` from the mod's `.rar`/`.zip`/`dlc.rpf` → decompress RSC7 (`zlib.decompress(raw[16:], -15)`) to `<work>\<newcar>\unpacked\<car>_hi.yft.sys.bin` and `<car>.yft.sys.bin`.
2. **Run a 1-shot inspection script** on `<newcar>_hi.yft.sys.bin` & `<newcar>.yft.sys.bin` printing:
   - All skeleton bone names + `wheel_lf`/`wheel_lr` Y centers (for exact `Y_SHIFT`/`Y_SCALE`/`X_SCALE` alignment to Elegy's `Y=+1.314/-1.328`).
   - All geometries grouped by `(gi, sh_idx, shader_name, vc, tc, X/Y/Z bbox, top bones)` — explicitly identifying **interior shaders**, **alpha grille sheets to drop**, **headlight chrome reflector geoms**, **air inlet/intercooler geoms**, and **glass geoms**.
3. **Clone `<work>\pack_r34_into_elegy.py` → `<work>\pack_<newcar>_into_elegy.py`** and update only:
   - `R34_HI_SYS` / `R34_BASE_SYS` paths and output filenames (`elegy_*_gpu0_<newcar>.bin`)
   - `X_SCALE`, `Y_SCALE`, `Z_SCALE`, `Y_SHIFT`, `Z_SHIFT`
   - The `gi` / `sh` rules for `INTERIOR_SHADERS`, dropped alpha grille blocker, chrome headlight bowls, gray air inlets, and matte black trim
   - Reuse the already-cached `<work>\elegy\mods_collapsed_v2\` (`242` collapsed Elegy mod + `gpu1` fuel-cap chunks!) automatically!
4. **Run the packer** (`py -3 <work>\pack_<newcar>_into_elegy.py`). Verify:
   - Every VB in `elegy_hi` (7 VBs), `elegy_mid` (14 VBs), and `elegy_lo` (3 VBs) passes meshlet & quant24 round-trip assertions.
   - Every entry in `<work>\patches.txt` exists with exact byte size (`245` entries, `0` errors), including `0x113a372b90` (`elegy_hi_gpu1`) and `0x113a7e1690` (`elegy_mid_gpu1`).
5. **Test live:** start the game through a VIda car build with the manifest variable set, press **`F7`** (Menyoo) → spawn `'90 Elegy` (`elegy`).

---

## 8. Instant Troubleshooting Table (Symptom → Root Cause → 1-Line Fix)

| Visual Symptom In-Game | Exact Root Cause | Exact Fix |
|---|---|---|
| **White/gray camo Z-fighting stripes on paint** | Same body mesh packed into two simultaneous VBs (`0x340880` + `0x4ddc90`, or `0x3a48b0` + `0x4da140`) | Keep VBs strictly disjoint (paint ONLY in `0x340880`, trim ONLY in `0x4ddc90`) |
| **Stray host-car spoiler / widearch / exhaust / fuel cap poking out** | Uncollapsed host-car tuning mod chunk OR second GPU page (`gpu1`) that doesn't start with `42 40 00 00` | Scan `levels.rpf` with `out.find(b"\x42\x40\x00\x00") != -1` and add all `<car>`/`<car>_*` GPU chunks to `patches.txt` |
| **Plastics / window trim / front lip look bright silver** | Used `VB 0x000000` material `0x1f` (bare aluminum/chrome) instead of matte black | Put plastics in `VB 0x4ddc90` with `0x09` (matte black plastic) & `0x0c` (black window rubber); reserve `0x1f` for chrome badges/exhaust/HL bowls |
| **Solid white/silver wall blocking front grille & intercooler** | Alpha-cutout honeycomb grille plane (`vehicle_badges` / flat quad) rendered opaque | Raycast front grille center, drop the flat alpha-overlay `gi`, keep real 3D emblem `gi`s |
| **Headlights look like pitch-black holes** | Headlight reflector bowls put in matte black VB, or headlight cover glass / `0x6e00b0` bulbs missing | Put headlight reflector bowl geoms in `0x000000` chrome (`0x1f`), bulbs in `0x6e00b0` (`0x17`), cover lenses in `0x74e880` clear glass |
| **Windows are opaque black or jagged sawtooth** | Sampled `v=0` frit border UV (`U=58.3`) and/or QEM-decimated cabin windows | Use dead-center clear glass UVs (`a5a3023f603d173e` / `a28af53ed048063e`) + **ZERO decimation** on cabin windows |
| **Interior completely missing (see through cabin to wheels)** | Mod's interior uses unrecognized custom shader hashes (`sh_22..sh_28`) | Inspect ALL `sh_*` geoms by bbox/bones and route them into `0x423d60` / `0x45d6d0` / `0x67b090` (`0x2d`/`0x2c`, steering wheel → `0xAB`) |
| **Far-distance car has body-colored windshield** | Merged `lo3` windows into `LO 0x000000` (paint) and left `LO 0x02aa20` collapsed | Pack `lo` windows into `LO 0x02aa20` (`ATTR_LO_GLASS`) and red quads into `LO 0x02c230` |
| **Blurry / jagged panel seams ("feels low poly")** | Global smooth normal averaging across 90° panel seams + high QEM `agg` | Run `split_crease_normals(..., crease_deg=35.0)` after QEM `agg=2` and cap rear wing tris |
| **Paint looks plasticky / streaky / dull reflections** | Sampled a vertex whose `slot 12` dirt/roughness byte 3 is nonzero (e.g. `0x3f` on lower panels) | Sample `slot 12` from clean hood/roof center where dirt byte 3 is `0x00` (e.g. `1380ff00` on Drafter) |
| **Doors/hood/trunk/steering wheel/windows don't move at all** | `slot 17` zeroed (`u0 = 0` = static chassis deformation cell 0) | Write rigid-bone `slot 17` in `pack_slot()` (`v5e`): `u0 = 0x8000 | (bid & 0x7fff)`, `u1..u3 = round((xyz * 0.125 + 0.5) * 65535.0)` |
| **Panels/rubber flash bright or dark depending on view height** | One constant tangent (slot 11) for every vertex | Per-vertex tangent from the normal (v5b `pack_slot`, slot 11 branch) |
| **Lamp lights up only in tiny specks (disc stays dim)** | Stock `0x6e00b0` lamp bones are ~86% unlit reflector (`mat=0x0b`) and only ~14% glowing filament (`mat=0x17`) | Filter `stock_lamp_transfer(..., only_mat=0x17)` for `0x6e00b0` bulbs so 100% of the lamp disc gets emissive filament attributes (v5f) |
| **Black line around a part made black (hood vent)** | Recoloring whole paint triangles or a convex-hull cap spills past the part's outline | Recolor only the part; hide what shows through it with its own footprint flattened onto the panel |
| **White bar where small text should be** | Alpha-cut decal (`vehicle_badges` text) drawn opaque | Drop it (no alpha path known yet) |
| **Doors/hood/trunk don't open, or tear when opening** | All vertices bound to `0x0006` OR welded together before QEM | Extract real GTA 5 vertex bone at `byte +16 + argmax(weights[+12..16])` via `go+0x68`, simplify each bone group separately, bind to `0x43`/`0x4E`/`0x0B`/`0x17`/`0x4C`/`0x57` |
| **Tires poke past fenders or wheels off-center in arches** | `X_SCALE` too narrow or `Y_SHIFT`/`Y_SCALE` off (or measured brake caliper `hub_*` instead of skeleton `wheel_*`!) | Align using GTA 5 skeleton `wheel_lf`/`wheel_lr` translations (`crBoneData +0x10`) to host axles; use smooth front→rear `X_SCALE` taper if rear track is narrower |
| **License plate too high / opens with trunk, or exhaust smoke at wrong spot** | Host car's `plate_r` / `exhaust*` bones live in `crSkeletonData` inside `<car>_hi_cpu0.bin` & `<car>_mid_cpu0.bin` | Patch `crBoneData` (`m_Bones`, `0x50` B/bone: `+0x10` local trans, `+0x44` next_sib, `+0x46` parent), `m_ParentIndices` (`s16[N]`), `m_DefaultTransforms` (`Mat34V[N]`), and `m_InverseBindMatrices` (`Mat34V[N]`, preserving W column!) |

---

## 9. Copy-Paste Prompt for an AI Coding Assistant

> Read `GTA6_VEHICLE_MODDING_GUIDE.md` completely before doing anything. Then port the GTA 5 vehicle mod at `<PATH_TO_NEW_MOD>` into GTA 6 replacing `'90 Elegy` (`elegy`) in one pass, following every rule in the guide (unpack RSC7, inspect ALL shaders including unknown `sh_*` interior geoms, drop alpha-cutout grille walls, match wheelbase/fender width to the native Elegy rims, split matte black plastic `0x09` / window rubber `0x0c` / gunmetal gray `0x1e` / chrome `0x1f`, keep cabin windows un-decimated double-sided glass, rig doors/hood/trunk/windows per bone, 35° crease-split normals, all 3 LODs, collapse every host mod chunk, validate offline and render-check for holes before any in-game test, write the runtime manifest; never write `levels.rpf`).

---

## 10. Findings Log: How GTA 6 Car Data Actually Behaves (v6–v9, 2026-12-06/07)

General rules found while building the R34 on the `'90 Elegy`. They apply to any car built for GTA 6 (port or native), not only this one. Each entry: the rule, then the evidence. Updated after every round of testing.

### 10.1 Test setup
- The car is tested on a VIda (LARP edition) car build: the manifest variable is **`LARP_RPF_PATCH`** (same manifest format as §2). Menyoo DX12 (`dxgi.dll` beside the emulator) spawns the car (F7 → `elegy`).
- **Check offline before every in-game test**: decode the packed `gpu0` and rasterise it to PNG yourself (numpy z-buffer, no GPU needed: decode positions per §3.2, triangles per §3.4). Use a **magenta background**: every magenta pixel inside the car outline is a see-through hole. Useful views: front, plate, lip, rear, cabin from above, driver's seat, outside through the windows, engine bay, cowl, rear window corners, trunk with the lid left out, wheel arches, door insides. Colouring by draw shows which draw holds what.

### 10.2 Materials and draws
- **Material is per VERTEX, not per draw** (slot 1 byte 3). One draw can hold paint, black plastic and chrome together; the stock Elegy keeps paint (mat `0x00`) inside its big chrome/underbody draw. So "more polygons" does not need bigger slots: overflow a full draw into another draw with room (`pack_paint_with_overflow`).
- **The big multi-bone draw (Elegy `0x000000`) renders paint rough/dirty.** Keep visible paint in the paint draw; only paint facing almost straight down may go to the big draw (next point).
- **"Facing down" must mean almost straight down (normal z < -0.8).** With -0.35, the lower curve of the side skirts, the bottoms of the doors/fenders and the rear bumper's sides went to the big draw and looked darker and rough from a low camera (found in testing). Those faces are seen in normal play; only flat undersides can go to the big draw.
- **Each draw has four caps**: vertices, triangles, meshlets (`nm_cap`), vertex indices. Meshlets often run out first (the HI big draw hit 474/474 meshlets with 3k triangles free). Check all four before packing (`mesh_fits`).
- A gpu0 page has almost no free bytes (Elegy HI: 2.8 KB). cpu0 holds a copy of each VB's stream offsets, so real resizing means editing gpu0 headers + cpu0 copies + pointers (not attempted).

### 10.3 Skeleton: the ROOT header is the one the game uses
- Besides `hi`/`mid`, each car has a **root cpu0** (589,824 B on the Elegy, `elegy_lo_cpu0` at levels.rpf `0x1139c01010`). Lights, plate and wheel positions are read from **this** skeleton. Edits to only `hi`/`mid` do nothing for lamps, plate or wheels. Always patch root + hi + mid the same way.
- Bone entry +0x30 points to the bone's name string; the tag is the high u16 at +0x48. Bones are readable by name.
- **A lens over a bulb needs real separation, along the surface normal.** A lens made as a copy of the bulb shape shifted 2 mm straight back sits under 1 mm off the bulb on the curved edge of a round lamp (and partly behind it): they z-fight and the lamp flickers brighter/darker while driving, like a brake light (found in testing). Offset the lens along each vertex's outward normal (5 mm).
- **A stretched lens texture shimmers in the sun.** The host's fluted Fresnel lens texture laid over a differently shaped lens gives uneven bright patches that change with the view. For an even colour, give every lens vertex the same attributes (the stock lens centre's UVs).
- **Lamp glow falls off with distance from its bone.** A lamp part far from its light bone stays dark (with a dot at the bone). Give each lamp circle its own light bone, centred on it.

### 10.4 Using the host car's own GTA 6 parts (textured, no new textures needed)
- **Restore a stock draw exactly as shipped**: after collapsing all VBs, copy the stock VB bytes (header + every stream) back. IBs are never touched by the collapse, so the stock meshlets are still valid (`restore_stock_vbs`).
- **Remove triangles from a stock draw without repacking**: make each one degenerate in its own IB: packed word = `(meshlet_id & 0x7ff) << 21` (all three local indices 0). Nothing else moves; the meshlets stay valid (`cull_stock_tris`). Draws whose IB is in `gpu1` cannot be trimmed this way.
- **Take stock triangles into your own draw** with their raw streams (normals, tangents, UVs, attributes, skinning) as they are: `stock_draw_part` + `("raw", slot)` attributes in `pack_slot`. Engine, suspension, arch liners, firewall and door-card trim were moved this way and keep their GTA 6 textures.
- **Moving a stock vertex**: stock engine/liner vertices are in deformation-cage mode (slot 17 bit 15 = 0); their drawn position comes from the cage, not from slot 0. To move them (engine 2.5 cm down; arch liners pulled in), drop the raw slots 6/8/17 so they are packed rigid on their bone (slot 17 = `0x8000 | bone` + the new position).
- **Elegy bone sets** (for other hosts, find the same by name): engine `{4, 29, 54–65, 89–109, 184–186}` (29 = strut brace, leave it in place); interior = descendants of 139; front wheel corners `{2, 3, 13, 15, 195, 197, 88} ∪ 198..229 ∪ 259..290` (2/3 = `archliner_lf/rf`); rear corners `230..258 ∪ 291..313`.

### 10.5 Fitting a host interior/engine inside a different body
- **Cut by height + "outside the body" test.** The host headliner/pillars don't fit a lower roof: cut them above a height (R34: z 0.72) and use the new body's own headliner and upper trims above it.
- **The "outside the body" test needs several rays.** v8 used "sideways OR up ray meets no body triangle = outside". One ray alone slips out through gaps between glass panes or out of the open ends of a door cavity, so pieces that were inside got removed (door card back edge, B-pillar trim, door handle cup: see-through holes). v9: rays sideways, up, forward and back; outside only when **two or more** miss.
- **A more lenient test keeps more triangles, and a full draw can then overflow**: with the 4-ray vote the Elegy firewall kept all 3,386 triangles (v8 test: 3,101), and the HI big draw (already at its meshlet cap) no longer fit (`HI big draw: the GTA 6 bay parts do not fit`). Keep the stricter test where a part already looked right; use the vote where the strict test made holes.
- **Check sizes before shell-testing**: the Elegy door cards (|x| ≤ 0.73, y −0.59..0.63) fit inside the R34 doors (skin |x| 0.69..0.95, y −0.61..0.74). A part that fits by measurement should not be shell-tested at all.
- **Removing the new body's parts inside the host interior ("cabin box") must stop at the dash and the rear seat back.** A box reaching the windscreen base removed the cowl and the hood's back edge (gap between hood and windscreen); one reaching the rear window removed the rear window trim, the trunk lid's front edge and the rear wheel tubs (gaps at the rear window corners, rear wheel wells open into the trunk). Low-poly parts like wheel tubs are a few big triangles: losing 32 triangles opened whole wells.
- **Where two interiors meet at the height cut, overlap them.** The new body's trims cut "centroid above the cut" and the host's cut "any vertex above the cut" both leave ragged edges, so a seam opened at the A-pillar base, showing the inside of the body (single-sided, see-through from inside). Fix: take the new body's lower A-pillar trim (R34: 50 triangles, |x| > 0.55, z > 0.60) below the cut too, so it sits behind the host trim.
- **Keep the new body's door sill strip** (the inner top of the door, in the interior shaders) when you use the host's door cards: the host card is lower/narrower than the new door top, and without the strip there is a see-through slot between the door skin and the card (R34: ~47 triangles above z 0.56, on the door bones so it opens with the door).
- **Keep the new body's trunk lining** (it is usually in the interior shaders) when you swap the interior; otherwise the trunk is see-through.
- **Arch liners**: the host's liners can be wider than the new fenders (Elegy liners reach |x| 0.88, the R34 fender lip 0.875, its arch inner return 0.70..0.72), so the liner edge shows past the arch. Pull liner points beyond the arch's inner return in to it (`ARCH_X = 0.69`).
- **Firewall**: a host gauge pod can be open at the back; without a firewall the engine shows through the gauges. Take the host's firewall pieces (chassis bone, between bay and dash) and shell-test them.

### 10.6 Simplifying (QEM, `fast_simplification`)
- **Use `preserve_border=True`.** Without it QEM pulls open edges inward and leaves slivers of see-through/black triangles at panel edges (grille, lip, under badges). Cost: ~5% more vertices. Disabled below 30% keep.
- **But not on glow cards** (lamp emissive planes): with the border kept, the flat glow card of a fog lamp stays whole and shows as a white blob. Emissive parts: `keep_border=False`.

### 10.7 Distance (LOD)
- No LOD switch distance was found in the car's cpu0 pages. To look better further away, raise the detail of the MID LOD instead.

### 10.8 Wheels
- Wheel size: scale the wheel bones in the root + hi + mid skeletons (v8: ×1.12). If the scale applies around the hub, the tyre can sink into the ground; check in game.

### 10.8b Testing with Menyoo: getting back into a spawned car
- GTA 6 has car keys / an immobilizer. A car spawned by Menyoo (which warps you into the seat) has no key for your character: once you get out, there is no prompt to get back in. Any car, stock or modded; street cars can be entered. Not a car-data problem. Fix in Menyoo: Vehicle Options > Keyless / Immobilizer Bypass > Disable Clone Key / Immobilizer Lock (saved as `disable_clone_key` in Menyoo's `menyooConfig.ini`), or Unlock & Hotwire Current / Nearest Vehicle Now.

### 10.9 Troubleshooting additions
| Symptom | Cause | Fix |
|---|---|---|
| Black triangles at panel edges (grille, lip, under badges) | QEM moved open borders inward | `preserve_border=True` |
| White blob in a lamp | Glow card kept whole by `preserve_border` | `keep_border=False` for emissive |
| Lamp/plate/wheel edit does nothing | Only hi/mid skeleton patched | Patch the root cpu0 skeleton too |
| Gap between hood and windscreen; gaps at rear window corners; trunk see-through; rear wells open | Cabin box removing new-body parts reached the cowl / rear window / trunk | Box from the dash to the rear seat back only; keep the trunk lining |
| See-through door cards, B-pillar, handle cup | Single-ray outside test escaped through glass gaps / door cavity ends | 4-ray vote, 2 misses = outside; parts that fit by measurement not tested |
| Inside see-through seam on the A-pillar | Ragged edges of two interiors meeting at the height cut | Overlap: the new body's lower pillar trim below the cut too |
| Lower body paint (skirts, bumper sides) darker / rough | Paint in the big multi-bone draw | Only faces with normal z < -0.8 there; the rest in the paint draw |
| See-through slot between door skin and door card | Host card lower than the new door top; new door's sill strip dropped with its interior | Keep the new door's sill strip on the door bones |
| Taillights flicker / brighter one moment, darker the next, while driving | Lens copy too close to the bulb (z-fighting) and host lens texture stretched | Lens 5 mm out along normals; one attribute set (one UV) for the whole lens |
| Can't get back into a Menyoo-spawned car (no prompt) | GTA 6 car keys / immobilizer | Menyoo Keyless / Immobilizer Bypass |
| Host arch liner showing past the fender | Host liner wider than the new arch | Pull liner points in to the arch's inner return |
| Engine pokes through hood | Host engine taller than the new hood line | Move engine bones down; make those vertices rigid (drop raw 6/8/17) |

### 10.10 Second host: Truffade Thrax (Bugatti Chiron port, 2026-12-07) — what carries over to any host
- **Finding the host**: GTA 6 has no `adder`; list the vehicle base names by archive offset (scan `levels.rpf`'s zlib chunks for name strings), then list every zlib chunk in the host's offset range. The layout matches the Elegy: `root cpu0` (589,824 B) right before the `<car>` names chunk + `lo gpu0`; then mods; then `hi cpu0`, `hi cpu1` (named `<car>_hi`), `hi gpu0`, `hi gpu1`; same for `mid`.
- **Skeleton arrays from the header, not constants**: search cpu0 for the u64 `0x50000110` (bone array pointer); the u64 words around it give INV (`+0x28` after hdr-0x20 → word 5), DEF (word 6) and parents (word 7). Bone count = `N` with `0x110 + N*0x50 = DEF`. Thrax: 309 bones, DEF `0x61a0`, INV `0xaee0`, parents hi `0x29060`, root `0x68870`.
- **gpu0 + gpu1 are one address space.** Draw pointers past the end of gpu0 point into gpu1 at `ptr - len(gpu0)`. Concatenate both pages, pack/cull draws whose VB or IB is in gpu1 there, then split them back (both pages go in the manifest). So draws with an IB in gpu1 *can* be repacked and trimmed.
- **Material IDs are partly a global convention**: low IDs mean the same across cars (`0x09` black trim, `0x0c` window rubber, `0x0b` lamp reflector, `0x11`/`0x12` exhaust tip/inner on both Allander and Thrax, `0x1f` bright metal). High IDs are per car and per panel: the Thrax gives each paint panel its own ID (`0x00` body, `0x3b`/`0x3c` doors, `0x3d`/`0x3e` front fenders, `0x41` front bumper, `0x03` rear bumper, `0x01` frunk lid). Sample recipes from the host itself (dump the host draws' attributes per bone and material).
- **Lamp function lives in the lens draw's slot 12** (Thrax): byte 0 `0e` tail/brake, `0a` indicator, `02` reverse and headlight glass, `00` DRL. Copy the stock lens/bulb values per bone (`stock_bone_attrs`) instead of one recipe.
- **The host's LO draw can hold its wheels** (Thrax LO: bones `0xac/0xe7/0xc9/0x104`, tyre mat `0x23`, rim `0xf4`/`0xf1`): take them back with `stock_draw_part` when repacking the far body, or the far car has no wheels. The LO wheels also give the host's tyre size (Thrax: r 0.355, outer face x 0.91 front / 0.88 rear).
- **A GTA 5 mod may ship only LOD0** (the Chiron: 183k tris, no LOD1–3): build MID and LO by simplifying the HI groups harder.
- **GTA 5 mods use numbered solid-colour textures** ('6' = black, '8' = light grey, '28' = dark grey on this mod): decode the `.ytd` textures to know what colour a `vehicle_mesh` part really is before choosing its material.
- **GTA 5 crBoneData parent index is at +0x32** (GTA 6 is +0x46); world position = sum of local translations up the parents.
- **Far LOD from a single-LOD mod: QEM has a floor.** On a mod made of tens of thousands of loose pieces, `fast_simplification` stops near 7k triangles whatever the target (each loose piece keeps its triangles). Fix: vertex clustering first (merge vertices on a 6–7 cm grid, drop degenerate and duplicate triangles: the pieces join up), then QEM on the joined mesh (`cluster_decimate` in the Chiron packer). The Chiron LO: 2,637 tris incl. the host's 696-tri wheels.
- **Host wheel-corner parts are big**: all Thrax corner bones (links, shocks, uprights, brakes) = 19.3k tris in HI and took a whole big draw from the body. Keep only what shows through the rims (`hub_`, `caliper_`, `brakedisc_`, `camber_`, `wheel_turn_`, `spacer_wheel_`, `drive_shaft_end_cap`): 2.5k tris; the body's carbon went from 40k to 70k tris.
- **A texture-name check is not enough to call a piece "interior"**: the Chiron's carbon-textured geoms on the door bones hold the mirror housings and the sills (outside), while only the interior-textured ones are door cards. Check by position (render) before giving door pieces an interior material.
- **Offline render for any host**: one renderer for all hosts (draw list per LOD, gpu0+gpu1 concatenated, magenta background; `cabtop`/`cab34` views leave out glass and roof to see how the host interior sits in the new shell).
- **First in-game test of the Chiron (2026-12-07): it works on the first pack** (body, doors, glass, lights, GTA 6 interior, wheels). Findings and their causes:
  - *Zigzag of paint through the carbon (side), grain on the top spine, odd paint edges*: the mod has a full paint body and a carbon body lying on it (3,900 paint tris within 4 mm of a carbon surface). Simplifying the carbon moves its surface by millimetres and the paint below pokes through along triangle edges. Measured: the two layers mostly face OPPOSITE ways (median normal dot -0.96): the carbon there is the inner skin of the body panels, 2-7 mm behind the paint; simplified, it pokes out through the paint. A first fix that dropped 'paint covered by carbon' (without looking at the facing) removed real paint and opened big ragged black patches on the hood, fenders and doors (render check caught it). Rule that holds: drop the layer that is BEHIND, measured along the paint's outward normal: carbon behind paint goes whichever way it faces (936 tris), paint goes only under outward-facing carbon (60 tris) (`drop_covered_paint`). Always render-check a layer rule before packing.
  - *Solid black intakes / horseshoe with no mesh*: GTA 5 alpha mesh sheets (grille textures on flat quads) and black blocker walls behind them (one geom with 0.27 m² triangles). Fix: drop the walls, replace each sheet by bars in the sheet's own plane (`lattice3d`: works for front, side and top sheets; the R34 `grille_lattice` only handles sheets facing forward). At 24 mm pitch, two-sided, the 1,358 sheet triangles became 27.7k bar triangles: use 30 mm and one side (10.4k).
  - *Mesh present but still a dark wall behind it (second render check)*: the mod also has duct back walls in its carbon geoms, parallel to the grille sheets and 2-11 cm behind them. Rule: drop carbon/trim triangles that are parallel to a sheet (|normal dot| > 0.7), 4 mm-25 cm behind it and inside its outline when projected on its plane (1,709 tris on the Chiron). Test the facing with the ABSOLUTE dot: most of these walls have inverted normals (they face into the car), and a same-facing test only caught 1,314 tris and left the horseshoe dark. Find what blocks a sheet with rays cast backwards from each sheet triangle (first hit: geom, facing, depth). Behind the open mesh the host's own front parts show, which reads as the inside of the car.
  - *Front logo missing*: it was an alpha badge (`vehicle_badges`) dropped with the decals; small emblems (tens of tris, compact) can stay as chrome.
  - *Low-poly front bumper*: the big draws were shared by 90k raw tris. The host paint draw had 13k tris free and the Thrax itself keeps black materials in it (front splitter `0x02`, roof `0x04`/`0x05`), so the front bumper carbon goes there unsimplified.
  - *Plate top hidden*: plate bone 3 cm higher, 1 cm back. *Wheels too far out*: the root-skeleton wheel move works (wheels did move out); v1 moved them 3.5/6.4 cm, v2 1.2/3.5 cm.

---

## 11. Tooling: OpenRAGE (v0.8.0) for GTA 6

**[OpenRAGE](https://openrage.dev/)** ([`Two-Play/openRAGE`](https://github.com/Two-Play/openRAGE), Rust / Slint / wgpu, GPL-3.0) is an open-source successor to OpenIV. It ships both a desktop explorer (`openrage-gui`) and a CLI (`openrage`), plus a sandboxed WebAssembly plugin system (including `obj-tools` and `gta6-decompiler`). It contains no game files and no encryption keys; archive access uses your own copy of the game at runtime.

### What works for GTA 6 right now (v0.8.0, Scarlett build preview — read-only)
| Area | What OpenRAGE v0.8.0 supports in GTA 6 |
|---|---|
| **RPF9 archives** | Browse, search (`openrage ls`, `find`, `search`), and extract (`openrage extract`) RPF9 archives with folders, names, and nested archives. Reads the TOC using the game's own executable (one build; falls back to a recovery view without it). External path lists can be loaded with `openrage gta6-names` (or `OPENRAGE_GTA6_NAMES`). |
| **3D models & collisions** | Preview models with skeletons and materials (`.#ft`, `.#dr`, `.#dd`; ray-tracing structures `.#bft`, `.#bdr`, `.#bdd` open the model they belong to), collisions (`.#bn`), navigation meshes (`.#nv`), and the full 3D map. |
| **Textures** | Inspect and export PNGs from texture pools (`.ttpf` via `openrage ttpf`) and texture dictionaries (`.#td` via `openrage textures`; volume textures are not supported yet). |
| **Metadata & text** | Convert `.#mt`, `.#map`, `.#typ`, `.#ldbmt`, `.#ascd` and related metadata/text tables to XML (`openrage xml`); view heightmap and mask tiles (`.#hdat`, `.#msk`). |
| **Animations, audio, scripts** | List and preview clips/animations (`.#cd`, `.#ad`, `.#pm` via `openrage clips`), play audio and Bink videos, and inspect or decompile `.#script` files (C-like output via the bundled `gta6-decompiler` WASM plugin). |

### What OpenRAGE v0.8.0 does NOT do yet for GTA 6
- **No RPF9 writing or edit mode:** GTA 6 archive support is strictly read-only.
- **No GTA 6 model import / replacement:** `replace-model`, `import-openformats`, and the `obj-tools` OBJ importer currently target **GTA V Enhanced** (`.ydr`, `.yft`, `.ydd`, `.ybn`) only, not GTA 6 RAGE9 meshlet resources.
- **No `.#td` / `.ttpf` texture write-back** for GTA 6 yet.

### How it fits into the GTA 6 vehicle modding workflow today
- **Faster host & donor-part lookup:** browse RPF9 archives directly to inspect host vehicles, tuning mods, and donor parts (exhaust tips, interiors, wheels) instead of running blind zlib scans across the full `levels.rpf`.
- **Inspecting stock assets before packing:** view stock `.#ft` skeletons/materials, `.#bn` collisions, and exported `.#td`/`.ttpf` PNG textures to understand how a host vehicle is laid out.
- **Reading vehicle metadata as XML:** convert `.#mt` metadata files (`vehicles`, `handling`, `carcols`, `carvariations`, etc.) to XML to check host flags, light/wheel setup, and mod slots.
- **Putting a custom car in-game still needs this guide's pipeline:** until an editor can write RAGE9 meshlets and RPF9 archives directly, geometry still has to be packed into the host's `gpu0`/`gpu1` + `cpu0` skeleton pages (§3–§6, §10) and loaded through the runtime manifest (§2).

---

## 12. Building a Car From Scratch (not from a GTA 5 mod)

Everything from §3 on works for any source of geometry: the GTA 5 mod only supplies triangles, normals and part names. Nobody has built a from-scratch car this way yet, so treat this section as the plan the findings point to, not a tested recipe.

**What you supply, per part (group by moving part and material):**
- Triangles, vertex positions in metres, **x = right, y = forward, z = up**, origin at the host's origin (the Elegy's axles are at y +1.314 / -1.328; match your wheel centres to the host's axles and track, §4.3).
- Vertex normals pointing out (or let the packer compute crease-split normals, §6).
- Which host bone each part rides on: chassis `0x06`, hood `0x0B`, trunk `0x17`, doors `0x43`/`0x4E`, door windows `0x4C`/`0x57`, glass bones, lamp bones, steering wheel `0xAB` (§4.3). Doors must go in the host's door draws to swing (§4.2, gotcha #3).
- A material per part, chosen from the host's own (§4.4: paint, black plastic, rubber, chrome, glass, lens, bulb, interior). **There is no texture path yet:** no new textures. Colour comes from the material and the paint colour the game applies; detail has to be geometry.
- Three levels of detail: HI (~45-60k triangles over all draws on the Elegy), MID (two sub-levels, ~40k and ~10k), LO (~2k) (§4.2 caps). Simplify each group separately (§6, §10.6).

**Getting it in:**
1. Export each part from your 3D tool (OBJ or glTF), one file or object per (part, bone, material).
2. Load them into the packer's group format: a dict `{(part, bone): (verts, normals, triangles)}` per material class, the same thing `extract_by_group` returns for a GTA 5 mod. From there the pipeline is the same: simplify, pack each draw within its four caps (§10.2), patch the skeleton for lamps, plate and wheels in root + hi + mid (§10.3), collapse the host's tuning parts, write the manifest.
3. Lights: put the bulb surfaces in the bulb draw with the stock bulb attributes, the lenses 5 mm in front of them along the normals, and move the host's light bones to the centre of each of your lamps (§10.3).
4. Interior and engine: either your own (untextured: host interior materials only) or the host's own GTA 6 parts, restored or moved (§10.4-§10.5).
5. Render-check every view for holes before the game (§10.1, `tools/check/viewpack*.py`), then test in game.

**Native GTA 6 cars as donors:** any GTA 6 car's parts can be taken the same way as the Elegy's interior and the Allander's exhaust tips: find its pages (§3.1, §10.10), decode the draw (`tools/check/stockdraw.py`), keep the triangles of the bones you want with their raw streams (`stock_draw_part`), move them rigidly if needed (§10.4) and pack them into a draw with room.

---

## 13. The Tools in This Repo

Everything used to build the R34 is in `tools/` (list and order of use: `tools/README.md`). They are working scripts with the original PC's paths near the top: change them to yours.

| Step | Script | Does |
|---|---|---|
| Find the host | `tools/check/vehmap.py`, `tools/check/findroot.py` | Vehicle names by archive offset; a car's root/hi/mid pages |
| Extract | `tools/check/extract.py` | One zlib chunk of `levels.rpf` to a file (read only) |
| Map the host | `tools/research/*`, `tools/check/vb_table.py`, `tools/check/drawbbox.py`, `tools/check/bonelist.py` | Draws (VB/IB), caps, bones, materials of the host |
| Decode a draw | `tools/check/stockdraw.py` (`decode_draw`) | Positions, triangles, bones and raw attributes of any draw |
| Pack | `tools/pack_r34_into_elegy.py` (+ `tools/grille_lattice.py`) | The whole port: GTA 5 parse, groups, simplify, pack, skeleton, lamps, stock parts, manifest |
| Check | `tools/check/render.py`, `tools/check/viewpack.py`, `tools/check/viewpack9.py`, `tools/check/viewsrc.py` | Offline renders (numpy, no GPU) of the packed car or the source mod; magenta = see-through |
| Measure | `tools/check/v9/*`, `tools/check/hoodfit*.py`, `tools/check/intfit.py`, ... | Fit checks: engine under hood, interior inside the shell, door card in the door, lens to bulb gap |
| Ship | `tools/make_r34_pack.py` | The car pack (§2.1) and its zip |

Key functions in the packer, by what they do: `load_r34_geoms` / `extract_by_group` (read a GTA 5 `.yft` into part groups), `simplify_grouped` (QEM per group, `preserve_border`), `split_crease_normals` (§6), `pack_slot` / `pack_fit` / `mesh_fits` (write a draw within its caps, §3.2-§3.4), `pack_paint_with_overflow` (§10.2), `stock_lamp_transfer` (lamp attributes from the stock lamps), `restore_stock_vbs` / `cull_stock_tris` / `stock_draw_part` / `elegy_bay_part` (use the host's own parts, §10.4), `outside_shell` (§10.5), `collapse_all_vbs_raw` (§3.3).
