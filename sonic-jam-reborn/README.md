# Sonic Jam Reborn (v0.2)

A hardware-compatible overhaul patch for the 1998 Tiger Game.Com release of *Sonic Jam*. It makes movement and midair control dramatically snappier, gives Knuckles his full *Sonic 3 & Knuckles* bidirectional glide and sprites, relocates 53 stuck rings, and fixes bouncing scattered rings natively on original hardware.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_screen.png" alt="Sonic Jam Reborn Title Screen">
</p>

## Screenshots

| Game Select (Sonic 2, Sonic 3, Sonic & Knuckles) | Boosted Foreground Contrast in Gameplay |
| :---: | :---: |
| ![Game Select](screenshots/game_select.png) | ![Sonic Stage Gameplay](screenshots/sonic_stage.png) |

| Sonic Action and Snappier Air Control | Mushroom Hill Zone |
| :---: | :---: |
| ![Sonic Action](screenshots/sonic_action.png) | ![Mushroom Hill Zone](screenshots/knuckles_stage.png) |

## What's New in Reborn

- **Faster Movement, Air Control, and Forward Camera:** Ground acceleration is 4x faster and midair steering is 8x more responsive for Sonic, Tails, and Knuckles. The camera shifts forward to give you more room to see hazards ahead. Both `A` and `B` now trigger Jump, Tails' Flight, and Knuckles' Glide.
- **Full Bidirectional Knuckles Glide:** Hold `A` or `B` while jumping or falling as Knuckles to glide left or right with custom *Sonic 3 & Knuckles* sprites and a front-facing mid-glide turn frame. Gliding damages enemies, breaks walls and monitors, and bounces Knuckles upward when hitting a badnik midair.
- **Fixed Bouncing Scattered Rings:** Scattered rings now stay on screen 3x longer, bounce in real arcs, spin through all 4 frames, and can be collected during post-hit invulnerability. Post-hit invulnerability is also doubled for fairer recovery.
- **53 Stuck Rings and Elevators Fixed:** Every single ring across all 12 stages was audited and all 53 rings trapped inside solid walls were moved into reachable spaces. Auto-ascending elevators and tree trunks now rise cleanly even while holding a D-Pad direction.
- **Sharper Visuals, Tamed SFX, and Isolated Saves:** Boosts contrast on foreground sprites, rings, and enemies while keeping player sprites in full 4-shade detail. Mutes the harsh spin-static sound burst, optimizes ring checks for smoother performance, adds a **REBORN** title subtitle, and isolates high scores from retail saves.

## How to Play

*Note: No game files are included here. You need your own clean copy of Sonic Jam (USA) for Tiger Game.Com.*

1. Download [`Sonic Jam Reborn-v0.2.bps`](Sonic%20Jam%20Reborn-v0.2.bps) (recommended) or the `.ips` patch from this folder (or from [ROMhacking.net](https://www.romhacking.net/hacks/10416/)).
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser or launch [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
3. Load the patch and your unmodified `Sonic Jam (USA).tgc` ROM to save the patched file.
4. Play in **[Cub Spiele.Com](https://github.com/ONLYUSEmeFEET/Cub-Spiele.Com)**, RetroArch (`cubspielecom-libretro`), or on original Tiger Game.Com hardware.

## Good to Know

- In **Cub Spiele.Com**, placing *Sonic Jam* in your ROM library makes **Sonic Jam Reborn** appear automatically and auto-patch when launched.

## Technical Details

For complete Sharp SM8521 ROM offsets, dual-plane sprite encoding, Knuckles glide state tables, ring collision optimizations, and NVRAM header checksums, read [`docs/internals.md`](docs/internals.md).

---

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity. Tested on Cub Spiele.Com and Sharp SM8521 hardware.
