# Patch Spec: Phase 2 Milestone 2C — Randomizer, Roguelike Permadeath & Live 3D Performance Modes

- **Project:** `alien-vs-predator-dx`
- **Target ROM:** `roms/Alien vs Predator (World).j64`, CRC32 `DC187F82`, 4 MiB → 6 MiB flat (`$800000..$DFFFFF`)
- **CPU / ISA:** Motorola 68000 (Big-Endian) + Atari Jaguar Tom GPU RISC
- **Status:** Implemented & Goldfish DIFF Verified (`v0.2-2c`, CRC32 `7D1A9BEF`) — ready for BigPEmu playtest

## 1. Goal
Deliver the Milestone 2C gameplay modes & live 3D GPU performance options, all toggleable via `dx_flags` in the contextual DX Options Menu (`*`) and persisted in the 128-byte EEPROM:
1. **`OPT_RANDOMIZER` (bit 9, `RANDOMIZER: ON / OFF`):** Softlock-proof deterministic seeded item & corpse-drop randomizer (using Xorshift16 seeded by `dx_active_seed ^ (AVP_CUR_LEVEL * $1021)`):
   - **Corpse/Locker Drops (`$00030A30`, Hook 16 at `$0000F846`):** Copies the active sublevel's corpse drop table from `(a0)` (`$00024546..$0002472B`, max 23 × 8 B = 184 B + 2 B `-1` sentinel) into scratch DRAM `$0004F100..$0004F1FF`, points `$00030A30.l` at `$0004F100`, Fisher-Yates shuffles `(item_class, item_param)` across all non-keycard slots (`item_class > 10`), and conditionally swaps verified Tier-0 starting-area pairs (Level 3: `c=$01` Card 1 ↔ `c=$0B` Shotgun; Level 14: `c=$08` Card 8 ↔ `c=$0F` Smartgun) based on RNG bit 0. Retail tables at `$00024546..$0002472B` are never mutated.
   - **Floor Pickups (called from Hook 8 `dx_seed_level_rng` at `$000153FA`, which runs right after `$014E66` `ObjLoad`):** Scans `AVP_OBJMAP` (`$00040AE0`, `4,096` words) to collect all 1-based object indices whose `obj->$2E` maps in `$0002445E` to a floor pickup (`item_class > 10 && != $FFFF`), then Fisher-Yates shuffles their `obj->$2E` (item IDs) in place. Works for Marine, Predator, and Alien with zero softlock risk (no security keycard `1..10` is ever moved behind a locked door).
2. **`OPT_ROGUELIKE` (bit 10, `PERMADEATH: ON / OFF`):** On true player death (`$0000C3D8`, Hook 15, only reached when `AVP_PLAYER_ENERGY == 0` AND no Alien cocoon respawn `$310CC`), if `OPT_ROGUELIKE` is ON and `tst.w $00030A60.l` is non-zero (died, not victory/escape), checks `$0004BF70` (`savegame`); if it points to one of the 3 EEPROM save slots (`$4BF88`, `$4BF9C`, or `$4BFB0`), zeroes all 20 bytes (5 longs) of that slot in `cartcopy`, clears `$0004BF70.l`, and calls `Write_EE` (`$00020212`) to permanently erase the save slot on the 93C46 EEPROM. Also updates Hook 6 (`dx_save_slot_seed`) to write `$4BF88 + slot * 20` into `$0004BF70` on slot saves so brand-new Roguelike games that were saved once also wipe cleanly on death.
3. **`PERF_COMPACT_VIEW` (bit 14, `COMPACT VW: ON / OFF`):** Live 3D GPU patch inside `dx_options_menu_v2` — toggles `Mod1` raycaster column loop bounds in DRAM (`$01975A`: `8C0E` `moveq #0, r14` ↔ `8FCE` `moveq #30, r14`; `$0197BA`: `0140` `320` ↔ `0122` `290`), casting `260` columns instead of `320` (**19% fewer rays & wall Blitter strips**).
4. **`PERF_DRAW_DIST` (bit 15, `SHORT DIST: ON / OFF`):** Live 3D GPU patch inside `dx_options_menu_v2` — toggles `Mod0` object far-clip (`$01961C`: `0800` `2048` ↔ `0400` `1024`, **50% tighter sprite draw distance**) AND `Mod1` wall lighting falloff (`$019A40`: `FFF0` `-16` ↔ `FFE0` `-32`, **2× faster darkness falloff**).
5. **Note on `PERF_2X_COLS` (bit 13):** Deferred/left off because `Mod1`'s wall Blitter uses 1-px vertical strips (`YADD1`, `outer=1` with no horizontal outer-step), so skipping columns without a custom GPU Blitter rewrite would leave 1-px vertical gaps.
6. **Title Logo Nudge:** Moves the `48×56` Jaguar RGB16 **DX** logo from `(256, 78)` to **`(208, 76)`** so it sits centered directly under `PREDATOR` (`X=153..312, Y=33..72`) with a clean 3–4 px gap.

## 2. Verified Facts

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | True Game Over exit at `$0000C3D8` (`42 B9 00 02 EF 3C`, `clr.l $2ef3c.l`) is jumped to from `$0000C276` only when `$310CC == 0` (not an Alien cocoon respawn). Player death sets `$30A60.w = #$FFFF` at `$0000C5D4` (cleared to `0` on cocoon respawn at `$0000C684`). | DRAM `0x043D8`, `0x04276`, `0x045D4` | `$0000C3D8` | Capstone disasm of `dram_008000.bin`. |
| F2 | Corpse/special item list pointer `$00030A30` is set at `$0000F846` (`23 C8 00 03 0A 30`, `move.l a0, $30a30.l`). Each level table at `$0002450A[level-1]` has `{ s16 tx, s16 ty, u16 item_class, u16 item_param }` records (max 23 items on Level 14 = 184 B) terminated by `s16 < 0`. `item_class 1..10` = Security Cards 1..10 (`$00F94C`). | DRAM `0x07846`, `0x1C50A` | `$0000F846`, `$0002450A` | Capstone disasm + full 15-level table dump. |
| F3 | Level load calls `$014E66` (`ObjLoad`) at `$0152C4`, then calls `$0153FA` (`RAND_SET`, our Hook 8) at `$0152E0`. `AVP_OBJMAP` (`$00040AE0`, `4,096` words) holds 1-based indices into `*(u32*)$0003E860` (`48` B/object, `$2E(obj)` = item ID indexing `$0002445E` `{ u16 class, u16 param }`). | DRAM `0x0D2C4`, `0x0D2E0`, `0x07870` | `$000153FA`, `$00040AE0`, `$0003E860` | Capstone disasm of `dram_008000.bin`. |
| F4 | GPU `Mod0` (`$019190..$019718`) & `Mod1` (`$019718..$01A1D8`) are loaded from DRAM by GPU `$F03000` every frame: `$01961A` = `980C 0800 0000` (`movei #2048, r12` far clip); `$019A3E` = `9800 FFF0 FFFF` (`movei #-16, r0` lighting falloff); `$01975A` = `8C0E` (`moveq #0, r14` start col); `$0197B8` = `9800 0140 0000` (`movei #320, r0` end col). | DRAM `0x1161A`, `0x1175A`, `0x117B8`, `0x11A3E` | `$0001961C`, `$0001975A`, `$000197BA`, `$00019A40` | Jaguar Tom GPU RISC disassembly of `dram_008000.bin`. |

## 3. Hook Sites & Cave Layout

| Hook # | DRAM Addr | Original Bytes | Replacement Bytes | Target | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 15 | `$0000C3D8` | `42B90002EF3C` (6 B) | `4EB900C00F80` (6 B) | `$00C00F80` | `dx_roguelike_death` — wipe active save slot in EEPROM on true death |
| 16 | `$0000F846` | `23C800030A30` (6 B) | `4EB900C01600` (6 B) | `$00C01600` | `dx_randomizer_corpses` — softlock-proof seeded corpse/keycard shuffle into `$4F100` |

### Cave Slots & Custom DRAM
- `$00C00B80..$00C00C7F` (`256 B`): Relocated DRAM patch table (**18 hooks = `256 B` exact!** — `232 + 12 + 12 = 256 B` including `00000000` terminator).
- `$00C00F80..$00C00FFF` (`128 B`): Hook 15 `dx_roguelike_death` (~84 B, right between `SLOT_TITLE_LOGO` `$C00EE0..$C00F7F` and `SLOT_CRY_LUTS` `$C01000..$C015FF`).
- `$00C01600..$00C01DFF` (`2,048 B`): Hook 16 `dx_randomizer_corpses` (`$00C01600`) + `dx_randomizer_floor` (`$00C01800`, called from Hook 8 `dx_seed_level_rng`).
- `$0004F100..$0004F2FF` (`512 B`, inside unreferenced `$04F000..$04FBF7` gap):
  - `$0004F100..$0004F1FF` (`256 B`): Shuffled corpse/keycard drop table copy (`$30A30` points here when `OPT_RANDOMIZER` is ON).
  - `$0004F200..$0004F2FF` (`256 B`): Temporary array of up to `128` 16-bit floor-pickup object indices during `dx_randomizer_floor`.

## 4. DX Options Menu (`*`, 12 Contextual Rows)
Adds the 4 Milestone 2C toggles cleanly to `dx_options_menu_v2` (`$00C01E00..$00C027FF`, `2,560 B` slot):
- Row 0: `ACID NERF: ON/OFF`
- Row 1: `DX HONOR: ON/OFF` *(Predator only)*
- Row 2: `1BTN CYC: ON/OFF` *(Marine & Predator only)*
- Row 3: `MAP MODE: FIX/ROT`
- Row 4: `FLOOR CLR: ON/OFF`
- Row 5: `ALIEN MAP: ON/OFF` *(Alien only)*
- Row 6: `RANDOMIZER: ON/OFF` *(bit 9, `$4F000` bit 1)*
- Row 7: `PERMADEATH: ON/OFF` *(bit 10, `$4F000` bit 2)*
- Row 8: `CAP: STOCK/15/20/UNCAP` *(bits 11–12)*
- Row 9: `COMPACT VW: ON/OFF` *(bit 14, `$4F000` bit 6)*
- Row 10: `SHORT DIST: ON/OFF` *(bit 15, `$4F000` bit 7)*
- Row 11: `SEED: XXXX` *(read-only)*

## 5. Review Log
| Date | Phase | Reviewer | Severity | Summary | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-11-29 | SPEC | ground_truth + hook_safety | Pass | 0 Blockers, 5 Warnings (`Write_EE` clobbers `d4`, apply GPU perf flags every frame, patch table 256/256 B exact). | All applied during implementation. |
| 2026-11-29 | DIFF | ground_truth + hook_safety | Pass | 0 Blockers on built ROM `7D1A9BEF`; all 18 hooks (`256/256 B`), `dx_roguelike_death`, `dx_randomizer_corpses`, `dx_randomizer_floor`, `dx_options_menu_v2c`, and nudged DX title logo `(208, 76)` verified with 0 overlaps. | Ready for BigPEmu playtest. |
