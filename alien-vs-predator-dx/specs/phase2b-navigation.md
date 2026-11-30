# Patch Spec: Phase 2 Milestone 2B (Revised) — Built-In Automap Fixed North-Up, Floor CRY Tinting, Alien Keep Map & 15-Tile Safe Spawn

- **Project:** `alien-vs-predator-dx`
- **Target ROM:** `roms/Alien vs Predator (World).j64`, CRC32 `DC187F82`, size `4,194,304` bytes (`0x400000`) → expanded to `6,291,456` bytes (`0x600000`, 6 MiB flat)
- **CPU / ISA:** Motorola 68000 (Big-Endian) + Atari Jaguar Tom GPU / Object Processor / Jerry DSP
- **Address mapping:**
  - Cartridge ROM: `CPU = 0x00800000 + file_offset` (base `$800000..$BFFFFF`, expansion cave `$C00000..$DFFFFF`)
  - Unpacked 68000 DRAM binary: `DRAM $00008000..$0002EE57` (`159,320` bytes); `dram_offset = cpu_addr - 0x008000`.
- **Status:** Implemented & Goldfish DIFF Verified (`v0.2-2b`, CRC32 `2642396C`) — ready for BigPEmu playtest

## 1. Goal
Deliver the user-revised Milestone 2B navigation & spawn improvements cleanly on real Atari Jaguar hardware, all toggleable via `dx_flags` in the contextual in-game DX Options Menu (`*`) and persisted in the 128-byte EEPROM:
1. **`OPT_MAP_FIXED` (bit 2, `MAP MODE: FIX / ROT`):** Locks the **built-in retail automap** (`$01350C`) to Fixed North-Up (`sin(0) = $00000000`, `cos(0) = $00007FFF` passed to GPU mailbox `$7F84`/`$7F88`) instead of rotating with the player's facing angle.
2. **`OPT_FLOOR_COLORS` (bit 3, `FLOOR CLR: ON / OFF`):** Per-floor colored walls — tints 3D corridor wall panels (`128×128` 16-bit CRY) on sublevel load via our 6×256-byte CRY chroma LUTs (`$00C01000`, preserving `Y` intensity/lighting and leaving door/sign decals untinted), AND passes the sublevel's CRY wall color directly into the built-in automap GPU mailbox `$7F94.w` without mutating `$000310D6.l`.
3. **`OPT_ALIEN_KEEP_MAP` (bit 8, `ALIEN MAP: ON / OFF`, Alien-only):** Aliens retain their explored built-in automap (`$000310E0..$000390DF`) when respawning at a cocoon (`$000310CC != 0`) on the **same sublevel** (`AVP_CUR_LEVEL == dx_map_level`), instead of having `ResetMap` wipe it.
4. **Upgraded Safe Enemy Spawn Bubble (Hook 10, always-on):** Triples the safe spawn radius in `RAND_SET` (`$015450`) from `5` tiles to **`15` tiles** (`|dx| <= 15` and `|dy| <= 15`, a `31×31` tile buffer) so Marines/enemies never spawn within gun/flamethrower/aggro range of the Alien or Predator. Includes a hang-proof retry cap (`dx_spawn_tries` at `$0004F00C.w`: `< 64` tries uses 15-tile radius, `64..127` falls back to 5-tile radius, `>= 128` accepts any valid tile).
5. **Streamlined Contextual DX Options Menu (`*`, 8 rows):** Removes the cut OP minimap/color-map/compass rows (`MINIMAP`, `COLOR MAP`, `COMPASS`), leaving a clean 8-row contextual menu: `ACID NERF`, `DX HONOR` (Predator), `1BTN CYC` (Marine/Predator), `MAP MODE: FIX/ROT`, `FLOOR CLR`, `ALIEN MAP` (Alien), `CAP`, `SEED`.

**Explicitly Removed per User Feedback:** Custom OP minimap (`OPT_MINIMAP`), OP color map (`OPT_COLOR_MAP`), OP compass (`OPT_COMPASS_HUD`), VBlank OP splice (`$00C9C4`), and `$0004F100..$0004F917` minimap buffer/OP descriptor.

## 2. Verified Facts

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | `ResetMap` (`$000134F8..$0001350A`) clears the 32 KB automap at `$000310E0` (`22 7C 00 03 10 E0 20 3C 00 00 80 00 4E B9 00 00 8D 8A 4E 75`). Alien cocoon respawn sets `$000310CC.w = #$FFFF` at `$0000C690` and clears it at `$0000C66A`. | DRAM `0x0B4F8` | `$000134F8` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F2 | Wall panel loader (`$0000F240..$0000F320`) loads `128×128` 16-bit CRY panels (`16,384` px) into `(a1)`. Cache check at `$0000F262..$0000F26B` (`B0 3C 00 80 67 04 B0 11 67 22`); plain walls at `$0000F286..$0000F28D` (`3F 00 61 00 CA BA 30 1F`); composite walls at `$0000F2EE..$0000F2F5` (`2F 08 61 00 CA 52 20 5F`). | DRAM `0x07262`, `0x07286`, `0x072EE` | `$0000F262`, `$0000F286`, `$0000F2EE` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F3 | Built-in automap (`$0001350C..$0001359E`) populates the Tom GPU mailbox at `$00013536..$0001355D` (40 B): `$2F1AC.l -> $7F84.w` (`sin(angle)`), `$2F1B0.l -> $7F88.w` (`cos(angle)`), `$2F1A8.l -> $7F8C.w` (framebuffer), `$2F550.l -> $7F90.w` (map ptr), `$310D6.l -> $7F94.w` (automap wall color). | DRAM `0x0B536..0x0B55D` | `$00013536..$0001355D` | Capstone disasm of `dram_008000.bin`. |
| F4 | Retail trig functions `$0000C702` (`cos`) and `$0000C706` (`sin`) look up `u16` in ROM `$815000` (`sin(0) = $0000`, `cos(0) = $FFFF`) and execute `asr.l #1, d0` (`$00C730`). Therefore `sin(0) = $00000000` and `cos(0) = $00007FFF`. | ROM `0x015000`, DRAM `0x04702..0x04740` | `$0000C702..$0000C740` | Capstone disasm + ROM byte check. |
| F5 | `RAND_SET` (`$000153FA..$00015476`) calls `$00017258` with candidate tile `(d2=x, d1=y)`, then checks `tst.w $00042AE0.l` (`4A 79 00 04 2A E0`) at `$00015450` and loops back to `$00015426` on `bne.b $15426`. | DRAM `0x0D3FA..0x0D476` | `$000153FA..$00015476` | Capstone disasm of `dram_008000.bin`. |

## 3. Hook Sites

| Hook # | DRAM Addr | Original Bytes | Replacement Bytes | Target | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 9 (reloc) | `$0000C576` | `4EB90000F7AE4EB900015478` (12 B) | `4EB900C01E004E714E714E71` (12 B) | `$00C01E00` | Streamlined 8-row contextual DX Options Menu (`dx_options_menu_v2`) |
| 10 (upd) | `$00015450` | `4A7900042AE0` (6 B) | `4EB900C00B00` (6 B) | `$00C00B00` | Upgraded 15-tile safe enemy spawn bubble with 64/128-try fallback (`dx_safe_spawn`) |
| 11 | `$000134F8` | `227C000310E0` (6 B) | `4EF900C00C80` (6 B) | `$00C00C80` | `dx_alien_keep_map` — skip `ResetMap` on same-sublevel Alien cocoon respawn |
| 12A | `$0000F262` | `B03C00806704B0116722` (10 B) | `4EF900C00CE04E714E71` (10 B) | `$00C00CE0` | `dx_floor_tint_12a` — wall panel cache bypass |
| 12B | `$0000F286` | `3F006100CABA301F` (8 B) | `4EB900C00D204E71` (8 B) | `$00C00D20` | `dx_floor_tint_12b` — tint plain wall panel after `$BD44` |
| 12C | `$0000F2EE` | `2F086100CA52205F` (8 B) | `4EB900C00D404E71` (8 B) | `$00C00D40` | `dx_floor_tint_12c` — tint composite wall panel after `$BD44` |
| 13 (rev) | `$00013536` | `21F90002F1AC7F84` (8 B) | `4EB900C00DE06020` (8 B) | `$00C00DE0` | `dx_automap_hook` — Fixed North-Up (`$7F84=0`, `$7F88=$7FFF`) + Floor-Colored automap walls (`$7F94`), then `bra.s $01355E` |

*(Note: `$013536`: `4EB9 00C0 0DE0` is 6 bytes at `$013536..$01353B`; `60 20` is `bra.s $01355E` at `$01353C..$01353D` since `$01353E + $20 = $01355E`, skipping the bypassed retail mailbox writes `$01353E..$01355D`.)*

## 4. Custom DRAM & Cave Layout

### Custom DRAM (`$0004F000..$0004F07F`, 128 B total)
- `$0004F000` (`u16`): `dx_flags`
- `$0004F002..$0004F00B`: Phase 2A menu/seed/vbcount vars
- `$0004F00C` (`u16`): `dx_spawn_tries` (retry counter for 15-tile safe spawn fallback)
- `$0004F00E` (`u16`): `dx_map_level` (sublevel ID of retained Alien automap)
- `$0004F010` (`u8`): `dx_panels_tinted` (`1` once wall panels are tinted, forces cache bypass on reload)
- `$0004F020..$0004F07F`: DX Options 3-line HUD message struct + Pascal string buffers

### Cave Slots (`$00C00B00..$00C027FF`)
- `$00C00B00..$00C00B7F` (`128 B`): Hook 10 `dx_safe_spawn` (15-tile radius + 64/128-try fallback)
- `$00C00B80..$00C00C7F` (`256 B`): Relocated DRAM patch table (15 hooks)
- `$00C00C80..$00C00CDF` (`96 B`): Hook 11 `dx_alien_keep_map`
- `$00C00CE0..$00C00DDF` (`256 B`): Hooks 12A/12B/12C + `dx_tint_wall_panel`
- `$00C00DE0..$00C00EDF` (`256 B`): Hook 13 `dx_automap_hook` + 12-byte inline `sublevel_cry` table
- `$00C01000..$00C015FF` (`1,536 B`): `dx_cry_luts`
- `$00C01E00..$00C027FF` (`2,560 B`): Streamlined 8-row `dx_options_menu_v2`
- *(`$00C01600..$00C01DFF` is now free space!)*

## 5. Routine Safety Details
- **`dx_automap_hook` (`$00C00DE0`):** Saves/restores `d0-d1/a0` via `movem.l`. Writes `$7F84.w`/`$7F88.w` (either `0`/`$7FFF` when bit 2 `OPT_MAP_FIXED` is set, or `$2F1AC.l`/`$2F1B0.l` otherwise), `$7F8C.w` (`$2F1A8.l`), `$7F90.w` (`$2F550.l`), and `$7F94.w` (sublevel CRY wall color duplicated in both halves of `d0.l` when bit 3 `OPT_FLOOR_COLORS` is set and `AVP_CUR_LEVEL != 0`, else `$310D6.l`). Returns to `$01353C: bra.s $01355E`.
- **`dx_safe_spawn` (`$00C00B00`):** Preserves all registers (`d0/d3` via `movem.l`, which does NOT affect CCR!). First checks `tst.w $00042AE0.l`; if non-zero (wall/occupied), returns immediately with `Z=0` (without incrementing `dx_spawn_tries`). If valid tile (`Z=1`), checks `dx_spawn_tries`:
  - `< 64`: `radius = 15`
  - `64..127`: `radius = 5`
  - `>= 128`: accept immediately (`clr.w dx_spawn_tries`, return `Z=1`)
  If `|d2 - AVP_X_POS_TILE| <= radius` AND `|d1 - AVP_Y_POS_TILE| <= radius`: `addq.w #1, dx_spawn_tries`, restore regs, `ori #$00, ccr` / return with `Z=0` (using a non-zero `tst.w` after `movem.l`!). Otherwise `clr.w dx_spawn_tries`, restore regs, return with `Z=1` (`tst.w` of zero or `cmp`!).
  *(Specifically: save `d0/d3` via `movem.l`, compute `d3 = 0` (accept) or `1` (reject), pop `d0`? Even cleaner: compute result in `d0`, restore `d3` only, or use `tst.b` on a flag — wait: `d0` is clobbered at `$015464: move.w d6, d0` and at `$015428: jsr $f6a2`! So `d0` is dead on BOTH branches after `$015456`! Saving only `d3` and returning via `tst.w d0` is 100% safe and CCR-exact!)*

## 6. Review Log
| Date | Phase | Reviewer | Severity | Summary | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-11-29 | SPEC (rev) | ground_truth + hook_safety | Approved | 0 Blockers, 3 Warnings (remove obsolete `$4F016` boot write, sync `PROJECT_CONTEXT.md`). | All applied during implementation. |
| 2026-11-29 | DIFF (rev) | ground_truth + hook_safety | Pass | 0 Blockers on built ROM `2642396C` (`dx_automap_hook`, 15-tile `dx_safe_spawn`, 8-row `dx_options_menu_v2`, `$C01600..$C01DFF` freed). | Ready for BigPEmu playtest. |
| 2026-11-29 | Playtest | User | Blocker | Hard crash when enabling automap with `FLOOR CLR: ON` — `$000310D6.l` (`$7F94.w`) is actually a pointer to an 8-byte viewport rect (`$24EDE`/`$24EE6`/`$24EEE`), NOT a CRY color, so GPU bus-faulted dereferencing a CRY value. | **Fix:** Restricted Hook 13 (`$013536 -> $00C00DE0`, `bra.s $013546`) strictly to `$7F84`/`$7F88` (`sin`/`cos`), leaving `$7F8C`/`$7F90`/`$7F94` untouched; also added D-pad Left/Right toggle support in `dx_options_menu_v2`. Rebuilt `CRC32=116CE91F`. |
