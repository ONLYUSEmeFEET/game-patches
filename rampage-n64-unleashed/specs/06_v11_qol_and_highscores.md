# Spec 6 — v1.1 QoL & High Scores Menu (`Rampage: World Tour Unleashed 64`)

## 1. Goal & Scope
Bump **Rampage: World Tour Unleashed 64** from **v1.0** to **v1.1** with four quality-of-life improvements:
1. **Auto-Save Player Control Config:** Exiting the Controller Config menu automatically persists all 3 players' button mappings (`0x80085BF0..0x80085C4F`) to SRAM whenever `AUTO SAVE` is `ENABLED`.
2. **Restore Save (`RESTORE GAME`) QoL:** Resuming a saved game via `RESTORE GAME`:
   - Shows the **City Name intro screen** for the full normal duration (`0x78` = 120 frames / 2.0s) instead of flashing past in 5 frames (`0x05`).
   - Resets every player's **score** (`player + 0x24`) to `0`.
   - Restores every active player's **health** (`player + 0x04`) to maximum (`0x00640000` = `100.0` HP in 16.16 fixed point).
3. **Unleashed Submenu — `VIEW HIGH SCORES`:** Adds an interactive High Scores viewer inside the Unleashed submenu that displays the official George / Lizzie / Ralph Top Five screens (`FUN_80011f58`), cycling monsters with Left/Right/A and returning cleanly to the Unleashed submenu with B.
4. **Unleashed Submenu — `RESET SCORES`:** Adds a 2-press confirmed High Score reset inside the Unleashed submenu (`""` -> `CONFIRM?` -> `ERASED!`, positioned at `X=290` centered so it never overlaps the label) that restores all 15 entries in `0x8007D660..0x8007D713` to the vanilla Midway default High Scores (`clean_rom[0x07E260..0x07E313]`) and persists immediately to SRAM (`Sram_Save(0, 0)`), preserving any saved game and Unleashed options.

---

## 2. Clean ROM Ground Truth & New Hook Sites

All bytes verified against clean `roms/Rampage - World Tour (USA).z64` (`12,582,912` B, `CRC32 211119DD`, `CPU = ROM + 0x7FFFF400`) via `tools.patchkit.peek` and `allowed_ranges.json` (zero overlaps).

| ID | ROM Offset | CPU Address | Len | Clean Bytes | Preceding Instruction (`addr - 4`) | Patched Bytes / Behavior |
|---|---|---|---|---|---|---|
| **S6-H1** | `0x0150AC..0x0150AF` | `0x800144AC` | 4 | `0C 00 4B F0` (`jal 0x80012FC0`) | `0x800144A8: 00 00 00 00` (`nop`, delay slot of `jal 0x80012CA0`) | `jal Cave_CtrlConfigExitAutoSave` (delay slot `0x800144B0: or a0, zero, zero` preserved) |
| **S6-H2** | `0x038B6C..0x038B6F` | `0x80037F6C` | 4 | `24 0E 00 05` (`li t6, 0x5`) | `0x80037F68: 3C 01 80 0C` (`lui at, 0x800C`) | `24 0E 00 78` (`li t6, 0x78` = 120 frames, matching New Game in `FUN_800382b4`) |

### Supporting Verified Vanilla Symbols & Tables
- **`FUN_800143e8` (`0x800143E8`):** Menu State 4 (Controller Config exit). Guarded by `if (DAT_80078fc0 != 0)`, cleans up Controller Config sprites, returns to Main Menu (`DAT_800bf7c4 = 0`), calls `FUN_80012fc0(0)` at `0x800144AC`.
- **`FUN_80037f44` (`0x80037F44`):** Main Menu outer loop (`DAT_800bf786 == 0x130`). When `FUN_80014a6c()` returns `> 0` (exclusively `1` on `RESTORE GAME` success), sets `uRam800bfe96 = 0`, `DAT_800d661e = 0`, `uRam800bfe8e = 5` (patched to `0x78` by **S6-H2**), and calls `FUN_80039d8c()`. Because `S5-H3` skipped the Rumble Pak prompt in `FUN_80038384`, `uRam800bfe8e = 5` caused the City Name intro screen (`DAT_800bf786 == 0x200`) to flash for only 5 frames (~83 ms) before entering gameplay.
- **`g_players[3]` (`0x800BF868`, stride `0x1CC`):**
  - `+0x00` (`u16`): monster/player ID (`0` = inactive, `1/2/3` = active).
  - `+0x04` (`s32`): health in 16.16 fixed point (`0x00640000` = `100.0` max health).
  - `+0x24` (`u32`): player score (verified in `FUN_8003aa10` and `FUN_8003ae64`).
- **High Scores RAM Table (`0x8007D660..0x8007D713`, `0xB4` = 180 bytes):**
  - 3 monsters × 5 entries × 12 bytes: `{ u32 score_div_100; u16 c0; u16 c1; u16 c2; u16 pad; }`.
  - Glyph index table `0x80077680` (`ROM 0x078280`): `0x00..0x19` = `'A'..'Z'`, `0x1A` = DEL, `0x1B` = `0x4F000286` (valid blank/space glyph).
  - Already packed/unpacked by `CPak_PackOptions(0)` (`0x80017078`) and `CPak_UnpackOptions(0)` (`0x80016E50`).
- **High Scores Screen Renderer (`FUN_80011f58`, `0x80011F58`):**
  - When `*(s16*)0x800BFE96 == 0`: calls `FUN_80067b38(0xB, 9)`, draws static sprites + monster sprite/header for `uRam800bfeb2` (`0`=George, `1`=Lizzie, `2`=Ralph), sets `*(s16*)0x800BFE96 = 1`, increments `uRam800bfeb2` (wrapping `> 2 -> 0`), and calls `FUN_8003a810(FUN_8003a9e8(uVar3))` to draw the 5 ranked scores/initials.
- **Screen Clear & Menu Backdrop Restore:**
  - `FUN_80039d8c` (`0x80039D8C`): clears all active screen objects/sprites/text.
  - `FUN_800152e0` (`0x800152E0`): zeroes menu object pointer array `0x800BFED0..0x800BFF1B` and `uRam800bfeae`.
  - `FUN_80015130` (`0x80015130`): restores Main Menu brick backdrop (`FUN_80067b38(0xB, 0x12)`, 2 sprites from `0x8007989C`, `FUN_80033088(0)`).

---

## 3. Custom RAM & Cave Layout (Within Existing 16 KB Cave)

- **Code Cave:** `ROM 0xBC8000..0xBCBFFF` -> `CPU 0x803F0000..0x803F3FFF` (v1.0 uses `13,600 / 16,384` B; `2,784` B free headroom; v1.1 adds ~550 B, well under budget).
- **Custom BSS (`0x803F4000..0x803F5FFF`, zeroed at boot):**
  - `0x803F4000..0x803F400F`: `RAM_UNLEASHED_OPTS` (unchanged, 100% v1.0 SRAM compatible).
  - `0x803F4010` (`s16`): `RAM_UNLEASHED_CURSOR` (`0..5`, 6 rows).
  - `0x803F4012` (`s16`): `RAM_HS_MONSTER` (`0`=George, `1`=Lizzie, `2`=Ralph — active monster in High Scores viewer).
  - `0x803F4014` (`s16`): `RAM_ERASE_HS_STATE` (`0`=idle `""`, `1`=armed `"CONFIRM?"`, `2`=completed `"ERASED!"`).

---

## 4. Detailed Routine Designs

### 4.1 `Cave_CtrlConfigExitAutoSave` (Hook S6-H1 @ `0x800144AC`)
- Entered via `jal Cave_CtrlConfigExitAutoSave` with `$a0 = 0` (from delay slot `0x800144B0`).
- Frame: `addiu $sp, $sp, -0x18; sw $ra, 0x14($sp)`.
- Calls `jal FN_MENU_SET_BANNER` (`0x80012FC0`) with `$a0 = 0` (displaced call).
- Calls `jal Cave_AutoSaveOptionsIfEnabled` (checks `*(s16*)RAM_AUTO_SAVE != 0`; if enabled, calls `Sram_Save(0, 0)`, which packs `0x80085BF0..0x80085C4F` player button configs + options + high scores + Unleashed opts while preserving any saved game).
- Restores `$ra`, `addiu $sp, $sp, 0x18`, `jr $ra`.

### 4.2 Restore Save Score = 0 & Health = Max (in `Sram_Load`)
- Inside `Sram_Load` (`src/sram_payload.py`), right after `CPak_UnpackSaveGame(0, 0)` returns `$v0 > 0` (save-game restore success):
  - Loop `i = 0, 1, 2` over `$t0 = RAM_PLAYERS` (`0x800BF868`), stride `0x1CC`:
    - `sw $zero, 0x24($t0)` (reset player score to `0`).
    - `lh $t2, 0x00($t0)`: if `$t2 != 0` (active player), store `lui $t3, 0x0064; sw $t3, 0x04($t0)` (`0x00640000` = `100.0` max HP).
  - Uses only `$t0..$t3` (caller-saved), preserving `$s0..$s2` (`show_ui`, `restore_game`, `RAM_SRAM_BUF`).

### 4.3 6-Row Unleashed Submenu (`src/menu_payload.py`)
Expand `UNLEASHED_NUM_ROWS` from `4` to `6`, `Y = 79, 99, 119, 139, 159, 179` (matching our verified Spec 2 vertical bounds `75..183`):

| Row | Y | Label | Value Column (`X=204`, `OBJ_SUB_VAL_BASE + row`) | Left/Right | Confirm (`A`/`Start`) |
|---|---|---|---|---|---|
| 0 | 79 | `CITY` | `<city name>` (`0x0430`) | `-1` / `+1` (wrap 0..133) | `+10` fast scroll |
| 1 | 99 | `DAMAGE FRIENDS` | `OFF` / `ON` (`0x0431`) | Toggle | Toggle |
| 2 | 119 | `DMG SCALING` | `VANILLA`/`PER CITY`/`MILD`/`OFF` (`0x0432`) | `-1` / `+1` (wrap 0..3) | `+1` |
| 3 | 139 | `VIEW HIGH SCORES` | *(none)* | *(ignored)* | Enter State 13 (`STATE_HS_ENTER`) |
| 4 | 159 | `ERASE HIGH SCORES` | `""` / `CONFIRM?` / `ERASED!` (`0x0434`) | Resets armed state to `0` | `0 -> 1` (`CONFIRM?` + cursor SFX); `1 -> 2` (wipe + `Sram_Save(0, 0)` + `ERASED!` + confirm SFX) |
| 5 | 179 | `RETURN TO MAIN MENU` | *(none)* | *(ignored)* | Exit to State 12 (`STATE_UNLEASHED_EXIT`) |

- **Object IDs:**
  - Row labels: `0x0420..0x042B` (6 rows × sel/unsel).
  - Row values: `0x0430..0x0434` (`OBJ_SUB_VAL_BASE = 0x0430`; Row 3 has NULL value template so `Cave_DrawRowValue` skips it cleanly; Row 4 uses `0x0434`).
  - `OBJ_SUB_END_EXCL = 0x0436` (cleans up `0x0420..0x0435` in `Cave_UnleashedExit`, never colliding with `OBJ_SAVE_HINT_1 = 0x0438`).
- **Safety Reset for `RAM_ERASE_HS_STATE`:**
  - Zeroed in `Cave_UnleashedEnter`.
  - Whenever the user moves Up/Down off Row 4 (or presses Left/Right on Row 4) while `RAM_ERASE_HS_STATE != 0`, reset `RAM_ERASE_HS_STATE = 0` and redraw Row 4 value (`""`).
- **`Cave_EraseHighScores`:**
  - Loops 15 entries at `0x8007D660` (stride 12 bytes, `0xB4` total):
    - `sw $zero, 0($t0)` (`score_div_100 = 0`)
    - `addiu $t2, $zero, 0x1B`
    - `sh $t2, 4($t0); sh $t2, 6($t0); sh $t2, 8($t0)` (3 blank-space initials)
    - `sh $zero, 10($t0)` (pad = 0)
  - Calls `Sram_Save(0, 0)` directly (always persists the explicit erase to SRAM, preserving saved game & Unleashed options!).

### 4.4 High Scores Viewer (`STATE_HS_ENTER = 13`, `STATE_HS_LOOP = 14`, `STATE_HS_EXIT = 15`)
Added to `Cave_MenuStateDispatch` (`src/menu_payload.py`, keeping `$t4`/`$at` discipline for states `< 10`):
- **`Cave_HighScoresEnter` (State 13):**
  1. `jal FN_CLEAR_SCREEN` (`0x80039D8C`).
  2. Store `*(s16*)RAM_HS_MONSTER = 0` (George), `*(u16*)0x800BFEB2 = 0`, `*(s16*)0x800BFE96 = 0`.
  3. `jal FN_DRAW_HIGH_SCORES` (`0x80011F58`) — draws George's Top Five screen and sets `*(s16*)0x800BFE96 = 1`.
  4. Set `*(s16*)RAM_MENU_STATE = 14`, `*(s16*)RAM_MENU_COOLDOWN = 0x0B`, `*(s16*)RAM_IDLE_TIMER = 0`.
- **`Cave_HighScoresLoop` (State 14):**
  1. Zero `*(s16*)RAM_IDLE_TIMER` and `*(s16*)RAM_MENU_SUBFLAG` every frame (prevents attract-mode timeout).
  2. Read edge-triggered `pad_pressed = FN_GET_PAD_PRESSED()` and held `pad_held = *(u32*)RAM_PAD_HELD`.
  3. If `pad_pressed & PAD_BACK` (B button): transition `RAM_MENU_STATE = 15`, play `SFX_CONFIRM` (`0x54`), return.
  4. If `RAM_MENU_COOLDOWN == 0`:
     - `pad_held & PAD_LEFT`: `dir = -1`
     - `pad_held & PAD_RIGHT` or `pad_pressed & PAD_CONFIRM` (A/Start): `dir = +1`
     - On `dir != 0`: update `RAM_HS_MONSTER = (cur + dir + 3) % 3`, call `FN_CLEAR_SCREEN`, set `*(u16*)0x800BFEB2 = RAM_HS_MONSTER` and `*(s16*)0x800BFE96 = 0`, call `FN_DRAW_HIGH_SCORES`, set `RAM_MENU_COOLDOWN = 0x0B`, play `SFX_CURSOR` (`0x5B`).
- **`Cave_HighScoresExit` (State 15):**
  1. `jal FN_CLEAR_SCREEN` (`0x80039D8C`).
  2. `jal FN_MENU_RESET_OBJS` (`0x800152E0`).
  3. `jal FN_MENU_INIT_BG` (`0x80015130`).
  4. Ensure `*(s16*)0x800BFE96 = 1`, `*(s16*)RAM_MENU_STATE = STATE_UNLEASHED_LOOP` (`11`), `*(s16*)RAM_MENU_COOLDOWN = 0x0B`.
  5. `jal Cave_DrawUnleashedMenu` (preserves cursor on Row 3 `VIEW HIGH SCORES`).
  6. `jal FN_MENU_SET_BANNER` (`$a0 = 3`).

---

## 5. Verification Plan
1. **Build Gate:** `python rampage-n64-unleashed/build_patch.py` — 0 unauthorized diff bytes, Capstone pass on all cave routines, CIC-6102 CRC recalculated, BPS round-trip byte-identical.
2. **RetroArch Live Tests:**
   - **Controller Config Auto-Save:** Remap a button in Controller Config, exit to Main Menu, reboot emulator -> button mapping persisted in SRAM!
   - **Restore Save QoL:** Play a city, score points and take damage, complete city and save, reboot, select `RESTORE GAME` -> City Name intro screen displays cleanly for ~2s, player starts with `0` score and full `100%` health bar!
   - **View High Scores:** Open Unleashed menu -> `VIEW HIGH SCORES` -> George / Lizzie / Ralph Top Five screens cycle cleanly with Left/Right/A and B returns cleanly to Unleashed menu with backdrop intact!
   - **Erase High Scores:** Select `ERASE HIGH SCORES` -> first press shows `CONFIRM?`, moving away cancels; second press shows `ERASED!`, persists across reboot, and `VIEW HIGH SCORES` shows all 0s with blank initials!
