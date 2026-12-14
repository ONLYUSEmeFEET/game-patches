# Tails Pocket Adventure: Technical Internals

This document covers TLCS-900/H assembly hooks, WRAM allocations, tile/OAM budgets, verified checksums, and build details for `tails-pocket-adventure`.

## Assembly, WRAM & Sprite Architecture (v3.4)

- **Cartridge Header:** Updates NGPC ROM header title (`0x24..0x2F`) to `TAILS POCKET`.
- **Flight & Fatigue System:** Uses a 300-frame (5.0-second) flight fatigue timer with a dedicated WRAM lock flag stored in verified-free WRAM (`0x006980..0x006984`, avoiding `xiz+0x3C` collisions) and engine control-lock guard (`xiz+0x40`). Active flight SFX cadence is 20 frames; tired sputter cadence is 36 frames.
- **Flight Sprite Set:** 4 active frames (`0x85..0x88`) + 2 closed-eye tired frames (`0x89..0x8A`), preserving frame `0x84` for looking up. Compact 233-tile footprint (reduced from 302) with SkyBlue/Black/DarkBlue 3-stack eyes.
- **Special Stage Conversion:** 5 behind-view Tails running sprites remapped across all 8 half-pipe angles and hurt frames (94 remapped metasprite pointers) with gameplay palette hooks at `0x1CA3B0` and `0x1CA7C6`.
- **Half-Pipe & Results Banners:** Rebuilt the Half-Pipe `TAILS GOT A CHAOS EMERALD!` OAM banner into 35 sprites so it stays safely under the NGPC 64-sprite OAM cap. Patched the Results Tally Scroll Plane BG tileset (`0x050464`) and tilemap (`0x056D52`).
- **Tornado Swap:** Patches both playable Scroll Plane 2 cockpit tiles (Sky Chase 5-1) and Ending OAM sprites with Sonic pilot art.

## Verified Checksums

- **Clean Source ROM:** `Sonic The Hedgehog - Pocket Adventure (World).ngc` (`2,097,152` bytes)
  - CRC32: `356F0849` | MD5: `B8A899AE2B0F1DFA0DB5417DE745A51E` | SHA-1: `3FE15D4374C4CA073AA0393FCFCAD0055BD345AB`
- **Patched Output ROM:** `Tails Pocket Adventure v3.4.ngc` (`2,097,152` bytes)
  - CRC32: `1480DCC5` | MD5: `F4A3E0F9A0018355A8A4D47288D74A39` | SHA-1: `FC0FEE953906D1416502377E159D556BF3E83A99`
- **BPS Patch:** `Tails Pocket Adventure v3.4.bps` (`19,992` bytes, Patch CRC32: `2144DF1C`)

## Building from Source

Assembled with Macro Assembler AS (`TLCS-900/H`) and Python BPS patchkit:

```bash
python tails-pocket-adventure/build_patch.py
```
