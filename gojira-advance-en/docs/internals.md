# Gojira: Kaijuu Dairantou Advance (English): Technical Internals

This document covers the zero-ASM 4 MB ROM layout, palette remapping, verified checksums, and build command for `gojira-advance-en`.

## Pure 4 MB Zero-ASM Layout

- Fits entirely within the vanilla 4 MB `AG4J` ROM's unused trailing space (`0x3D2D00..0x3FFFFF`) with zero assembly hooks and zero gameplay changes.
- Ports the official 493-line English script and UI graphics from *Godzilla: Domination!* (USA) with Kiryu localization and USA script typo corrections (`OH THE MOON` -> `ON THE MOON`, `THE AFFECTS OF` -> `THE EFFECTS OF`, `MECHAGODZILA` -> `KIRYU`).
- Remaps translated `Press Start` and `Licensed by Nintendo` tiles and the English `GODZILLA` subtitle directly into the Japanese title screen's 256-color palette.

## Verified Checksums

| File | Size | CRC32 | MD5 | SHA-1 |
| :--- | ---: | :--- | :--- | :--- |
| **Target ROM** (`Gojira - Kaijuu Dairantou Advance (Japan).gba`) | `4,194,304 B` | `3157A4FC` | `F05F356FACB38A1C330FA3D80FF3BD28` | `985599E9F65D58D67170CA9AD3EB406C6ED25217` |
| **Patched ROM** (`Gojira Advance (English).gba`) | `4,194,304 B` | `19D36E69` | `87AC210CBB59ACA32E019B4297AB3A5C` | `D92E3C0599609B9F3E713314914C9D4705857E46` |
| **BPS Patch** (`Gojira Advance (English).bps`) | `120,373 B` | `2144DF1C` | N/A | N/A |

## Building from Source

```powershell
python gojira-advance-en/build_patch.py `
  --src "roms/Gojira - Kaijuu Dairantou Advance (Japan).gba" `
  --usa "roms/Godzilla - Domination! (USA).gba" `
  --out-rom "roms/Gojira Advance (English).gba" `
  --out-bps "gojira-advance-en/Gojira Advance (English).bps"
```
