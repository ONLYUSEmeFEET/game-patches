# Alien Front Arcade (Nokia N-Gage) v1.0

An ARMv4 ROM hack and restoration patch for the canceled Nokia N-Gage prototype **Alien Front** (Beta v0.5). It converts the unfinished campaign prototype into **Alien Front Arcade**, fixes the missing 3D Alien Hovercraft and broken tank wrecks, replaces 2D campaign enemy billboards with real 3D vehicles, seals arena wall seams and Army Base floor holes, and bakes in custom pixel fonts, splash art, Continue, Results, and Top 10 High Scores.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_screen.png" alt="Alien Front Arcade Nokia N-Gage Title Screen (176x208)">
</p>

## Screenshots

| Alien Front Arcade Main Menu | Stage 1: Alien Cave (Army) |
| :---: | :---: |
| ![Main Menu](screenshots/main_menu.png) | ![Stage 1 Alien Cave](screenshots/stage1_army_cave.png) |

| Stage 1: Army Base (Alien Hovercraft) | Native 5-Item Options Menu |
| :---: | :---: |
| ![Stage 1 Army Base](screenshots/stage1_alien_base.png) | ![Options Menu](screenshots/arcade_options.png) |

| Arcade Results & Rank Badge | Arcade Top 10 High Scores |
| :---: | :---: |
| ![Arcade Results](screenshots/arcade_results.png) | ![Arcade Top 10](screenshots/arcade_top10.png) |

## What's New Over the Prototype

- **Endless 4-Stage Arcade Loop:** Replaces the unfinished campaign flow with an endless 4-stage countdown loop across all four open arenas (`Alien Cave`, `Beach`, `City`, and `Army Base`). Start with 180 seconds on the clock, score 15 kills per stage, earn `+30s` uncapped time extensions on stage clear, and continue with score division (`/2`, `/3`, etc.).
- **Baked N-Gage Arcade Assets:** Includes a custom `Alien Front Arcade` title screen, `ARCADE` Main Menu button, baked 3-digit countdown clock, mission cards, bottom status bar (`S1 L1`, score, enemies left), Continue screen, Results screen with S/A/B/C rank badges, and a dedicated Arcade Top 10 high-score table.
- **Cut 3D Model Fixes:** Restores the missing 3D Alien Hovercraft player model and fixes the broken destroyed M109A2 and Merkava tank wrecks.
- **3D Enemies & Smart Respawns:** Swaps flat 2D enemy billboards for real 3D vehicles, keeps 6 active enemies on the field, and respawns defeated enemies at the furthest spawn point from the player.
- **Watertight Arenas & Floor Repairs:** Welds collision seams across all four multiplayer arenas so enemies cannot clip behind walls, adds anti-tunneling guards, and patches the Army Base ground holes.
- **Streamlined Options Menu:** Replaces dead N-Gage Arena entries with a clean 5-item Options menu (`High Scores`, `Audio`, `Controls`, `Credits`, `Back`).

## How to Play

No copyrighted game files are included. You must supply your own canonical Nokia N-Gage **Alien Front Beta v0.5** files (`AF.APP` and `AFO.cfl`).

1. Apply `Alien Front Arcade v1.0 (AF.APP).bps` to your clean `AF.APP` using [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) or [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
2. Apply `Alien Front Arcade v1.0 (AFO.cfl).bps` to your clean `AFO.cfl` using the same patcher.
3. Place both patched files into `System/Apps/AFO/` on your Nokia N-Gage MMC or inside your **EKA2L1** emulator drive (`E:\System\Apps\AFO\`).
4. Launch **Alien Front** and select `ARCADE` on the Main Menu.

## Verified Checksums

### `AF.APP`
- **Clean Source (`AF.APP`):** `995,828` bytes | CRC32 `8D7EC714` | MD5 `BFADCDCE0B0DA0EF9E5220AEA4333946` | SHA-1 `E13908A0D4F4D32D2DB94164CAE150B014D78C56`
- **Patched Output (`AF.APP`):** `995,400` bytes | CRC32 `996BE59C` | MD5 `FAB53E1B7F402A6F48AD6A9197950F90` | SHA-1 `B9B198FB6E2F4FF4AC5F8B56A927019BB56DFB9C`
- **BPS Patch (`Alien Front Arcade v1.0 (AF.APP).bps`):** `30,075` bytes | Patch CRC32 `D50DB464`

### `AFO.cfl`
- **Clean Source (`AFO.cfl`):** `5,938,371` bytes | CRC32 `32F4114C` | MD5 `B00657F3FABCE6659A1DB717E5F42F2D` | SHA-1 `4D8E76628A754844B2CBD4E22CD1E3DDA94F9ECA`
- **Patched Output (`AFO.cfl`):** `5,749,580` bytes | CRC32 `348C8473` | MD5 `BF3A9E2DDB6F2E7FA9C63A04C45DC565` | SHA-1 `7555B5CB015DCBF8AC9E3E628E3469CFA2933847`
- **BPS Patch (`Alien Front Arcade v1.0 (AFO.cfl).bps`):** `148,292` bytes | Patch CRC32 `E93971EF`

## Changelog

- **v1.0:** Initial Nokia N-Gage release with endless 4-stage Arcade Mode, baked pixel fonts and UI art, restored 3D Alien Hovercraft and destroyed tank wrecks, 3D enemies, watertight arena collision welding, and Army Base ground repair.

## Technical Details

For the ARMv4 code cave layout, hook addresses, CFL3 archive expansion details, and PC recompilation repository, see [docs/internals.md](docs/internals.md) and [ONLYUSEmeFEET/alien-front-ngaged](https://github.com/ONLYUSEmeFEET/alien-front-ngaged).

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.
