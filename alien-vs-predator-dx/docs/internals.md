# Alien vs. Predator DX: Technical Internals

This document covers the 6 MiB Atari Jaguar ROM expansion layout, 68000 hooks, hardware registers, EEPROM persistence, verified checksums, and build commands for `alien-vs-predator-dx`.

## ROM Expansion & Real-BIOS Boot Signing

- **ROM Format:** Expands the 4 MiB `.j64` ROM to a 6 MiB flat `.j64` (`6,291,456` bytes), BPS-only and real-hardware compatible.
- **Atari Jaguar RSA-519 / MD5 Boot Header (`0x0000..0x028A`):** Re-signed over the retail 4 MiB boot window (`$008002C0..$00C00000`) so real hardware and real-BIOS emulators boot past the Jaguar roar with no red screen.
- **Title Screen DX Logo:** True-color Jaguar 16-bit RGB16 (`R5B5G6`) emblem displayed alongside title credits after the Predator intro.

## EEPROM & Menu Architecture

- **93C46 EEPROM (128 bytes):** Persists all 6 Main-Menu DX options (`RANDOMIZER`, `PERMADEATH`, `INF AMMO`, `MAP MODE`, `FLOOR CLR`, `FRAME CAP`) plus per-slot 16-bit randomizer seeds (`SEED: XXXX`) without breaking existing 3-slot save files.
- **Main-Menu `DX OPTIONS`:** 7-row non-scrolling screen (`19`-px spacing) rendered in AVP's glowing menu font.
- **In-Game `*` Menu:** Toggles `MAP MODE`, `CAP`, and `COMPACT VW` and displays `SEED: XXXX`, remembering cursor position.

## Hardware Hooks & Tuning (v1.1)

- **Frame-Rate Cap (`AVP_VBCOUNT`):** `STOCK` (`12` FPS NTSC / `12.5` FPS PAL), `10 FPS` (`6`), `15 FPS` (`4`), and `UNCAP` (`2`).
- **Compact "Turbo" Viewport (`COMPACT VW`):** Narrows the 3D wall raycaster (`31..289`) and Jaguar Object Processor (`IWIDTH=64`, `XPOS=32`) for ~20% GPU raycasting and OP bus bandwidth savings, using neutral CRY `BG=$8800` so Predator's HUD stays yellow.
- **Saturation-Protected `FLOOR CLR`:** Tints only neutral/low-saturation steel corridor pixels (`|C-8| <= 3, |R-8| <= 3`) using clamped CRY chroma LUTs so signs, decals, and wall lights keep retail colors.
- **60 Hz Pause Latch & Bus Hygiene:** Polls Jaguar Pause at 60 Hz inside gameplay `FlipScreen`. Replaced `clr.w $F00058` with `move.w #0, $F00058` to eliminate dummy 68000 bus reads on write-only `BG`.
- **Balance & Randomizer Constants:** Acid damage reduced from `3 HP/frame` to `1 HP/frame`. Predator Honor multipliers: `+1x` visible melee/ranged, `+0.5x` cloaked melee, `-0.25x` cloaked ranged. Safe `RAND_SET` spawn bubble: 15 tiles minimum with hang-proof fallback. Marine ammo drops (`$2445E` IDs `12/15/16/25`) upgraded to weapon + ammo drops (Smartgun starts with 40 rounds).

## Verified Checksums

Patch file: `Alien vs Predator DX v1.1.bps` (`2,097,844` bytes, Patch CRC32 `639EAA57`).

| File | Size | CRC32 | MD5 | SHA-1 |
| :--- | :--- | :--- | :--- | :--- |
| **Source:** `Alien vs Predator (World).j64` | `4,194,304` B | `DC187F82` | `96BC77CFD1B2DF85B5E6AE05594E74B0` | `FD8C89250EBC1E403838B2E589D1F69E3FE2FE02` |
| **Patched:** `Alien vs Predator DX.j64` (v1.1) | `6,291,456` B | `CB34A5BB` | `C373825B475DCF51AF188F2D64865B5C` | `CAD1D7A7DFD71D1112E41342E135201482C01FDF` |

## Building from Source

Place the clean source ROM at `roms/Alien vs Predator (World).j64` and run:

```bash
python alien-vs-predator-dx/build_patch.py
```
