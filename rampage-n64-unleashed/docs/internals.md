# Rampage: World Tour Unleashed 64: Technical Internals

This document covers the MIPS R4300i payload layout, 32 KB SRAM PI DMA hooks, homebrew header bytes, survival-timer mechanics, and verified checksums for `rampage-n64-unleashed`.

## Hardware & Memory Architecture

- **Stock 4 MB N64 Compatible:** The entire MIPS R4300i custom payload fits inside a 16 KB cave (`0x803F0000..0x803F3FFF`) below the 4 MB RDRAM ceiling. No Expansion Pak is required.
- **Cartridge SRAM (32 KB):** Replaces Controller Pak routines with interrupt-safe 32 KB Cartridge SRAM PI DMA. Sets the N64 Advanced Homebrew Header (`0x34..0x37 = 01 01 01 FF`, `0x3C..0x3F = 45 44 45 30`) so EverDrive-64 X7, SummerCart64, Ares, mupen64plus-next, and Simple64 select 32 KB SRAM + Rumble Pak automatically.
- **Arcade Survival-Timer Scaling (`player + 0x2C`):** In vanilla, staying on one life for ~2m45s adds up to `+1.19 HP` flat bonus damage to every hit and carries across cities. `DMG SCALING` hooks this path for `VANILLA`, `PER CITY`, `MILD` (50%), and `OFF`.
- **Custom Monster Palettes & HUD Bars:** Slots `4-8` per monster patch body textures while preserving eyes, teeth, and claws verbatim, paired with custom RGB555 HUD health-bar fill and border colors.
- **Volume Defaults:** Fresh-boot SFX and Music volume initialize to `127` (`0x7F`).

## Verified Checksums

- **Clean Source ROM:** `Rampage - World Tour (USA).z64` (No-Intro big-endian `.z64`)
  - Size: `12,582,912` bytes (12 MB) | CRC32: `211119DD` | MD5: `4645672a0cf00ada9b5e37cfde8b024e` | SHA-1: `7a6c8758e67fd3da99e3420983c0d6df83e41c6b`
- **Patched Output ROM:** `Rampage - World Tour Unleashed 64.z64` (v1.1)
  - Size: `12,582,912` bytes (12 MB) | CRC32: `65FF9D53` | MD5: `cad55db47734433f879e6cb3569f1264` | SHA-1: `697655bf1832a33f7e815eedb2cfb92ee71ba79e`
  - N64 CIC-6102 Header CRC1 / CRC2: `4DE0F78E` / `1D2AE47F`
- **BPS Patch:** `Rampage - World Tour Unleashed 64 v1.1.bps` (`15,011` bytes, Patch CRC32: `2144DF1C`, round-trip verified)
