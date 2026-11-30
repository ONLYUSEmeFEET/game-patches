# Alien vs. Predator DX (v1.0)

An Atari Jaguar **6 MiB flat** (`.j64`, real-hardware compatible, BPS-only) quality-of-life, navigation, replayability, and performance overhaul of **Alien vs. Predator** by **AJ Ryan (@ONLYUSEmeFEET)**.

## Screenshots
| Title Screen (`DX`) | Main-Menu `DX OPTIONS` |
| :---: | :---: |
| ![Title Screen](screenshots/title_screen.png) | ![DX Options Menu](screenshots/dx_options_menu.png) |

| Marine – Compact "Turbo" Viewport + Randomizer | Predator – Per-Floor CRY Tinting + Fixed Automap |
| :---: | :---: |
| ![Marine Compact View](screenshots/marine_compact_view.png) | ![Predator Floor Colors and Automap](screenshots/predator_floor_colors_automap.png) |

## Features
- **Custom Title Screen DX Logo:** True-color Jaguar 16-bit RGB16 (`R5B5G6`) **DX** emblem revealed right alongside the title credits after the Predator intro animation.
- **Native Main-Menu `DX OPTIONS`:** Configure all 6 toggleable DX options (`RANDOMIZER`, `PERMADEATH`, `MAP MODE`, `FLOOR CLR`, `FRAME CAP`, `COMPACT VW`) + `SAVE AND EXIT` on a single clean non-scrolling screen in AVP's native glowing menu font, persisted automatically to the stock 128-byte 93C46 EEPROM without breaking existing 3-slot save files.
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
  - **Softlock-Proof Seeded Randomizer (`RANDOMIZER`):** Deterministic per-run 16-bit seed (saved per EEPROM slot, displayed as `SEED: XXXX` in-game) shuffles floor pickups and non-keycard corpse drops without ever softlocking security cards, and guarantees the Marine's starting weapon spawn in front of the brig is always a seeded random Marine weapon (Shotgun, Pulse Rifle, Flamethrower, or Smartgun) with starting ammo.
  - **Roguelike Permadeath (`PERMADEATH`):** Permanently wipes your active EEPROM save slot on true death (ignores Alien cocoon respawns and victory).
- **Real-Hardware Performance Options:**
  - **Frame-Rate Cap (`FRAME CAP`):** Live `STOCK` / `15` / `20` / `UNCAP` pacing via native `AVP_VBCOUNT`.
  - **Compact "Turbo" Viewport (`COMPACT VW`):** Narrows the 3D wall raycaster (`31..289`) and Jaguar Object Processor (`IWIDTH=64, XPOS=32`) for crisp pure-black sidebars and 20% savings on both GPU raycasting and OP bus bandwidth (with neutral CRY `BG=$8800` so Predator's HUD stays yellow).

## Controls Quick Reference
- **Main Menu:** Select **`DX OPTIONS`** → Up/Down to navigate, Left/Right/A/B/C to toggle, `SAVE AND EXIT` (or `*`/`Option`) to save.
- **In-Game DX Options:** Press **`*`** to open/close; Up/Down to select; Left/Right/B/C to toggle.
- **1-Button Cycling:** **`0`** = cycle weapon; **`#`** = cycle Predator Vision.
- **Built-In Automap:** **`8`** (vanilla toggle).
- **Predator Heal:** Hold **`5`** (Medi-Comp).
- **Soft Reset:** Hold **`*` + `#`**.

## Verified Checksums
Apply [`Alien vs Predator DX v1.0.bps`](Alien%20vs%20Predator%20DX%20v1.0.bps) (`2,097,191` B, Patch CRC32 `055CA7F8`) to a clean 4 MiB `.j64` ROM using [Flips](https://www.romhacking.net/utilities/1040/) or [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/).

| File | Size | CRC32 | MD5 | SHA-1 |
| :--- | :--- | :--- | :--- | :--- |
| **Source:** `Alien vs Predator (World).j64` | `4,194,304` B | `DC187F82` | `96BC77CFD1B2DF85B5E6AE05594E74B0` | `FD8C89250EBC1E403838B2E589D1F69E3FE2FE02` |
| **Patched:** `Alien vs Predator DX.j64` (v1.0) | `6,291,456` B | `B42469C7` | `25D5748A9C37B746811E4DB3AE27704F` | `D7413CE578FCB4A506A4969A6807E5BBE89B63C4` |

## Building from Source
Place the clean source ROM at `roms/Alien vs Predator (World).j64` and run:
```bash
python alien-vs-predator-dx/build_patch.py
```
