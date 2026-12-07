# VIda-R34: Nissan Skyline GT-R R34 for GTA 6 (VIda)

https://github.com/user-attachments/assets/e9f280b7-9426-4ad2-b077-67427c62d1fb

A Nissan Skyline GT-R (BNR34) in GTA 6, in place of the **Annis '90 Elegy**: every '90 Elegy in the game, on the street or spawned, becomes the R34.

- Full body at three levels of detail, glass, working head, tail, brake, reverse and fog lights
- GTA 6 interior (dash, gauges, steering wheel, seats, door cards) fitted inside the R34 body
- GTA 6 engine bay, suspension and wheel arches; Annis Allander exhaust tips
- The game's own GTA 6 wheels and tyres

It runs through VIda and does not change your game files.

## Download

From the [Releases](https://github.com/Zelbrad/VIda-R34/releases) page:

| File | What it is |
|---|---|
| `VIda-LARP-R34-1.0.zip` | **Start here.** VIda LARP 1.3 with the R34 already installed. |
| `VIda-R34-1.0.zip` | The car alone, for a VIda LARP 1.3 or later you already have. |
| `VIda-LARP-1.3-source-861b09e.zip` | The source of the VIda LARP 1.3 program (GPL-3.0). |

## Install (complete package)

1. Unpack `VIda-LARP-R34-1.0.zip` into a new folder.
2. Run `configure.cmd` once and point it at your game's folder (the one with `game_scarlett_master.exe`).
3. Start the game with one of:

| Launcher | Preset | For |
|---|---|---|
| `Play-Default.cmd` | **LARP default (low RT)**, frame generation on | Most PCs. Use it if you are not sure. |
| `Play-Default-NoFG.cmd` | LARP default (low RT), frame generation off | |
| `Play-Max.cmd` | **VIda recommended (ultra RT)**, frame generation on | Fast PCs: looks a lot better, about 20% slower. |
| `Play-Max-NoFG.cmd` | VIda recommended (ultra RT), frame generation off | |

The first start translates the game's shaders (20 to 30 minutes, once). Then find a '90 Elegy on the street, or spawn `elegy` with a trainer.

To turn the car off: `car = off` in `options.ini`.

## Install (car only, VIda LARP 1.3 or later)

1. Unpack `VIda-R34-1.0.zip` into your VIda folder, so you have `cars\VIda-R34\patches.txt`.
2. In `options.ini`: `car = cars\VIda-R34`

## Known issues

- Doors, hood and trunk don't open and the steering wheel doesn't turn yet.
- With a trainer that puts you straight into a spawned car (Menyoo): once you step out you can't get back in. That is GTA 6's car keys, for every spawned car, not this mod. In Menyoo: Vehicle Options > Keyless / Immobilizer Bypass.

## Credits

- **Original GTA 5 mod:** [Nissan Skyline GT-R (BNR34) by y97y / YCA](https://www.gta5-mods.com/es/vehicles/nissan-skyline-gt-r-bnr34-yca-y97y). The y97y mod's readme credits the original model to Turn 10 Studios (Forza Motorsport 4).
- **Ported to GTA 6** for VIda: body, lights and glass from the GTA 5 mod; interior, engine bay, suspension, wheels and exhaust tips are GTA 6's own ('90 Elegy, Annis Allander).
- **VIda LARP** is built on [larp](https://github.com/larpcity/larp) and [larp-amd](https://github.com/iceboerg00/larp-amd) (GPL-3.0).

Nissan and Skyline GT-R are trademarks of Nissan. Not affiliated with Rockstar Games, Take-Two, Nissan or Turn 10. You need your own copy of the game.

## Make your own

How it was done, file formats, offsets and every pitfall we hit: [GTA6_VEHICLE_MODDING_GUIDE.md](GTA6_VEHICLE_MODDING_GUIDE.md). It covers porting a GTA 5 car mod, building a car from scratch (§12), using GTA 6's own cars as donors, and shipping a car pack for VIda (§2.1). Free to use.

## Tools

Every script used to build the R34 (packer, offline renderer, format research, fit checks, pack builder): [tools/](tools/) ([list and order of use](tools/README.md)). Working scripts with the original paths near the top: change them to yours.
