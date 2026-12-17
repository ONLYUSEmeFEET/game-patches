# Alien vs. Predator DX (v1.1)

An enhanced version of the 1994 Atari Jaguar game *Alien vs. Predator*. It adds a native DX Options menu, single-button cycling, fixed automap and floor-tinted corridors, frame-rate and viewport options, and new replay modes.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_screen.png" alt="Alien vs. Predator DX Title Screen">
</p>

## Screenshots

| Main Menu DX Options | Marine Compact Viewport and Randomizer |
| :---: | :---: |
| ![DX Options Menu](screenshots/dx_options_menu.png) | ![Marine Compact View](screenshots/marine_compact_view.png) |

| Predator Per-Floor Wall Tinting and Fixed Automap | Real-BIOS Boot Verification (Seeded Alien Run) |
| :---: | :---: |
| ![Predator Floor Colors and Automap](screenshots/predator_floor_colors_automap.png) | ![Real BIOS Alien Seed and Compact View](screenshots/real_bios_alien_seed_jagmcp.png) |

## What's New in DX

- **Main-Menu and In-Game DX Options:** Configure pre-run options (`RANDOMIZER`, `PERMADEATH`, `INF AMMO`, `MAP MODE`, `FLOOR CLR`, `FRAME CAP`) right from the Title Screen without breaking your 3 save slots. Press `*` during gameplay to inspect your run seed and toggle `MAP MODE`, `CAP`, and `COMPACT VW` mid-run.
- **Fixed North-Up Automap and Per-Floor Wall Tinting:** Lock the built-in automap (Keypad `8`) to Fixed North-Up instead of rotating with your camera. Turn on `FLOOR CLR` to tint steel corridor walls per sublevel while keeping door signs and wall decals in original colors.
- **One-Button Cycling:** Press Keypad `0` to cycle owned weapons as the Marine or Predator. Press Keypad `#` to cycle through all 5 Predator vision modes and off.
- **Seeded Randomizer:** Each new run saves a deterministic random seed to your cartridge slot and shuffles floor pickups and non-keycard corpse drops. Security cards never softlock. The Marine always starts with a random weapon in front of the brig, and ammo pickups upgrade into weapon-plus-ammo drops.
- **Roguelike Permadeath and Infinite Ammo:** Turn on `PERMADEATH` to wipe your active save slot on a true death (Alien cocoon respawns do not wipe your slot). Turn on `INF AMMO` to start with all 4 weapons and infinite weapon ammo for Marine and Predator (Predator Medi-Comp healing remains finite).
- **Frame-Rate Cap and Compact Viewport:** Switch between Stock frame pacing, 10 FPS, 15 FPS, or Uncapped frame rates. Toggle `COMPACT VW` in-game to narrow the 3D viewport with clean black sidebars for faster performance on real Jaguar hardware.
- **Balance and Real-Hardware Polish:** Acid pools deal one-third their original chip damage. Predator Honor rewards are rebalanced for cloaked and uncloaked kills. Aliens keep explored automap progress when respawning in the same sublevel. Random enemy spawns stay safely away from your starting tile, and Pause taps are latched reliably on real hardware.

## How to Play

*Note: No game files are included here. You need your own clean copy of the original Atari Jaguar Alien vs. Predator ROM.*

1. Download [`Alien vs Predator DX v1.1.bps`](Alien%20vs%20Predator%20DX%20v1.1.bps) from this folder.
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser or launch [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
3. Load the `.bps` patch and your clean *Alien vs. Predator* `.j64` ROM to generate the patched output file.
4. Play the patched ROM in **BigPEmu** or load it onto a **Jaguar GameDrive** flashcart.

## Good to Know

- **Quick Controls:** Press `*` in-game for DX Options, `0` to cycle weapons, `#` to cycle Predator Vision, `8` for the automap, `5` to heal as Predator, and `*` + `#` to soft reset.
- The patched ROM boots cleanly past the Atari Jaguar roar on real hardware and real-BIOS emulators.

## Technical Details

For 68000 assembly notes, 6 MiB flat ROM layout, Jaguar RSA boot header re-signing, EEPROM storage, verified checksums, and build commands, read [`docs/internals.md`](docs/internals.md).

---

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity. Tested on BigPEmu and original Atari Jaguar hardware.
