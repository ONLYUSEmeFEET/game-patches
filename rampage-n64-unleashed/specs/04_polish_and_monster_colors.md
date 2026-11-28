# Patch Spec: Spec 4 — Menu Polish, Title Branding & Extra Monster Colors

- **Project:** `rampage-world-tour-n64`
- **Target ROM:** `Rampage - World Tour (USA).z64` (12 MB / `0xC00000`, CRC32 `211119DD`)
- **Status:** Implemented (Goldfish DIFF-Verified — `ground_truth` PASS, `hook_safety` PASS; Live RetroArch Verified)
- **Depends On:** Specs 1–3 (`01_boot_dma_and_sram.md`, `02_custom_menu_and_city_select.md`, `03_gameplay_modifiers.md`, all Implemented & DIFF-Verified)

---

## 1. Objective & Scope

Polish the UI for our Cartridge SRAM architecture, add Main Menu `UNLEASHED` branding, and expand Monster Select colors:

1. **Skip Controller Pak Boot Warning Screen:** NOP the two boot warning calls in `FUN_8006180c` (`0x80061838`, `0x80061840`) so the game boots directly past the obsolete Rumble/Controller Pak warning screen.
2. **Scrub Controller Pak UI & Add Auto-Save Hint (Option B — 7-item Main Menu):**
   - Rename Main Menu slot 5 (`CONTROLLER PAK` @ `Y=199`) to **`SAVE / LOAD`** inside `g_main_menu_7[5]` (zero extra ROM hooks).
   - Add a clean two-line centered header on the Save/Load submenu (`"CARTRIDGE SRAM SAVE"` / `"ENABLE AUTO SAVE BELOW"`, `Y = 85 / 101`, `obj_id = 0x0438 / 0x0439`), cleaned up on exit.
3. **Main Menu `"UNLEASHED"` Branding:** Draw **`UNLEASHED`** at `X=278, Y=85` (`COLOR_SEL`, `obj_id = 0x0418`, aligned cleanly over the right column directly beneath `RAMPAGE / World Tour ™` and clear of `START GAME`) on the Main Menu only (drawn in `Cave_DrawMainItems`, killed in `Cave_CleanupMainItems`, keeping `©1997 Midway Games Inc.` intact on the Title Screen).
4. **9 Selectable Colors per Monster (`0..8`: 4 Vanilla + 5 New Themed Palettes):**
   - Expand Monster Select Up/Down (`FUN_80068604`) from `0..3` to `0..8` with live real-time preview.
   - Generate 15 deterministic 512-byte RGBA5551 palettes (5 themes × 3 monsters: **Toxic**, **Shadow**, **Arctic**, **Crimson**, **Golden**) directly from the clean ROM's 9 vanilla `.pal` files (`ROM 0x0FFCC0..0x100EBF`), preserving all invariant eye/teeth/claw indices verbatim.
   - Hook `FUN_80068714` to return custom palette pointers for indices `4..8` (with defensive clamp for `>= 9`), and hook `FUN_80030b90` HUD health-bar color lookups (`0x80030C10`, `0x80030C88`) with `andi ..., 3` so HUD bars never read out-of-bounds.

---

## 2. Cave Expansion & RDRAM Memory Map

Expand the shared code/rodata cave from `8 KB` to `16 KB` inside the verified 237.6 KB free ROM tail (`ROM 0xBC4985..0xC00000`) and existing 63.5 KB reserved RDRAM (`0x803F0000..0x803FFE00`):

| Region | Old (Specs 1–3) | New (Spec 4) | Notes |
|---|---|---|---|
| `ROM_CAVE_START..END` | `0xBC8000..0xBCA000` (8 KB) | `0xBC8000..0xBCC000` (16 KB) | `ROM_CAVE_SIZE = 0x4000` (fits signed 16-bit `addiu $a1, $zero, 0x4000` in `Boot_LoadPayload`) |
| `RAM_CAVE_CODE` | `0x803F0000..0x803F1FFF` | `0x803F0000..0x803F3FFF` (16 KB) | ~6.7 KB code/menu + 7.5 KB custom palettes = ~14.2 KB / 16 KB |
| `RAM_CAVE_BSS` / `RAM_UNLEASHED_OPTS` | `0x803F2000` | `0x803F4000` (16 B) | Zeroed at boot by `LoadCodeOverlay`; SRAM `+0x6BC` layout unchanged (100% backward-compatible) |
| `RAM_UNLEASHED_CURSOR` | `0x803F2010` | `0x803F4010` (`s16`) | Current row in Unleashed Submenu (`0..6`) |
| `RAM_SRAM_BUF` | `0x803F4000..0x803F47FF` | `0x803F6000..0x803F67FF` (2 KB) | 16-byte aligned SRAM DMA staging buffer |
| `RAM_CAVE_END` | `0x803FFE00` | `0x803FFE00` (unchanged) | 63.5 KB stock 4 MB safe |

---

## 3. Verified ROM Patch Sites & Byte Assertions

All addresses verified via Ghidra (`ghidra-re`) and Capstone against `roms/Rampage - World Tour (USA).z64` (`CPU = ROM + 0x7FFFF400`). None overlap any existing range in `allowed_ranges.json`.

| # | Function | CPU Range | ROM Range | Verified Original Bytes | Original Disassembly | Patched Behavior |
|---|---|---|---|---|---|---|
| S4-H1 | `FUN_8006180c` | `0x80061838..0x8006183B` | `0x062438..0x06243B` | `0C053D92` | `jal 0x8014f648` | `nop` (`00000000`) — skip boot warning init |
| S4-H2 | `FUN_8006180c` | `0x80061840..0x80061843` | `0x062440..0x062443` | `0C053CA0` | `jal 0x8014f280` | `nop` (`00000000`) — skip boot warning loop |
| S4-H3 | `FUN_80015a30` | `0x80015A58..0x80015A5F` | `0x016658..0x01665F` | `01D09821 2631972C` | `addu $s3, $t6, $s0; addiu $s1, $s1, -0x68d4` | `j Cave_SaveMenuDrawHint; nop` |
| S4-H4 | `FUN_8001599c` | `0x800159E0..0x800159E7` | `0x0165E0..0x0165E7` | `0C00BD9D 2404040A` | `jal 0x8002f674; addiu $a0, $zero, 0x40a` | `j Cave_SaveMenuCleanHint; nop` |
| S4-H5a | `FUN_80068604` | `0x80068628..0x8006862B` | `0x069228..0x06922B` | `24030003` | `addiu $v1, $zero, 3` | `addiu $v1, $zero, 8` (`24030008`) — wrap underflow to 8 |
| S4-H5b | `FUN_80068604` | `0x80068630..0x80068633` | `0x069230..0x069233` | `28610004` | `slti $at, $v1, 4` | `slti $at, $v1, 9` (`28610009`) — wrap overflow at 9 |
| S4-H6 | `FUN_80068714` | `0x8006874C..0x80068753` | `0x06934C..0x069353` | `000F7880 0003C080` | `sll $t7, $t7, 2; sll $t8, $v1, 2` | `j Cave_GetMonsterPalette; nop` |
| S4-H7 | `FUN_80030b90` | `0x80030C10..0x80030C17` | `0x031810..0x031817` | `8D0BFFFC 000350C0` | `lw $t3, -4($t0); sll $t2, $v1, 3` | `j Cave_HudBarColor1; nop` (`andi $t3, $t3, 3`) |
| S4-H8 | `FUN_80030b90` | `0x80030C88..0x80030C8F` | `0x031888..0x03188F` | `8D0FFFFC 000D70C0` | `lw $t7, -4($t0); sll $t6, $t5, 3` | `j Cave_HudBarColor2; nop` (`andi $t7, $t7, 3`) |

And widen `cave_rom_payload` in `allowed_ranges.json` from `0xBC8000..0xBC9FFF` → `0xBC8000..0xBCBFFF`.

---

## 4. Detailed Routine & Register Contracts

### 4.1 `Cave_SaveMenuDrawHint` (Target of S4-H3 @ `0x80015A58`)
- **Entry State:** `$s0..$s3`, `$ra` already saved by `FUN_80015a30` (`0x80015A30..0x80015A54`). `$s0 = 0x800796DC`, `$s1 = 0x80080000`, `$t6 = $a0 << 4`.
- **Logic:**
  1. Execute displaced `addu $s3, $t6, $s0` and `addiu $s1, $s1, -0x68D4` (`0x8007972C`) FIRST so `$s0, $s1, $s3` are callee-saved across `jal`!
  2. Call `DrawTextObj(txt_save_hint_1)` (`"CARTRIDGE SRAM SAVE"`, `X=200, Y=85`, `COLOR_SEL`, `FN_TEXT_CB_CENTERED`, `id=0x0438`).
  3. Call `DrawTextObj(txt_save_hint_2)` (`"ENABLE AUTO SAVE BELOW"`, `X=200, Y=101`, `COLOR_UNSEL`, `FN_TEXT_CB_CENTERED`, `id=0x0439`).
  4. `j 0x80015A60; nop` (enters the vanilla 5-item Save/Load draw loop with `$s0, $s1, $s3` intact!).

### 4.2 `Cave_SaveMenuCleanHint` (Target of S4-H4 @ `0x800159E0`)
- **Entry State:** `$s0, $s1, $ra` already saved by `FUN_8001599c`. Loop finished; about to kill `0x40A` and `0x40B`.
- **Logic:**
  1. Call `KillObjById(0x0438)`.
  2. Call `KillObjById(0x0439)`.
  3. Execute displaced `jal 0x8002f674; addiu $a0, $zero, 0x040A`.
  4. `j 0x800159E8; nop`.

### 4.3 Main Menu `"UNLEASHED"` Brand & `"SAVE / LOAD"` Slot 5
- Inside `g_main_menu_7[5]` (`menu_payload.py`): replace `sel`/`unsel` pointers with `txt_main_saveload_sel` / `txt_main_saveload_unsel` (`"SAVE / LOAD"`, `X=60, Y=199`, `id=0x0415/0x0414`). Handler (`0x80012C24`) and IDs stay identical!
- Inside `Cave_DrawMainItems`: after the 7-item loop finishes, call `DrawTextObj(txt_main_brand_unleashed)` (`"UNLEASHED"`, `X=278, Y=85`, `COLOR_SEL`, `FN_TEXT_CB_CENTERED`, `id=0x0418`), then `j 0x80012D00; nop`.
- Inside `Cave_CleanupMainItems`: after the 7-item cleanup loop finishes, call `KillObjById(0x0418)`, then `j 0x80012ED4; nop`.
- All custom `TextObj`s include the `0x01000000` non-pointer sentinel word (`FUN_80000fe4` guard).

### 4.4 `Cave_GetMonsterPalette` (Target of S4-H6 @ `0x8006874C`)
- **Entry State:** Leaf function `FUN_80068714(default_pal $a0, unused $a1, monster_id $a2, player_slot $a3)`. At `0x8006874C`: `$a0 = default_pal`, `$a2 ∈ {0, 1, 2}` (George/Lizzie/Ralph), `$v1 = color_idx` (guaranteed `!= 0`), `$t7 = $a2 * 3`.
- **Registers Clobbered:** `$v0`, `$t0`, `$t1`, `$t7`, `$t8`, `$at`. Leaf routine (no stack frame).
- **Logic:**
  1. If `$v1 < 4` (`sltiu $at, $v1, 4; beqz $at, gmp_custom`):
     - Execute displaced `sll $t7, $t7, 2; sll $t8, $v1, 2; j 0x80068754; nop`.
  2. `gmp_custom:`
     - Defensive bounds check: if `$v1 >= 9` (`sltiu $at, $v1, 9; beqz $at, gmp_default`) or `$a2 >= 3` (`sltiu $at, $a2, 3; beqz $at, gmp_default`): return `$v0 = $a0` (`jr $ra; move $v0, $a0`).
     - Compute `slot = $a2 * 5 + ($v1 - 4)`:
       - `sll $t0, $a2, 2; addu $t0, $t0, $a2` (`$a2 * 5`)
       - `addiu $t1, $v1, -4; addu $t0, $t0, $t1` (`0..14`)
       - `sll $t0, $t0, 9` (`* 512` bytes per RGBA5551 palette)
     - `la $v0, g_custom_monster_pals; addu $v0, $v0, $t0; jr $ra; nop`.

### 4.5 `Cave_HudBarColor1` & `Cave_HudBarColor2` (Targets of S4-H7 @ `0x80030C10`, S4-H8 @ `0x80030C88`)
- `Cave_HudBarColor1`: `lw $t3, -4($t0); andi $t3, $t3, 3; sll $t2, $v1, 3; j 0x80030C18; nop`.
- `Cave_HudBarColor2`: `lw $t7, -4($t0); andi $t7, $t7, 3; sll $t6, $t5, 3; j 0x80030C90; nop`.
- Both preserve all live registers (`$t0, $v1, $s0, $t1, $t5, $ra, $sp`) and prevent out-of-bounds reads in the 4-entry HUD health-bar tables (`0x8007B6F0`, `0x8007B708`).

### 4.6 Deterministic Palette Generator (`src/palette_data.py`)
- Reads the 9 vanilla 512-byte RGBA5551 `.pal` files directly from `clean_rom`:
  - George: `0x0FFCC0` (`g1`), `0x0FFEC0` (`g2`), `0x1000C0` (`g3`)
  - Lizzie: `0x1002C0` (`l1`), `0x1004C0` (`l2`), `0x1006C0` (`l3`)
  - Ralph:  `0x1008C0` (`r1`), `0x100AC0` (`r2`), `0x100CC0` (`r3`)
- For each monster, index `0` is forced `0x0000` (matching `FUN_80068648`). Any index `i ∈ 1..255` where `p1[i] == p2[i] == p3[i]` (eyes, teeth, claws, tongue) is preserved verbatim.
- Varying (body/fur/scale) indices are remapped by luminance (`L = 0.299R + 0.587G + 0.114B`) onto 5 high-contrast RGBA5551 color ramps (Toxic Purple/Lime, Shadow Obsidian, Arctic Ice, Crimson Inferno, Golden Royal) with alpha bit `1`, emitting `15 × 512 = 7,680` bytes aligned to 16 bytes at `g_custom_monster_pals`.
- `build_patch.py` also renders a `4x` visual swatch preview PNG of all 9 vanilla + 15 custom palettes into scratch for visual inspection via `read_file`.

---

## 5. Risks & Edge Cases

1. **`CPak_PackSaveGame` / `CPak_UnpackSaveGame` (`0x800171D8` / `0x80017430`):** Saves `0x80085B1C..0x80085B24` as 3 `u8` bytes (values `0..8` fit cleanly in `u8` with zero overflow!). On load, `Cave_GetMonsterPalette` defensively clamps `>= 9` to default palette.
2. **Cave size:** `~6.7 KB` code/menu + `7.5 KB` palettes = `~14.2 KB / 16 KB` (`~1.8 KB` headroom). `Boot_LoadPayload` uses `addiu $a1, $zero, 0x4000` (signed 16-bit safe, `< 0x8000`).
3. **Object IDs:** `0x0418` (`UNLEASHED` Main Menu brand) and `0x0438..0x0439` (Save/Load SRAM/Auto-Save hint) are verified unused by vanilla (`<= 0x0415`) and Specs 2–3 (`0x0416..0x0417`, `0x0420..0x0435`).
4. **Boot warning skip:** Tested live in RetroArch (`mupen64plus_next_libretro.dll`) — boots cleanly through Copyright (`0x110`) → Title (`0x120`) → Main Menu (`0x130`).

---

## 6. QA & Verification Plan

1. **Automated Build Checks:** `python rampage-world-tour-n64/build_patch.py` passes clean ROM CRC32, all byte assertions (`S4-H1..H8` + Specs 1–3), Capstone round-trip verification, `verify_diff` (`0` unauthorized bytes), CIC-6102 CRC1/CRC2, and BPS round-trip.
2. **Visual Verification (RetroArch + Swatch Preview):**
   - Inspect `4x` palette swatch preview PNG via `read_file` to verify distinct, clean color ramps and preserved eyes/teeth/claws.
   - Boot patched ROM in RetroArch (`mupen64plus_next_libretro.dll`), capture live screenshots of:
     - Instant boot past Controller Pak warning screen
     - Main Menu showing `UNLEASHED` below `World Tour` and `SAVE / LOAD` in slot 5
     - Save/Load submenu showing `CARTRIDGE SRAM SAVE` / `ENABLE AUTO SAVE BELOW`
     - Monster Select cycling all 9 colors (`0..8`) with live preview + in-game HUD bar safety.
