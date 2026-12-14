# Godzilla: Domination! DX: Technical Internals

This document covers the `AG4J` 4 MB to 8 MB ROM expansion, exact fighter stat tables, hitbox frame remapping, verified checksums, and build instructions for `godzilla-domination-dx`.

## Roster Stat Table (Exact Fixed-Point Values)

| ID | Fighter | Base HP | Walk Speed | Role |
| :---: | :--- | :---: | :---: | :--- |
| `1` | **GODZILLA '03** | `71` | `0.875` | Balanced all-rounder |
| `2` | **KING GHIDORAH** | `71` | `1.000` | Balanced aerial bruiser |
| `3` | **RODAN** | `71` | `1.125` | Fast aerial striker |
| `4` | **KIRYU** | `71` | `0.750` | Armored brawler |
| `5` | **MOTHRA '03** | `71` | `1.000` | Agile flyer |
| `6` | **MEGALON** | `71` | `0.875` | Balanced grappler |
| `7` | **GODZILLA '99** | `67` | `0.9375` | Nimbler rushdown |
| `8` | **MECHA-GHIDORAH** | `77` | `0.90625` | Armored tank |
| `9` | **FIRE RODAN** | `65` | `1.21875` | Fastest glass cannon |
| `10` | **MECHAGODZILLA** | `76` | `0.71875` | Heavy artillery tank |
| `11` | **MOTHRA '92** | `68` | `1.0625` | Agile classic guardian |
| `12` | **MEGALON-01** | `68` | `0.9375` | Berserk rushdown tempo |

## Sprite & Hitbox Parity

- Classic USA monster animations (`Godzilla '99`, `Mechagodzilla`, `Mothra '92`) are frame-remapped 1-to-1 onto `AG4J` while preserving `AG4J`'s exact 24-byte hitboxes. See [`frame_mappings.md`](../frame_mappings.md).
- Mini Mecha-King Ghidorah includes 69 custom-shaded frames plus a dedicated 2P/3P/4P Shadow MKG portrait.
- All 12 fighters use non-colliding palettes, unique distressed Domination-font nameplates, and re-wrapped Connie Matsu Story Mode dialogue strings.

## Verified Checksums

- **Clean Source ROM:** `Gojira - Kaijuu Dairantou Advance (Japan).gba` (`AG4J`)
  - Size: `4,194,304` bytes (4 MB) | CRC32: `3157A4FC` | MD5: `f05f356facb38a1c330fa3d80ff3bd28` | SHA-1: `985599e9f65d58d67170ca9ad3eb406c6ed25217`
- **Patched Output ROM:** `Godzilla Domination DX.gba` (v1.0)
  - Size: `8,388,608` bytes (8 MB) | CRC32: `C5BA421E` | MD5: `830cb6143f01d350dfbee065d5c0eb0b` | SHA-1: `bbf82e33f25595a3f3d6855a10b8b5ceadb60c36`
- **BPS Patch:** `Godzilla Domination DX.bps` (Patch CRC32: `2144DF1C`, round-trip verified)

## Building from Source

Requires Python 3.12+ with `keystone-engine` and `Pillow`, plus both clean Japanese and USA source ROMs in `roms/`:

```bash
python godzilla-domination-dx/build_patch.py \
  --src "roms/Gojira - Kaijuu Dairantou Advance (Japan).gba" \
  --usa "roms/Godzilla - Domination! (USA).gba" \
  --out-rom "roms/Godzilla Domination DX.gba" \
  --out-bps "godzilla-domination-dx/Godzilla Domination DX.bps"
```
