# Tools

The scripts used to build the R34 for VIda, as they were used (Python 3: `numpy`, `fast-simplification`; the renderer also `Pillow`).
They are working scripts, not a finished program: read before running.

**Paths:** each script has the paths of the PC it was made on near its top (`D:\Games\CarWork\...` for the work folder, `D:\Games\XXX\levels.rpf` for the game's archive, `XXX` = a user or folder name taken out). Change them to yours. Renders go to a `renders` folder in the current folder: create it first.

**Order of use** (see the guide, §7 and §13):
1. `check/extract.py`, `check/vehmap.py`: find the host car in `levels.rpf` and extract its pages (read only).
2. `research/*`: one-off investigations of the formats (how each finding in the guide was made).
3. `pack_r34_into_elegy.py`: the packer. Reads the GTA 5 mod (`.yft.sys.bin`) and the host pages, writes the replaced pages and the manifest.
4. `check/viewpack.py`, `check/viewpack9.py`: render the packed car to PNG (magenta = see-through) before testing in game.
5. `make_r34_pack.py`: the car pack (folder + relative manifest + zip) as shipped.

## Main

| Script | What it does |
|---|---|
| `grille_lattice.py` | Diamond grille lattice on the R34's alpha grille sheet (g25): thin bars along x+z and x-z, clipped to each sheet triangle, both faces, set a few mm behind the sheet. Returns (verts, norms, tris) in Elegy space. |
| `make_r34_pack.py` | Build the public VIda-R34 pack: car files + manifest with relative paths + readme + guide, and its zip. Nothing private: no paths of this PC in any file that goes out. |
| `pack_r34_into_elegy.py` | ============================================================================= |

## Checking (render, measure, decode) (`check/`)

| Script | What it does |
|---|---|
| `allexh.py` | Find the Karin Allander's exhaust tips in its extracted pages (draw table at cpu 0x6a028 / 0x62188) and dump them. |
| `behindtest.py` | Old vs new 'behind the grille' paint test: render the front paint with flagged triangles black. |
| `bonelist.py` | List a car's bones from its cpu0+cpu1 (parent, name, rest position). Args: folder, page name, bone count, parents offset, INV offset (hex). |
| `bonelist2.py` | As bonelist.py, from two page paths, filtered by name parts (comma list). |
| `bonenames.py` | joaat (Jenkins one-at-a-time) hashes of bone names, to match hashed name tags in the pages. |
| `bones_world.py` | World (vehicle-space) position of every bone from the inverse bind matrices. Args: page, INV offset, bone count, parents offset. |
| `boxcount.py` | Count the GTA 5 mod's triangles inside one or more boxes (x0:x1:y0:y1:z0:z1), by geometry, shader and bone. |
| `chk_r35.py` | Check the patched Drafter (R35) skeleton pages: lamp bone positions in hi/mid. |
| `circles.py` | Decode the packed taillight draws and list each lamp circle (centre, radius, bone). |
| `drawbbox.py` | Per stock draw: VB location, vert bbox, bones, mats (VB only; IB may be in gpu1). |
| `engbay.py` | R34 HI triangles inside the engine bay box, by geom/shader/bone (packer transform). |
| `engcensus.py` | The stock Elegy big draw (k24): which bones and materials make up the engine bay, with bounding boxes. |
| `extract.py` | Extract (inflate) one zlib chunk of levels.rpf at an offset to a file. Args: output file, offset (hex). Read only. |
| `findroot.py` | Scan a levels.rpf offset range for chunks equal to given files or holding a name: finds a car's root/hi/mid pages. |
| `hoodfit.py` | Do the stock Elegy engine-bay parts fit under the R34 hood? Compare hood heights and part tops. |
| `hoodfit2.py` | Engine verts vs the PACKED hood (k15 bonnet bone + vent duct in k16): lowest clearance and where. |
| `intclash.py` | Packed v7 R34 non-interior draws (colour by draw) + stock Elegy GTA 6 interior (grey): clash check. |
| `intfit.py` | Stock Elegy GTA 6 interior inside the packed R34 shell: render to check fit. |
| `k24mats.py` | Material IDs (slot 1 byte 3) used in the stock Elegy big draw and how many vertices each. |
| `lampcmp.py` | Compare the stock lamp bulbs and lenses per light bone (vertex count, attributes) for the lamp transfer. |
| `layout.py` | gpu0 layout of a stock car part: every draw's VB and IB byte ranges, and the cpu0 descriptor words that could hold counts/sizes. Usage: py -3 layout.py <dir> <name> e.g. D:\Games\CarWork\elegy elegy_hi |
| `ledscan.py` | group into runs of nearby offsets |
| `lensattrs.py` | slot 1 / 13 per radius band |
| `lightarray.py` | Search a cpu0 page for the array that lists the light bones (lamp setup). Args: page, bone count, light bone indices. |
| `lightscan.py` | Search a page for unit direction vectors (+Y / -Y), the shape of lamp direction entries. |
| `lighttags.py` | Print the name tag (high u16 at bone entry +0x48) of given bones. |
| `lodscan.py` | Look for LOD-distance-like float runs (2+ increasing round floats 5..2000) in Elegy cpu0 files. |
| `paintattrs.py` | Per-vertex attributes of paint (mat 0x00) in the stock paint, big and door draws: why the same paint looks different per draw. |
| `recess.py` | z histogram |
| `refs.py` | Dump the words around given offsets of a cpu0 page (pointer and table hunting). |
| `render.py` | Tiny numpy z-buffer rasterizer -> PNG (no PIL). render(tris, cols, cam, path). |
| `simptest.py` | Paint simplification: holes (boundary length growth) with/without preserve_border, and reachable counts. |
| `stockdraw.py` | Decode a stock Elegy draw (VB + meshlet IB) into triangles with per-vertex pos, normal, bones, raw slots. |
| `uvfit.py` | Fit the stock lens texture coordinates (slots 4/14) as a plane in x/z: how lens UVs are laid out. |
| `vb_table.py` | Per-VB table of a stock Elegy gpu0 (+gpu1 at gpu0's end). Draw k: VB pointer at vb_tab + k*0xa0, IB pointer at ib_tab + k*0x60 (cpu0+cpu1). |
| `vehmap.py` | Sampled map of vehicle names in levels.rpf: read 1 MB every STEP bytes in [start, end), print names found. |
| `verify_v6.py` | Decode every packed draw of the R34 HI page and check caps, materials and bones (v6 checks). |
| `viewpack.py` | Render the packed (or stock) elegy_hi draws: views of the front bumper, hood vent, engine bay. |
| `viewpack9.py` | v9 checks of a packed elegy_hi gpu0: cowl (hood/windscreen gap), rear-window corners, trunk (lid off), arches. Magenta = see-through. Glass and the boot lid are left out where they would hide a hole. |
| `viewsrc.py` | Render the R34 GTA 5 source geoms (packer transform), colored by geom index; label list printed. |
| `where_paint.py` | Where the packed paint ended up: paint triangles per draw, with positions. |

## Checking: v9 investigations (`check/v9/`)

| Script | What it does |
|---|---|
| `apil_src.py` | R34 interior triangles at the A-pillar base (which geometry fills the pillar seam). |
| `arch_fit.py` | Front arch: the R34 fender's arch edge (open paint edges) vs the Elegy arch liners (bones 2/3) x. |
| `cabin_cut.py` | What v8's in_cabin box took out of the R34 body groups (paint / mesh / badges), by region. |
| `culled.py` | Stock interior triangles v9 culled (red) vs kept (grey), seen from inside: door cards, A-pillars. |
| `doorfit.py` | R34 door skin vs the Elegy door card: extents by height (does the card fit inside the door?). |
| `doortop.py` | R34 geometry near the top of the driver's door (the door sill strip). |
| `downcount.py` | How much paint faces down at each normal threshold (which paint may go to the big draw). |
| `edit_v9.py` | v9 edits to pack_r34_into_elegy.py (user on v8: gap between hood and windscreen, gaps at the rear window's lower corners, trunk see-through, the black arch liner showing past the front arch). |
| `tl_gap.py` | Distance from each taillight lens vertex to the nearest bulb (emissive) surface point, packed HI + MID. |
| `trunk_count.py` | R34 interior-shader triangles behind the rear seat for several cuts (the trunk lining). |
| `trunk_src.py` | R34 source triangles behind the rear seat (y < -0.95): which shader/group/bone, and where. |
| `vote_test.py` | Preview of the four-ray vote on the stock HI interior draws (red = would be culled). |

## Research (format discovery, one-off) (`research/`)

| Script | What it does |
|---|---|
| `analyze_m2.py` | === PART 1: Decode ALL 51 geometries + vertex buffers of R34 skyline_hi.yft === |
| `analyze_streams.py` | === 1. Inspect ALL 12 streams of ganado_hi gpu+0x000000 (first 6 vertices of each stream) === |
| `check_elegy_and_skyline_lods.py` | === 1. Check skyline.yft (base LOD) triangle counts by shader + wheel mesh! === |
| `check_elegy_fitment.py` | 1. Check bone indices in elegy_hi VB 0x340880 (and elegy_mid VB 0x3a48b0) |
| `check_exact_grille_and_fuelcap.py` | 1. Check ALL ASCII strings in skyline_hi.yft shader group + ytd (to see texture names!) |
| `check_interior_and_black_mat.py` | Find a vertex with mat == m |
| `check_r34_bones_and_elegy_mods.py` | Print elegy mod pairs (CPU with name followed closely by GPU VB) |
| `check_r34_bones_exact.py` | Dominant blend weight among +12..+16 |
| `check_r34_groups.py` | Group all 51 geometries by shader type and check normal offsets for every stride! |
| `check_slot17_exact.py` | On elegy_hi 0x6afa20 (doors), 0x340880 (bonnet/boot), 0x423d60 (steering), 0x74e880 (windows), check linear fit! |
| `decode_normals.py` | 1. Pair EVERY meshlet IB to its VB by checking max_vertex_index vs VB vertex counts! |
| `decode_slot17.py` | Also check header bytes +0x48..+0x60 and +0x7c..+0x80 in case slot 17 has extra params! |
| `decode_tangent.py` | Test encodings of slot 11 (tangent) against slot 2 (oct10u normal) on stock Elegy vertices: a tangent is unit and perpendicular to the normal. |
| `elegy_vb_table.py` | Per-VB table of a stock Elegy gpu0 (+gpu1 at gpu0's end). Draw k: VB pointer at vb_tab + k*0xa0, IB pointer at ib_tab + k*0x60 (cpu0+cpu1). |
| `find_all_elegy_ibs_and_mods.py` | Collect all 0x6xxxxxxx pointers in cpu in order |
| `find_elegy_all.py` | Earlier we saw: |
| `find_fuelcap_and_grille_wall.py` | 2D point-in-triangle in (X, Z) plane |
| `find_normal_fmt.py` | Also test Q-tangent with all 4 quaternion conventions (xyzw vs wxyz, signed vs unsigned, col0/1/2) |
| `inspect_black_plastic_and_interior.py` | Also try to find ASCII shader/texture strings referenced by this shader's param block |
| `inspect_elegy.py` | Find ALL VBs (42 40 00 00) and Meshlet IBs |
| `inspect_elegy_bones.py` | Bounding box of each bone's vertices in the stock Elegy draws. |
| `inspect_elegy_fixes.py` | Brute scan GPU for any 42 40 00 00 at 16-byte alignment |
| `inspect_elegy_lamps.py` | Find Elegy skeleton bone names! |
| `inspect_fuelcap_grille_gloss.py` | Also search shader param data for embedded texture names! |
| `inspect_image1_and_grille.py` | Also check ORIGINAL elegy_hi_gpu0.bin for ANY fuel door geometry on RIGHT side (X>0.75, Y in [-1.8,-1.1], Z in [0.30,0.65])! |
| `inspect_r34.py` | Find the geometry headers in the GTA 5 R34 .yft.sys.bin by brute force (before the parser existed). |
| `inspect_r34_and_lights.py` | Shaders |
| `inspect_r34_vs_elegy_taillights.py` | 1. Measure exact R34 4-round taillight centers + 2 reverse lamp centers (in Elegy space!) |
| `inspect_second_gpu_and_front.py` | Check VB 0x340880 slot[12] byte 0 distribution |
| `lamp_uv.py` | Stock Elegy lamp bones: how attribute slots vary per vertex (distinct counts, sample by position). |
| `list_r34_geoms.py` | List every R34 HI geometry: gi, shader, verts/tris, bbox in Elegy space (packer transform), top bones. |
| `locate_parts.py` | Where the user's problem parts sit in the R34 HI mesh: tri counts per (gi, shader, bone) inside given boxes (Elegy space). |
| `map_elegy_slots.py` | Compute exact stride of each slot |
| `meshlet_fields.py` | Stock elegy_hi draws: relate meshlet header fields to the meshlet's bone and to its vertex bounds. |
| `meshlet_hdr.py` | Stock vs packed meshlet headers of the HI door draw (VB 0x6afa20, IB 0x7e4570): m0..m3 per meshlet + bones per meshlet. |
| `pack_r34_into_ganado.py` | ============================================================================= |
| `sample_draw_attrs.py` | For given stock VBs: per (bone, material) group, count, AABB and the most common bytes of each attribute slot. |
| `sample_elegy_materials.py` | Find vertices in target region (e.g. roof center for clean paint!) |
| `scan_elegy_door_bones.py` | Scan every VB of the stock elegy_hi gpu0: per (VB, bone) AABB and vertex count, to find which bones the doors, hood and boot really use. |
| `tl_layers.py` | Left outer R34 taillight: depth layers of g22 (emissive) vs g20 (chrome bowl), by radius from the lamp axis. |
| `tl_region.py` | R34 HI tris in the rear round-taillight region, per (gi, shader, bone), with bbox (Elegy space). |
| `verify_normals_and_r34.py` | 1. Check signed dot product of s2_oct10u_0_10 vs geometric face normal on ganado_hi |

`check/elegy_bones.txt`: the '90 Elegy's bones (index, parent, name, rest position).

## rav4/

A second car with the same method: the 2026 Toyota RAV4 GR Sport on the Karin Allander (`rav4/README.md`).
`pack_r34_into_elegy.py` v10: per-meshlet bone labels and cage cells, so doors, hood, boot and steering wheel move.
