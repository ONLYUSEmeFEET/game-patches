# Patch Spec: Custom Unleashed Submenu & 134-City Select

- **Project:** `rampage-world-tour-n64`
- **Target ROM:** `roms/Rampage - World Tour (USA).z64`, CRC32 `211119DD`, size `12,582,912` bytes (`0xC00000`)
- **CPU / ISA:** MIPS R4300i (N64, `MIPS:BE:64:64-32addr` / o32 ABI, big-endian)
- **Address mapping:** Boot segment `ROM 0x001000..0x0BF500` ↔ `CPU 0x80000400..0x800BE900` (`CPU = ROM + 0x7FFFF400`, `ROM = CPU - 0x7FFFF400`); Spec 1 cave `ROM 0xBC8000..0xBC9FFF` ↔ `CPU 0x803F0000..0x803F1FFF`.
- **Prerequisite:** Spec 1 (`01_boot_dma_and_sram.md`, implemented & DIFF-verified).
- **Status:** Implemented (Goldfish DIFF passed on 2026-11-28; ready for emulator QA)

## 1. Goal
1. Add a 7th Main Menu item, **`UNLEASHED`**, below `CONTROLLER PAK` (at `Y = 215`), opening a dedicated **Unleashed Submenu** (Menu States `10 / 11 / 12`, mirroring Controller Pak States `7 / 8 / 9`) that will host all v1 Tier 1 features.
2. Implement **134-City Select** as Row 0 of the Unleashed Submenu:
   - Displays **`CITY`** on the left (`X = 60`) and the live ASCII city name (`PEORIA` through `CALEB'S CITY`, all 134 cities across all 15 groups including the 5 secret stages) on the right (`X = 270`, centered via `TextCb_Centered` `0x80000B10`) using the engine's native `ParseTextObj` (`0x800010A4`) + `g_text_str_ptr` (`0x800BFE3C`) + `DrawParsedTextObj` (`0x80000ADC`) path.
   - **Verified Controls:** `UP`/`DOWN` moves cursor between Row 0 (`CITY`) and Row 1 (`RETURN TO MAIN MENU`); on Row 0, `LEFT`/`RIGHT` steps `-1 / +1` (wrapping `0 ↔ 133`) and `CONFIRM / A / START` (`0x11044110`) steps `+10` (wrapping `0..133`) for fast browsing; `CONFIRM / A / START` on Row 1 or `B / BACK` (`0x04010040`) on any row returns cleanly to the Main Menu.
   - Starting a **New Game** (`START GAME` → Menu State `1`) resets world-tour progress and applies the selected `(group, sub_idx)` city (including `0x800DB0B4` and `0x800DB0B2 = 0` for `grp 14` secret stages, and resetting back to `PEORIA` when `city_idx == 0`); **`RESTORE GAME`** and **Attract Mode** are unaffected.
3. Persist `g_unleashed_opts` (`CPU 0x803F2000`, 16 bytes — currently `u16 city_idx` + reserved Spec 3 fields) inside the existing Spec 1 SRAM block (`+0x6BC..+0x6CB`) on `Sram_Save` / `Sram_Load`, clamping `city_idx` to `0..133` on load.

## 2. Verified Facts
All addresses and original bytes were verified directly against clean `roms/Rampage - World Tour (USA).z64` (CRC32 `211119DD`).

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | Main Menu table has 6 × 16-byte entries `{ sel_text, unsel_text, handler, sel_id, unsel_id }` (`START GAME` Y=91, `GAME MODE` Y=109, `CONTROLLER\rCONFIG` Y=127, `SFX VOLUME` Y=163, `MUSIC VOLUME` Y=181, `CONTROLLER PAK` Y=199), NULL-terminated at `0x800796D4`. | `0x07A274..0x07A2D7` | `0x80079674..0x800796D7` | Hex dump & pointer decode of `0x07A274..0x07A2D7` |
| F2 | `Menu_DrawMainMenu(s16 cursor)` (`0x80012CA0`) allocates `-0x30` frame, saves `$s0..$s3, $ra` by `0x80012CC4`, keeps `$a0` intact at `0x80012CC8`, loops `0x80012CD0..0x80012CFC` drawing the 6 items via `DrawTextObj` (`0x80000A80`), then at `0x80012D00+` draws `ONE PLAYER`, `PLAYER 1`, and volume bars. Has 4 `jal` callers (`0x800144A4`, `0x80014ADC`, `0x8001504C`, `0x80015110`). | `0x0138A0..0x013900` | `0x80012CA0..0x80012D00` | Disasm `0x80012CA0..0x80012D28` & `jal` scan |
| F3 | `Menu_CleanupMainMenu()` (`0x80012E90`) allocates `-0x20` frame, saves `$s0, $s1, $ra` by `0x80012EA4`, loops `0x80012EB0..0x80012ED0` killing each item's `unsel_id` (`+0x0E`) and `sel_id` (`+0x0C`) via `KillObjById` (`0x8002F674`), then at `0x80012ED4+` kills `ONE PLAYER` / `PLAYER 1` / volume bars. Has 3 `jal` callers (`0x80014DCC`, `0x80014E24`, `0x80015064`). | `0x013A90..0x013AD4` | `0x80012E90..0x80012ED4` | Disasm `0x80012E90..0x80012EFC` & `jal` scan |
| F4 | `Menu_StateDispatch` (`0x80014B78`) sits inside `FUN_80014A6C`, which allocates `-0x20` frame saving **only** `$ra` (`0x14($sp)`) and return value (`0x1C($sp)`), saving **zero `$s0..$s7` registers** (epilogue `0x80015120..0x8001512C`). Reads `g_menu_state = *(u16*)0x800BF7C4` (`-0x83C($t4)`), bounds-checks `< 10` (`sltiu $at, $t4, 0xa`), and jumps through `0x80087584[state]`. `FUN_80037F44` (game state `0x130`) increments `*(s16*)0x800D661C` every frame and enters Attract Mode when `> 0x707` (30s); vanilla menu inputs halve `*(s16*)0x800D661C` to prevent idle timeout. | `0x015778..0x0157A0`, `0x015D20..0x015D2C` | `0x80014B78..0x80014BA0`, `0x80015120..0x8001512C` | Disasm `0x80014A6C..0x80014BA4`, `0x80015120..0x8001512C` |
| F5 | Controller Pak submenu lifecycle (States `7 / 8 / 9`, `0x80015064..0x8001511F`): Enter (`7`) calls `Menu_CleanupMainMenu()`, zeroes `*(s16*)0x800D6632`, sets `g_menu_state = 8`, draws submenu, calls `Menu_SetBanner(3)` (`0x80012FC0`). Exit (`9`) cleans up submenu, sets `*(s16*)0x800D6632 = 0`, `*(s16*)0x800BF7D0 = 0x0B`, `*(s16*)0x800BF7C4 = 0`, calls `Menu_DrawMainMenu(*(s16*)0x800BF7DE)` (`0x80012CA0`) and `Menu_SetBanner(0)` (`0x80012FC0`). | `0x015C64..0x015D1F` | `0x80015064..0x8001511F` | Disasm `0x80015064..0x8001512C` |
| F6 | Verified pad masks in `g_pad_held` (`0x800DC474`) & `GetPadPressed()` (`0x8001228C`, edge-triggered `(held ^ prev) & held`): UP=`0x00100401` (`0x80014BA8`), DOWN=`0x00200802` (`0x80014CAC`), RIGHT=`0x00802008` (`0x800124B4` `Menu_SfxVol`), LEFT\|RIGHT=`0x00C0300C` (`0x8001540C`, so LEFT=`0x00401004`), CONFIRM (A/Start)=`0x11044110` (`0x800122BC`), BACK (B)=`0x04010040` (`0x80015790`). SFX IDs via `PlaySfx` (`0x8005D200`): cursor=`0x5B` (`0x80014C88`), confirm=`0x54` (`0x80012C8C`), toggle/err=`0x56` (`0x800164CC`). | `0x012E8C..0x0163A0` | `0x8001228C`, `0x800124B4`, `0x80012C8C`, `0x80014BA8`, `0x8001540C`, `0x80015790` | Disasm of each cited instruction |
| F7 | Native dynamic string rendering (`0x8005FFD4..0x8005FFFC`): call `ParseTextObj(TextObj*)` (`0x800010A4`), store `char*` to `g_text_str_ptr` (`*(u32*)0x800BFE3C`, `-0x1C4($800C)`), then call `DrawParsedTextObj()` (`0x80000ADC`). Renders any ASCII string using the template's font, X, Y, color, alignment callback, and `obj_id`. | `0x060BD4..0x060BFC` | `0x8005FFD4..0x8005FFFC` | Disasm `0x8005FFD4..0x80060004` |
| F8 | 15-Group City Table at `CPU 0x80085244` (`ROM 0x085E44`): 15 pointers to `{ u32 count; char *names[count]; }` covering all **134 cities** (`grp 0` = 86 USA cities `PEORIA..LUNA TECH`; `grp 1..13` = 43 World Tour cities; `grp 14` = 5 secret cities `AREA 69`, `UNDERWORLD`, `WAREHOUSE`, `SUBURBIA`, `CALEB'S CITY`). Read by `GetCityNamePtr` (`0x8005FF60`). | `0x085E44..0x085E7F` | `0x80085244..0x8008527F` | Direct table dump + disasm `0x8005FF60..0x8005FFCC` |
| F9 | `g_menu_state = 1` (`START GAME` → Monster Select `0x80014DCC`) is written **exclusively** by `Menu_StartGame` (`0x800122EC`). `RESTORE GAME` bypasses State 1 (sets `*(s16*)0x800BF7DA = -1` in State 8), and Attract Mode (`0x8003A140`) runs outside the menu state machine. `ResetWorldTourProgress()` (`0x8004D118`, leaf) zeroes `0x800DB09E..0x800DB0B0` (called before Main Menu at `0x80037EB8`, on ending at `0x800045AC`, and on Game Over at `0x80039AD4`). Secret stages (`grp == 14`) index stage buildings/backgrounds via **`*(s16*)0x800DB0B4`** (`0x8004E1B8`, `0x80067660`, `0x80046F08`) and check **`*(s16*)0x800DB0B2 == 0`** on stage clear (`0x8004D05C..0x8004D09C`) to return to USA progression. | `0x012EEC`, `0x04DD18..0x04DD63` | `0x800122EC`, `0x8004D118`, `0x8004D064` | Full scan of `sh -> 0x800BF7C4` + Ghidra xrefs on `0x8004D118` & `0x800DB0B4`/`0x800DB0B2` |

## 3. Hypotheses (unverified)
| # | Hypothesis | How it will be verified before/after implementation |
| :- | :--- | :--- |
| H1 | Placing the 7th Main Menu item (`UNLEASHED`) at `X = 60, Y = 215` fits cleanly inside the visible 240p Main Menu viewport without clipping or colliding with the bottom banner (`Y = 224..225`) or `CONTROLLER PAK` (`Y = 199`). | Visual inspection in RetroArch/Ares on the Main Menu screen. |
| H2 | Calling `ResetWorldTourProgress()` (`0x8004D118`) and then setting `0x800DB0AA` (`group`), `0x800DB0A8` (`group_count`), `0x800DB0A0` (`usa_idx`), `0x800DB0A6` (`sub_idx`), `0x800DB09E` (`current_day`), `0x800DB0A4` (`day_copy`), `0x800DB0B2 = 0`, and `0x800DB0B4 = (grp == 14) ? rem : 0` upon entering Menu State `1` cleanly loads all 134 cities (including all 5 `grp 14` secret stages) with matching city name, buildings, and background, and advances cleanly on stage clear. | Emulator test starting a New Game on `PEORIA` (0), `TOKYO` (grp 9), `WAREHOUSE` (131, grp 14), and `CALEB'S CITY` (133, grp 14), clearing a stage and verifying clean progression. |
| H3 | Adding `g_unleashed_opts` (`0x803F2000`, 16 bytes) to `Sram_Save` / `Sram_Load` at `RAM_SRAM_BUF + 0x6BC` remains 100% compatible with Spec 1's 2 KB `"RWTU"` SRAM block (which already zeroes `+0x6BC..+0x7FB` on fresh saves). | Save options with a non-zero `city_idx`, reboot emulator, confirm `city_idx` is restored on boot and shown in the Unleashed Submenu. |

## 4. Hook Sites

### Hook 1: `hook_main_menu_draw_7items`
- File offset / CPU addr: `0x0138C8..0x0138CF` / `0x80012CC8..0x80012CCF`
- Original bytes (from clean ROM): `01 D0 98 21 26 31 96 D4`
- Original instructions (displaced): `addu $s3, $t6, $s0; addiu $s1, $s1, -0x692c`
- Replacement instructions: `j Cave_DrawMainItems; nop`
- Register/stack contract: Inside `Menu_DrawMainMenu` (`0x80012CA0`) after `-0x30` frame and `$s0..$s3, $ra` saves. Input `$a0` = selected cursor (`0..6`). Draws all 7 items from `g_main_menu_7` using `$s0, $s1, $s3` (already saved), then jumps `j 0x80012D00; nop`. Stack delta 0.

### Hook 2: `hook_main_menu_cleanup_7items`
- File offset / CPU addr: `0x013AB0..0x013AB7` / `0x80012EB0..0x80012EB7`
- Original bytes (from clean ROM): `96 04 00 0E 0C 00 BD 9D`
- Original instructions (displaced): `lhu $a0, 0xe($s0); jal 0x8002f674`
- Replacement instructions: `j Cave_CleanupMainItems; nop`
- Register/stack contract: Inside `Menu_CleanupMainMenu` (`0x80012E90`) after `-0x20` frame and `$s0, $s1, $ra` saves. Kills `unsel_id` (`+0x0E`) and `sel_id` (`+0x0C`) for all 7 items in `g_main_menu_7` using `$s0, $s1`, then jumps `j 0x80012ED4; nop`. Stack delta 0.

### Hook 3: `hook_menu_state_dispatch`
- File offset / CPU addr: `0x015778..0x01577F` / `0x80014B78..0x80014B7F`
- Original bytes (from clean ROM): `95 8C F7 C4 00 00 00 00`
- Original instructions (displaced): `lhu $t4, -0x83c($t4); nop`
- Replacement instructions: `j Cave_MenuStateDispatch; nop`
- Register/stack contract (**CRITICAL o32 ABI rule**):
  - Enclosing function `FUN_80014A6C` (`-0x20` frame) saves **only** `$ra` (`0x14($sp)`) and return value (`0x1C($sp)`); it saves **zero `$s0..$s7` registers**.
  - Therefore, `Cave_MenuStateDispatch` itself MUST NOT clobber `$s0..$s7`, `0x14($sp)`, or `0x1C($sp)`. Every state handler that calls any function or needs registers across `jal` MUST be invoked via `jal` into a helper with its own balanced stack frame saving/restoring `$ra` and any `$s*` it uses!
  - Dispatch behavior on `$t4 = *(u16*)0x800BF7C4`:
    - **`state == 0`:** `jal Cave_MainMenuState0; nop` → `j 0x80015120; nop`. (`Cave_MainMenuState0` implements 7-item Up/Down navigation `0 ↔ 6`, halves `*(s16*)0x800D661C` on every navigation input so active browsing never times out to Attract Mode, updates highlight via `g_main_menu_7`, plays SFX `0x5B`, sets cooldown `0x0B`, and calls `g_main_menu_7[cursor].handler()`.)
    - **`state == 1` (`START GAME` → Monster Select):** `jal Cave_ApplyCitySelect; nop`, then reloads `$t4 = 1` and jumps `j 0x80014B80; nop` so original State 1 (`0x80014DCC`) proceeds normally to Monster Select!
      - `Cave_ApplyCitySelect()` calls `ResetWorldTourProgress()` (`0x8004D118`), clears `*(s16*)0x800DB0B2 = 0` (`sh`) and `*(s16*)0x800DB0B4 = 0` (`sh`), loads `city_idx = *(u16*)0x803F2000`. If `0 < city_idx < 134`, walks `0x80085244[0..14]` to compute `(grp, rem, cnt)` and writes `0x800DB0AA = grp`, `0x800DB0A8 = cnt`, and if `grp == 0`: `0x800DB0A0 = rem`, `0x800DB09E = rem`, `0x800DB0A4 = rem`, `0x800DB0A6 = 0`; else: `0x800DB0A6 = rem`, `0x800DB09E = city_idx`, `0x800DB0A0 = 0`, `0x800DB0A4 = rem`, and if `grp == 14`: `0x800DB0B4 = rem`.
    - **`2 <= state <= 9`:** Jumps `j 0x80014B80; nop` with `$t4 = state`, **`$a0`** (live `g_num_players_idx` required by State 5 Monster Select `0x80014F60`), and `$s0..$s7` untouched (dispatch logic uses only `$t4` and `$at`).
    - **`state == 10` (`STATE_UNLEASHED_ENTER`):** `jal Cave_UnleashedEnter; nop` → `j 0x80015120; nop`. Calls `Menu_CleanupMainMenu()` (`0x80012E90`), zeroes `*(s16*)0x800D6632`, sets `*(s16*)0x800BF7C4 = 11` (`sh`), `*(s16*)0x803F2010 = 0` (`sh`), calls `Cave_DrawUnleashedMenu()`, calls `Menu_SetBanner(3)` (`0x80012FC0`). *(Entered from `Menu_Unleashed` handler `g_main_menu_7[6].handler`, which gates on `GetPadPressed() & 0x11044110` and `*(s16*)0x800BF7D0 == 0`, sets `g_menu_state = 10` and `g_menu_cooldown = 0x0B`, halves `0x800D661C`, and plays SFX `0x54`.)*
    - **`state == 11` (`STATE_UNLEASHED_LOOP`):** `jal Cave_UnleashedLoop; nop` → `j 0x80015120; nop`. Zeroes `*(s16*)0x800D6632`, handles Up/Down (`0x00100401`/`0x00200802`, gated on `*(s16*)0x800BF7D0 == 0`, setting `0x0B`), Left/Right (`0x00401004`/`0x00802008`, `-1/+1` on Row 0, gated on `0x800BF7D0 == 0`, setting `0x08` frames), Confirm/A (`0x11044110` via `GetPadPressed()`, `+10` on Row 0, exit on Row 1), and Back/B (`0x04010040` via `GetPadPressed()`, exits from any row → `g_menu_state = 12`, SFX `0x54`). Halves `*(s16*)0x800D661C` on every input to prevent Attract Mode timeout. Redraws live city name on change via `KillObjById(0x0424)` + `ParseTextObj` + `g_text_str_ptr` + `DrawParsedTextObj`.
    - **`state == 12` (`STATE_UNLEASHED_EXIT`):** `jal Cave_UnleashedExit; nop` → `j 0x80015120; nop`. Loops `KillObjById` over `0x0420..0x0425`, calls `Menu_CleanupBanner()` (`0x80012E0C`, freeing the `Menu_SetBanner(3)` bottom-bar sprites in `0x800BFEF4..0x800BFEFC`), zeroes `*(s16*)0x800D6632`, sets `*(s16*)0x800BF7D0 = 0x0B` (`sh`), `*(s16*)0x800BF7C4 = 0` (`sh`), calls `Menu_DrawMainMenu(*(s16*)0x800BF7DE)` (`0x80012CA0`) + `Menu_SetBanner(0)` (`0x80012FC0`).
  - Stack balance: Net 0 on every path; every `jal` helper manages its own 8-byte-aligned frame.

## 5. Code Caves & Custom RAM
- **ROM Payload Cave (`ROM 0xBC8000..0xBC9FFF`, already declared in `allowed_ranges.json`):**
  - Spec 1 used `1,312 / 8,192 B` (`16.0%`). Combined Specs 1+2 use `3,728 / 8,192 B` (`45.5%`, `ROM 0xBC8000..0xBC8E8F`). Zero new ROM cave needed.
- **Custom RDRAM (`0x803F2000..0x803F3FFF`, custom BSS zeroed at boot by Spec 1 `LoadCodeOverlay`):**
  - `0x803F2000` (`g_unleashed_opts`, 16 bytes, persisted in SRAM `+0x6BC..+0x6CB`):
    - `+0x00` (`u16`): `city_idx` (`0..133`, default `0` = `PEORIA`)
    - `+0x02..+0x0F`: reserved `0` for Spec 3
  - `0x803F2010` (`s16`): `g_unleashed_cursor` (`0..1`)
- **SRAM Integration (Spec 1 `Sram_Save` / `Sram_Load`):**
  - `Sram_Save` copies 16 bytes from `0x803F2000` into `RAM_SRAM_BUF + 0x6BC` before computing the checksum.
  - `Sram_Load` (when SRAM is valid) copies 16 bytes from `RAM_SRAM_BUF + 0x6BC` into `0x803F2000`, clamping `city_idx >= 134` to `0`.

## 6. Game-State Edge Cases
- **Main Menu → `UNLEASHED` → immediate `START GAME` (no reboot):** `Cave_ApplyCitySelect()` runs on entering State `1`, always resetting `0x800DB09E..0x800DB0B4` and applying the current `city_idx` (including resetting back to `PEORIA` when `city_idx` was changed back to `0`).
- **Secret stages (`grp == 14`, `AREA 69`..`CALEB'S CITY`):** `Cave_ApplyCitySelect` sets both `0x800DB0A6 = rem` (for `GetCityNamePtr` display) AND `0x800DB0B4 = rem` (for stage buildings/backgrounds in `0x8004E1B8`/`0x80067660`/`0x80046F08`), and zeroes `0x800DB0B2 = 0` so clearing any `grp 14` stage cleanly returns to USA progression via `0x8004D05C..0x8004D09C` (while `grp 1..13` advance through `0x8004D0A0..0x8004D0D4`).
- **Attract Mode idle timeout (`0x800D661C`):** Active navigation in `Cave_MainMenuState0` and `Cave_UnleashedLoop` halves `*(s16*)0x800D661C` so browsing all 134 cities for >30s never kicks to Attract Mode; genuine 30s inactivity still enters Attract Mode cleanly.
- **`RESTORE GAME` & Attract Mode:** Neither sets `g_menu_state = 1`, so `Cave_ApplyCitySelect()` never overwrites restored saves or demo stages.
- **2P/3P modes & Pause → Quit → New Game:** `START GAME` always enters State `1` regardless of player count or prior game quit, cleanly re-applying `city_idx`.
- **Corrupt / out-of-range `city_idx` in SRAM:** Clamped to `0` (`PEORIA`) in both `Sram_Load` and `Cave_ApplyCitySelect`.
- **`obj_id` collision safety:** Unleashed Submenu uses `0x0420..0x0425`, disjoint from Main Menu (`0x0400..0x0417`), Controller Pak (`0x0400..0x040F`), and Pause Menu (`0x0300..0x0305`).

## 7. `allowed_ranges.json` Changes
Add these **3** hook entries (all other changes live inside existing `cave_rom_payload` `0xBC8000..0xBC9FFF` and `n64_header_crc1_crc2` `0x000010..0x000017`):
```json
[
  { "start": "0x0138C8", "end": "0x0138CF", "label": "hook_main_menu_draw_7items", "kind": "hook" },
  { "start": "0x013AB0", "end": "0x013AB7", "label": "hook_main_menu_cleanup_7items", "kind": "hook" },
  { "start": "0x015778", "end": "0x01577F", "label": "hook_menu_state_dispatch", "kind": "hook" }
]
```

## 8. Test Plan
- **Build gates:** `patchkit.verify_diff()` 0 unauthorized bytes; `assert_and_patch` verifies all 3 new hook sites + all Spec 1 sites; Capstone verifies every emitted MIPS instruction; CIC-6102 CRC1/CRC2 valid; BPS round-trip OK.
- **Emulator QA Checklist (RetroArch `mupen64plus_next` / `parallel_n64` or Ares/RMG):**
  1. **Main Menu 7-item Navigation:** Confirm `UNLEASHED` renders cleanly at `Y=215` below `CONTROLLER PAK`; Up/Down wraps `START GAME` ↔ `UNLEASHED` (`0x800BF7DE` `0 ↔ 6`, SFX `0x5B`); all 6 original items still work identically.
  2. **Unleashed Submenu, Controls, Banner Cleanup & Idle Timeout:** Enter/exit `UNLEASHED` 3× in a row and confirm no leaked/overlaid bottom-bar sprites at `Y=224..225` (`0x800BFEF4..0x800BFEFC`). Inside `UNLEASHED` (`0x800BF7C4 == 11`), confirm `CITY` + `PEORIA` and `RETURN TO MAIN MENU` render with zero leftover text. Test Left (`0 → 133` `CALEB'S CITY`), Right (`133 → 0` `PEORIA`), Confirm/A (`+10` cities), and B exit (`0x04010040`) from Row 0. Actively browse >30s and confirm `*(s16*)0x800D661C` stays low (no Attract Mode kick); leave idle >30s and confirm clean Attract Mode entry/exit.
  3. **Immediate New Game & Revert-to-Peoria (No Reboot):** Select `TOKYO` (grp 9) → exit → `START GAME` immediately → confirm Tokyo loads (`0x800DB0AA == 9`, `0x800DB0A6 == 0`). Pause → Quit → enter `UNLEASHED` → set back to `PEORIA` (0) → `START GAME` → confirm Peoria loads (`0x800DB0AA == 0`, `0x800DB0A0 == 0`).
  4. **Distinct Secret Stages (`grp 14`) & Stage Clear:** Launch `WAREHOUSE` (`131`: watch `0x800DB0AA==14, 0x800DB0A6==2, 0x800DB0B4==2, 0x800DB0B2==0`) and `CALEB'S CITY` (`133`: `0x800DB0AA==14, 0x800DB0A6==4, 0x800DB0B4==4, 0x800DB0B2==0`); confirm distinct stage layouts and clean return to USA tour upon stage clear.
  5. **2P/3P Mode:** Select `TWO PLAYERS` / `THREE PLAYERS`, pick a foreign city, start game, confirm clean launch.
  6. **SRAM Persistence, Clamping & Soft Reset:** Save options with `city_idx = TOKYO`, reboot, confirm `*(u16*)0x803F2000` restores `TOKYO`. Test corrupting `city_idx >= 134` in `.sra` (with valid checksum) → clamps to `0` (`PEORIA`). Confirm `RESTORE GAME` still loads saved day (not `city_idx`). Confirm Soft Reset reloads cave cleanly.

## Review Log
| Date | Mode | Reviewer | Severity | Finding | Resolution |
| :- | :- | :- | :- | :- | :- |
| 2026-11-28 | SPEC | regression | Blocker | `ResetWorldTourProgress` (`0x8004D118`) runs *before* Main Menu (`0x80037EB8`), not on `START GAME`. | **Fix:** Removed Hook 4; invoke `Cave_ApplyCitySelect()` on Menu State `1` (`START GAME` only, verified exclusive writer `0x800122EC`) inside Hook 3, calling `ResetWorldTourProgress()` + applying `city_idx` (including `0`). |
| 2026-11-28 | SPEC | regression, ground_truth | Blocker / Major | Secret stages (`grp == 14`) index buildings/backgrounds via `0x800DB0B4` (not just `0x800DB0A6`) and check `0x800DB0B2 == 0` on stage clear (`0x8004D05C..0x8004D09C`). | **Fix:** `Cave_ApplyCitySelect` always clears `0x800DB0B2 = 0` and sets `0x800DB0B4 = (grp == 14) ? rem : 0`; corrected Section 6. |
| 2026-11-28 | SPEC | hook_safety | Major | `FUN_80014A6C` saves zero `$s0..$s7` registers; inline State 0/10/11/12 code could clobber caller's `$s*`. | **Fix:** Mandated in Hook 3 that `Cave_MenuStateDispatch` preserves `$s0..$s7` and `0x14/0x1C($sp)`, and every state handler runs via `jal` in its own balanced frame. |
| 2026-11-28 | SPEC | regression | Major | Active menu browsing >30s would trigger Attract Mode timeout (`*(s16*)0x800D661C > 0x707`). | **Fix:** Mandated halving `*(s16*)0x800D661C` on every input in `Cave_MainMenuState0` and `Cave_UnleashedLoop`. |
| 2026-11-28 | SPEC | ground_truth, regression | Major | Unverified button masks (C/L/R) and contradictory B-button role between Section 1 and Hook 3. | **Fix:** Reconciled Section 1 & Hook 3 to verified masks in F6: Left/Right `-1/+1`, Confirm/A (`0x11044110`) `+10` on Row 0 / exit on Row 1, Back/B (`0x04010040`, verified `0x80015790`) exits from any row. |
| 2026-11-28 | SPEC | regression | Major | Section 8 lacked tests for immediate New Game without reboot, revert-to-Peoria, distinct `grp 14` stages, 2P/3P, >30s active browse, `.sra` clamp, and Soft Reset. | **Fix:** Expanded Section 8 with concrete RAM-watch checks for all cases. |
| 2026-11-28 | SPEC | ground_truth, hook_safety, regression | Nit | F6 evidence offsets for `RIGHT`/`0x54`; liveness of `$v1/$a1` on fall-through; redundant `0x80068E00()` in State 11. | **Fix:** Updated F6 citations and removed redundant `0x80068E00()` call in State 11. |
| 2026-11-28 | SPEC | hook_safety (R2) | Major | `$a0` (`g_num_players_idx`) is live entering `0x80014B80` and required by State 5 Monster Select (`0x80014F60`). | **Fix:** Mandated preserving `$a0` (dispatch uses only `$t4`/`$at`) on the `2 <= state <= 9` fall-through path. |
| 2026-11-28 | SPEC | regression (R2) | Major / Nit | `Cave_UnleashedExit` must call `Menu_CleanupBanner()` (`0x80012E0C`) before `Menu_SetBanner(0)` to avoid leaking bottom-bar sprites; explicitly gate `Menu_Unleashed` & State 11 Up/Down on `g_menu_cooldown` (`0x800BF7D0 == 0`). | **Fix:** Added `0x80012E0C` call + 3× enter/exit test and explicit `0x800BF7D0` cooldown gates in Hook 3 & Section 8. |
| 2026-11-28 | DIFF | ground_truth | Nit | `PROJECT_CONTEXT.md` doc drift (Spec 2 symbols, BSS, `0x80085244` city-group table, `45.5%` cave usage); Spec 2 `Y=217` vs built `Y=215`. | **Fix:** Synced `PROJECT_CONTEXT.md` and Spec 2 (`Y=215`, `3,728 B / 45.5%`). |
| 2026-11-28 | DIFF | hook_safety | Nit | Spec 2 `Y=217` and `~3.1 KB` estimate vs built `Y=215` and `3,728 B (45.5%)`; 0 Blockers, 0 Majors across all hooks, o32 frames, and built ROM `CRC32 268C33A1`. | **Fix:** Updated Spec 2 `Y=215` and `3,728 B (45.5%)`. |
