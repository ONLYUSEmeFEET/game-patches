# Patch Spec: Spec 5 — Title Branding, Rumble Pak Prompt Removal, Damage Scaling & Media-Inspired Palettes

- **Project:** `rampage-world-tour-n64`
- **Target ROM:** `Rampage - World Tour (USA).z64` (12 MB / `0xC00000`, CRC32 `211119DD`)
- **Status:** Implemented (Goldfish DIFF-Verified — `ground_truth` PASS, `hook_safety` PASS; Live RetroArch Verified)
- **Depends On:** Specs 1–4 (`01_boot_dma_and_sram.md` .. `04_polish_and_monster_colors.md`, all Implemented & DIFF-Verified)

---

## 1. Objective & Scope

1. **Move `"UNLEASHED"` Branding to Title Screen (Non-Blinking Solid Yellow):**
   - Remove the blinking blue `"UNLEASHED"` text (`txt_main_brand_unleashed`, `id=0x0418`) from the Main Menu (`Cave_DrawMainItems` / `Cave_CleanupMainItems`).
   - Hook `FUN_80011b80` (Title Screen draw) at `0x80011BF8` to draw **`UNLEASHED`** centered at `(200, 92)` in solid yellow (`COLOR_UNSEL = 0x0053`, `FN_TEXT_CB_CENTERED`, `obj_id = 0x0000`) directly below `RAMPAGE / World Tour` (`Y=50 / 70`). Because `obj_id = 0x0000` matches `RAMP`, `AGE`, `World Tour`, `©1997`, and `Midway Games Inc.`, vanilla Title Screen teardown cleans it up automatically.
2. **Remove Blinking `"to use a rumble pak, insert it now"` Prompts:**
   - Patch `FUN_80038384` @ `0x8003840C` (`beq $v0, $at, 0x80038450` → `b 0x80038450`) to skip the Day 1 city intro Rumble Pak prompt (`uRam800bfe96 = 5; DAT_800dc4d4 = 900` → `FUN_80017700` → `msg 0x16`) and its 15-second pause.
   - Patch `FUN_8001776c` @ `0x80017868` (`beqz $t2, 0x8001789c` → `b 0x8001789c`) to skip the post-city Auto-Save Rumble Pak prompt (`msg 0x16`).
3. **Streamline Unleashed Submenu to 4 Rows — `CITY`, `DAMAGE FRIENDS`, `DMG SCALING`, `RETURN TO MAIN MENU`:**
   - Remove `LIVES`, `SHARE LIVES`, `DIFFICULTY`, and static `DAMAGE` / `GOD` (and remove Spec 3 hooks `H1` `Cave_DeathLivesHook`, `H4` `Cave_DamageScale`, `H9` `Cave_ApplyStartLives`).
   - Replace with **`DMG SCALING`** (`OPT_OFF_DAMAGE_MOD` @ `+0x06`, values `0..3`, SRAM-clamped `< 4`):
     - `0 = VANILLA`: Original arcade survival-timer (`player + 0x2C`) escalation (`+0x8000 / +0xC000 / +0xFF00 / +0x13000` after 85s–165s, carries across cities).
     - `1 = PER CITY`: Keeps the arcade curve within each stage, but resets `*(u32*)(g_players[0..2] + 0x2C) = 0` at the start of every new city (`FUN_80038c50` epilogue hook `S5-H5`).
     - `2 = MILD`: Halves the flat escalation bonuses (`+0x4000 / +0x6000 / +0x7F80 / +0x9800`).
     - `3 = OFF`: Disables the `+0x8000..+0x13000` quarter-muncher penalty completely (keeps 0–10s spawn grace, 10–40s mercy, and clean 100% baseline damage).
   - Updated 4-row Unleashed Submenu layout (`UNLEASHED_NUM_ROWS = 4`):
     - Row 0 (`Y=95`): `CITY` (`0..133`)
     - Row 1 (`Y=119`): `DAMAGE FRIENDS` (`ON` / `OFF`)
     - Row 2 (`Y=143`): `DMG SCALING` (`VANILLA` / `PER CITY` / `MILD` / `OFF`)
     - Row 3 (`Y=179`): `RETURN TO MAIN MENU`
   - Keep `g_unleashed_opts` 16-byte SRAM layout unchanged (`+0x03..+0x05` reserved/zero) for 100% SRAM backward compatibility.
4. **15 Unique Media-Inspired Monster Palettes (5 per Monster, No Gold):**
   - **George (Apes):** `Donkey Kong` (red-brown + tan), `Yeti / Albino` (frost-white + ice-blue, *Rampage* film), `Mecha-Kong` (gunmetal + chrome), `Infernal Ape` (charcoal + molten magma), `Grape Ape` (classic Hanna-Barbera deep violet + lilac).
   - **Lizzie (Kaiju / Reptiles):** `Classic Godzilla` (charcoal + electric blue), `Burning Godzilla` (obsidian + magma orange), `Reptar` (emerald-teal + chartreuse crest), `Mecha-Lizzie` (titanium silver + steel blue), `Dino / Barney` (royal purple + lime).
   - **Ralph (Werewolves / Canines):** `Silver Werewolf` (classic horror moonlight silver-white), `Blood Moon` (deep crimson + obsidian), `Jon Talbain` (*Darkstalkers* midnight blue + ice-cyan), `Dire Wolf` (ash-grey + charcoal), `Amaterasu / Spectral Wolf` (arctic white + vermilion-crimson).

---

## 2. Verified ROM Patch Sites & Byte Assertions

All addresses verified via Ghidra (`ghidra-re`) and Capstone against `roms/Rampage - World Tour (USA).z64` (`CPU = ROM + 0x7FFFF400`).

| # | Function | CPU Range | ROM Range | Verified Original Bytes | Original Disassembly | Patched Behavior |
|---|---|---|---|---|---|---|
| S5-H1 | `FUN_80011b80` | `0x80011BF8..0x80011BFF` | `0x0127F8..0x0127FF` | `240F0001 3C01800C` | `addiu $t7, $zero, 1; lui $at, 0x800c` | `j Cave_TitleDrawUnleashed; nop` |
| S5-H2 | `FUN_80038384` | `0x8003840C..0x8003840F` | `0x03900C..0x03900F` | `10410010` | `beq $v0, $at, 0x80038450` | `10000010` (`b 0x80038450`) — skip Day 1 Rumble Pak prompt (delay slot `lui $t3, 0x8008` preserved) |
| S5-H3 | `FUN_8001776c` | `0x80017868..0x8001786B` | `0x018468..0x01846B` | `1140000C` | `beqz $t2, 0x8001789c` | `1000000C` (`b 0x8001789c`) — skip Auto-Save Rumble Pak prompt |
| S5-H4 | `FUN_8004b724` | `0x8004B7C8..0x8004B7CF` | `0x04C3C8..0x04C3CF` | `10200003 34018000` | `beqz $at, 0x8004b7d8; ori $at, $zero, 0x8000` | `j Cave_DamageScalingCurve; nop` (non-delay-slot; entered only when `$v0 >= 0x13ED`) |
| S5-H5 | `FUN_80038c50` | `0x80039058..0x8003905F` | `0x039C58..0x039C5F` | `27BD0018 03E00008` | `addiu $sp, $sp, 0x18; jr $ra` | `j Cave_CityStartDmgReset; nop` |

### Removed Spec 3 Hooks
- Remove `hook_death_lives_share_inf` (`0x02EA4C..0x02EA53` / `CPU 0x8002DE4C`), `hook_damage_scale_diff_mod` (`0x04C324..0x04C32B` / `CPU 0x8004B724`), and `hook_new_game_start_lives` (`0x05DA4C..0x05DA53` / `CPU 0x8005CE4C`) from `build_patch.py` and `allowed_ranges.json`.

---

## 3. Detailed Routine & Register Contracts

### 3.1 `Cave_TitleDrawUnleashed` (Target of S5-H1 @ `0x80011BF8`)
- **Entry State:** `$ra` already saved at `0x14($sp)` in `FUN_80011b80` (`0x80011B90`). All 5 vanilla Title `TextObj`s have just been drawn.
- **Logic:**
  1. `la $a0, txt_title_unleashed` (`"UNLEASHED"`, `(200, 92)`, `COLOR_UNSEL = 0x0053`, `FN_TEXT_CB_CENTERED`, `id = 0x0000`, `0x01000000` sentinel).
  2. `jal FN_DRAW_TEXT_OBJ; nop`.
  3. Execute displaced `addiu $t7, $zero, 1; lui $at, 0x800C`.
  4. `j 0x80011C00; nop` (`sh $t7, -0x16a($at)` sets `sRam800bfe96 = 1` and returns).

### 3.2 `Cave_DamageScalingCurve` (Target of S5-H4 @ `0x8004B7C8`)
- **Entry State:** Inside `FUN_8004b724` after vanilla `0x259`, `0x961`, and `0x13ED` checks have already branched away (`$v0 >= 0x13ED` guaranteed; `0x8004B7C8` is NOT a branch delay slot). Live registers: `$a0 = damage`, `$a2 = player*`, `$v0 = *(s32*)(player + 0x2C)`. Clobberable scratch: `$at`, `$t0`, `$t1`.
- **Logic:**
  1. Load `dmg_scaling = *(u8*)(RAM_UNLEASHED_OPTS + OPT_OFF_DAMAGE_MOD)`.
  2. If `dmg_scaling == 3 (OFF)`: `j 0x8004B8B4; nop` (zero flat escalation bonus).
  3. If `dmg_scaling == 2 (MILD)`:
     - `< 0x19C9` → `bonus = 0x4000` (`0x8000 >> 1`)
     - `< 0x1FA5` → `bonus = 0x6000` (`0xC000 >> 1`)
     - `< 0x26AD` → `bonus = 0x7F80` (`0xFF00 >> 1`)
     - `>= 0x26AD` → `bonus = 0x9800` (`0x13000 >> 1`)
     - `addu $a0, $a0, $at; j 0x8004B8B4; nop`.
  4. Else (`0 = VANILLA`, `1 = PER CITY`, or out-of-range fallback):
     - If `$v0 < 0x19C9`: `ori $at, $zero, 0x8000; addu $a0, $a0, $at; j 0x8004B8B4; nop`.
     - Else: `j 0x8004B7D8; nop` (re-enters vanilla `0xC000 / 0xFF00 / 0x13000` tiers!).

### 3.4 `Cave_CityStartDmgReset` (Target of S5-H5 @ `0x80039058`)
- **Entry State:** Leaf tail-return at epilogue of `FUN_80038c50` (`$ra` already loaded from `0x14($sp)` at `0x80039054`).
- **Logic:**
  1. Load `dmg_scaling = *(u8*)(RAM_UNLEASHED_OPTS + OPT_OFF_DAMAGE_MOD)`.
  2. If `dmg_scaling == 1 (PER CITY)`: zero `*(u32*)(0x800BF868 + 0x2C)`, `*(u32*)(0x800BFA34 + 0x2C)`, `*(u32*)(0x800BFC00 + 0x2C)`.
  3. `jr $ra; addiu $sp, $sp, 0x18`.

---

## 4. Verification Plan
1. `build_patch.py`: clean Capstone verification, cave `< 16,384 B`, `verify_diff` (`0` unauthorized bytes), CIC-6102 CRC1/CRC2, BPS round-trip OK.
2. Decode all 15 custom palettes from the built ROM into a `4x` swatch sheet and visually inspect via `read_file`.
3. Live RetroArch verification:
   - Title Screen shows non-blinking yellow **`UNLEASHED`** centered below `RAMPAGE / World Tour` (`©1997 Midway Games Inc.` intact).
   - Main Menu has NO `UNLEASHED` header text at the top.
   - Unleashed Submenu shows 4 rows (`CITY`, `DAMAGE FRIENDS`, `DMG SCALING`, `RETURN TO MAIN MENU`) and cycles `DMG SCALING` through `VANILLA / PER CITY / MILD / OFF`.
   - Day 1 city start skips the blinking Rumble Pak prompt immediately.
   - Monster Select previews all 5 custom media-inspired palettes per monster (George, Lizzie, Ralph).
4. Phase 4 Goldfish DIFF Review (`ground_truth` + `hook_safety`).
