# Alien vs. Predator DX (v1.1)

An Atari Jaguar **6 MiB flat** (`.j64`, real-hardware compatible, BPS-only) quality-of-life, navigation, replayability, and performance overhaul of **Alien vs. Predator** by **AJ Ryan (@ONLYUSEmeFEET)**.

## Screenshots
| Title Screen (`DX`) | Main-Menu `DX OPTIONS` |
| :---: | :---: |
| ![Title Screen](screenshots/title_screen.png) | ![DX Options Menu](screenshots/dx_options_menu.png) |

| Marine – Compact "Turbo" Viewport + Randomizer | Predator – Per-Floor CRY Tinting + Fixed Automap |
| :---: | :---: |
| ![Marine Compact View](screenshots/marine_compact_view.png) | ![Predator Floor Colors and Automap](screenshots/predator_floor_colors_automap.png) |

### Real-BIOS Verification (`[BIOS] Atari Jaguar (World).j64` in JagMCP)
| Real-BIOS Boot – DX Title Screen | Real-BIOS Alien – `SEED: 0EA3` + Compact View + Automap |
| :---: | :---: |
| ![Real BIOS Title Screen](screenshots/real_bios_title_jagmcp.png) | ![Real BIOS Alien Seed and Compact View](screenshots/real_bios_alien_seed_jagmcp.png) |

## Features
- **Custom Title Screen DX Logo:** True-color Jaguar 16-bit RGB16 (`R5B5G6`) **DX** emblem revealed right alongside the title credits after the Predator intro animation.
- **Native Main-Menu `DX OPTIONS`:** Configure all 6 pre-run DX options (`RANDOMIZER`, `PERMADEATH`, `INF AMMO`, `MAP MODE`, `FLOOR CLR`, `FRAME CAP`) + `SAVE AND EXIT` on a single clean non-scrolling 7-row screen (`19`-px spacing) in AVP's native glowing menu font, persisted automatically to the stock 128-byte 93C46 EEPROM without breaking existing 3-slot save files.
- **Lean In-Game DX Options (`*`):** Toggle mid-run options (`MAP MODE`, `CAP`, `COMPACT VW`) and inspect your active `SEED: XXXX` anytime during gameplay (D-pad Up/Down to select, Left/Right/B/C to toggle, `*` to close & save; remembers your last cursor position).
- **Always-On Core QoL & Balance:**
  - **1-Button Cycling:** Keypad `0` cycles owned weapons (Marine & Predator); Keypad `#` cycles Predator Vision (`OFF → 5 retail modes → OFF`).
  - **Nerfed Acid Damage:** Reduces dead-Alien acid pool damage from `3 HP/frame` to `1 HP/frame`.
  - **Rebalanced Predator Honor:** `+1×` visible melee/ranged, `+0.5×` cloaked melee, `-0.25×` cloaked ranged.
  - **Alien Keep Automap:** Retain explored automap layout on same-sublevel Alien cocoon respawns.
  - **Safe Enemy Spawn Bubble:** Keeps random `RAND_SET` enemy spawns at least 15 tiles away from your starting position (with hang-proof fallback on tiny maps) so Predator and Alien don't spawn under immediate fire.
- **Navigation & Visuals (Toggleable):**
  - **Fixed North-Up Automap (`MAP MODE: FIX / ROT`):** Lock the built-in automap (Keypad `8`) to Fixed North-Up instead of spinning with the camera.
  - **Per-Floor Colored Corridor Walls (`FLOOR CLR`):** Clamped CRY chroma LUTs tint 3D corridor walls per sublevel on load while preserving lighting intensity and door/sign decals.
- **Replayability Modes (Main Menu):**
  - **Softlock-Proof Seeded Randomizer (`RANDOMIZER`):** Deterministic per-run 16-bit seed (saved per EEPROM slot, displayed as `SEED: XXXX` in-game) shuffles floor pickups and non-keycard corpse drops without ever softlocking security cards, guarantees the Marine's starting weapon spawn in front of the brig is always a seeded random Marine weapon (Shotgun, Pulse Rifle, Flamethrower, or Smartgun) with starting ammo, and upgrades Marine ammo drops into weapon + ammo drops (automatically refilling ammo if already owned) so you never starve for ammo on early floors.
  - **Roguelike Permadeath (`PERMADEATH`):** Permanently wipes your active EEPROM save slot on true death (ignores Alien cocoon respawns and victory).
  - **All Weapons + Infinite Ammo (`INF AMMO`):** Unlocks all 4 weapons at start and keeps weapon ammo topped up for Marine and Predator (auto-equipping the Marine's Shotgun on frame 1; Predator Medi-Comp healing stays finite; Alien unaffected).
- **Real-Hardware Performance & Polish Options:**
  - **Frame-Rate Cap (`FRAME CAP`):** Live `STOCK` (`12 FPS` NTSC / `12.5 FPS` PAL), `10 FPS` (`6`), `15 FPS` (`4`), or `UNCAP` (`2`) pacing via native `AVP_VBCOUNT`.
  - **Compact "Turbo" Viewport (`COMPACT VW`):** Narrows the 3D wall raycaster (`31..289`) and Jaguar Object Processor (`IWIDTH=64, XPOS=32`) for crisp pure-black sidebars and 20% savings on both GPU raycasting and OP bus bandwidth (with neutral CRY `BG=$8800` so Predator's HUD stays yellow).
  - **60 Hz Pause Latch (Always On):** Latches quick Pause button taps at 60 Hz during frame pacing so Pause never drops on real Jaguar hardware even at 10–12 FPS.

## Controls Quick Reference
- **Main Menu:** Select **`DX OPTIONS`** → Up/Down to navigate, Left/Right/A/B/C to toggle, `SAVE AND EXIT` (or `*`/`Option`) to save.
- **In-Game DX Options:** Press **`*`** to open/close; Up/Down to select; Left/Right/B/C to toggle.
- **1-Button Cycling:** **`0`** = cycle weapon; **`#`** = cycle Predator Vision.
- **Built-In Automap:** **`8`** (vanilla toggle).
- **Predator Heal:** Hold **`5`** (Medi-Comp).
- **Soft Reset:** Hold **`*` + `#`**.

## Changelog
- **v1.1:**
  - **New `INF AMMO` Mode (Main-Menu `DX OPTIONS`):** Unlocks all 4 starting weapons and infinite weapon ammo for Marine and Predator (Medi-Comp remains finite) while moving `COMPACT VW` (OFF by default) to the in-game `*` menu so Main-Menu `DX OPTIONS` stays a clean, spacious 7-row non-scrolling screen (`19`-px spacing).
  - **Accurate Real-Hardware `FRAME CAP` Presets:** Fixed `AVP_VBCOUNT` pacing to `STOCK` (`12` NTSC / `12.5` PAL), `10 FPS` (`6`), `15 FPS` (`4`), and `UNCAP` (`2`).
  - **Saturation-Protected `FLOOR CLR` Wall Signs:** Only tints neutral/low-saturation steel corridor pixels (`|C-8| <= 3, |R-8| <= 3`), keeping `CAFETERIA` / `ELEVATOR` signs, decals, and wall lights in crisp retail colors.
  - **60 Hz Race-Free Pause Latch:** Polls the Jaguar Pause button at 60 Hz inside gameplay `FlipScreen` so quick Pause taps never drop on real hardware at 10–12 FPS.
  - **Strict 68000 Bus Cleanliness:** Replaced `clr.w $F00058` with `move.w #0, $F00058` so write-only `BG` never incurs a 68000 dummy bus read.
- **v1.0.1:**
  - **Real Atari Jaguar BIOS / Hardware Boot Fix:** Re-signed the 651-byte Atari Jaguar RSA-519 / big-endian MD5 boot header (`0x0000..0x028A`) over the retail 4 MiB boot window (`$008002C0..$00C00000`) so the ROM boots cleanly past the Jaguar roar on real hardware and real-BIOS emulators with no red screen.
  - **Marine Randomizer Ammo Balance:** Upgraded Marine ammo-only corpse drops and floor ammo pickups (`$2445E` IDs `12/15/16/25`) into weapon + ammo drops (with Smartgun starting ammo increased to `40`), automatically refilling ammo if you already own that weapon.
- **v1.0:** Initial release.

## Verified Checksums
Apply [`Alien vs Predator DX v1.1.bps`](Alien%20vs%20Predator%20DX%20v1.1.bps) (`2,097,844` B, Patch CRC32 `639EAA57`) to a clean 4 MiB `.j64` ROM using [Flips](https://www.romhacking.net/utilities/1040/) or [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/).

| File | Size | CRC32 | MD5 | SHA-1 |
| :--- | :--- | :--- | :--- | :--- |
| **Source:** `Alien vs Predator (World).j64` | `4,194,304` B | `DC187F82` | `96BC77CFD1B2DF85B5E6AE05594E74B0` | `FD8C89250EBC1E403838B2E589D1F69E3FE2FE02` |
| **Patched:** `Alien vs Predator DX.j64` (v1.1) | `6,291,456` B | `CB34A5BB` | `C373825B475DCF51AF188F2D64865B5C` | `CAD1D7A7DFD71D1112E41342E135201482C01FDF` |

## Building from Source
Place the clean source ROM at `roms/Alien vs Predator (World).j64` and run:
```bash
python alien-vs-predator-dx/build_patch.py
```
