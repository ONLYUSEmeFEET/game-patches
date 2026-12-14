# Rampage: World Tour Unleashed (GBC): Technical Internals

This document covers SM83 assembly hooks, Bank 15 payload layout, WRAM variables, verified checksums, and build commands for `rampage-world-tour-unleashed`.

## ROM Hooks & Memory Map

- **Bank 15 Payload (`15:4000+`):** Houses the expanded main menu renderer, input loop, Bank 12 city-name reader trampoline (`$C680`, reading `$4601` into 32-byte ASCII buffer `$C6E0`), difficulty HP-delta scaler (`scale_hp_b15`), and stage progression logic (`stage_next_b15`).
- **WRAM Allocations:** `$CB6A` (`level_idx`, `0..133`), `$CB6B` (D-Pad auto-repeat timer), `$CB6C` (VBlank 2-half flush phase), `$D65A` (Difficulty: `0` Normal `1.0x`, `1` Hard `1.5x`, `2` Easy `0.5x`), `$D65B` (Skip World Tour flag).
- **Bank 00 Hooks:** `$0DCC` (stage progression -> `stage_next_b15`), `$2DDF..$2DF1` (new game init -> `new_game_init_b15`), and `$33DF` / `$3408` (HP damage delta -> `scale_hp_b15`).
- **Bank 0F & Bank 14 Hooks:** `0F:439A`, `0F:4406`, `0F:4418`, and `0F:491C` implement menu init, loop, and 2-half VBlank tile-row flushing. `14:5EDF` redirects `$D658` -> `$CB3D` so 2-player link-cable matches stay synchronized on Normal.

## Verified Checksums

- **Clean Source ROM:** `Rampage - World Tour (USA, Europe).gbc` (`524,288` bytes)
  - CRC32: `B029017F` | SHA-1: `5064f76557ce4235c8d1d4da7bac94e3af352126`
- **Patched Output ROM:** `Rampage - World Tour Unleashed.gbc` (`524,288` bytes)
  - CRC32: `1A39C67F` | SHA-1: `deba14ba151e48bae8c8024091539c93a4be4d5d`
- **IPS Patch:** `Rampage - World Tour Unleashed.ips` (`1,772` bytes)
  - SHA-256: `6400362c85db758c2519db7e916e8b22f48c3fc70f70c7b019dba209de0d1e34`

## Building from Source

```bash
python rampage-world-tour-unleashed/build_patch.py "roms/Rampage - World Tour gbc (USA, Europe).gbc" "rampage-world-tour-unleashed/Rampage - World Tour Unleashed.ips"
```
