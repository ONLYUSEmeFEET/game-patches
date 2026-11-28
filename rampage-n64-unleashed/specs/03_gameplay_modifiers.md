# Patch Spec: Spec 3 — Gameplay Modifiers & Expanded Unleashed Submenu

- **Project:** `rampage-world-tour-n64`
- **Target ROM:** `Rampage - World Tour (USA).z64` (12 MB / `0xC00000`, CRC32 `211119DD`)
- **Status:** Implemented (Goldfish Spec + DIFF Verified, 0 Blockers / 0 Majors)
- **Depends On:** Spec 1 (`01_boot_dma_and_sram.md`, Implemented), Spec 2 (`02_custom_menu_and_city_select.md`, Implemented)

---

## 1. Objective & Scope

Backport five core gameplay modifiers from *Rampage 2: Universal Tour* (and *Rampage World Tour Unleashed* GBC) into the custom **Unleashed Submenu** (Menu States `10/11/12`), persisted in Cartridge SRAM via the existing 16-byte `g_unleashed_opts` block (`CPU 0x803F2000`, SRAM `+0x6BC..+0x6CB`):

1. **Damage Friends (`ON` / `OFF`)** — Friendly Fire toggle. When `OFF`, disables all 6 Player-vs-Player hit/grab/stomp/projectile/special paths so teammates cannot hurt, stun, knock back, grab, or eat each other, while building/enemy hit checks continue normally.
2. **Share Lives (`OFF` / `ON`)** — When a player's health reaches `0` with `0` reserve lives, borrows `1` reserve life from the active teammate with the most reserve lives (if any has `>= 1`) and respawns with full health (`0x00640000`).
3. **Difficulty (`EASY` / `MEDIUM` / `HARD`)** — Scales incoming player damage in the central damage routine `FUN_8004b724` (`EASY = 0.5x`, `MEDIUM = 1.0x` vanilla, `HARD = 1.5x`).
4. **Lives Modifier (`DEFAULT` / `3` / `5` / `9` / `INF`)** — Sets starting total lives on New Game (`FUN_8005cd38` epilogue: `3 -> 2` reserves, `5 -> 4` reserves, `9 -> 8` reserves, `INF -> 9` reserves) and skips life consumption on death (`FUN_8002db68`) when set to `INF`.
5. **Damage Modifier (`GOD` / `0.5X` / `1X` / `2X`)** — Multiplies incoming player damage in `FUN_8004b724` (`GOD = 0x` with early return + no damage rumble, `0.5X`, `1X` vanilla, `2X`), leaving positive healing (`FUN_8004b90c`) untouched.

**Explicitly Out of Scope:**
- Sound Test (excluded by user).
- Playable V.E.R.N. (deferred to Spec 4).
- Modifying SRAM block format or version (all new options fit in `g_unleashed_opts + 0x02..+0x06`, with `0` = vanilla default for 100% backward compatibility with Spec 1/2 SRAM saves).

---

## 2. Verified Ground Truth & Addresses

All addresses below were verified via Ghidra (`ghidra-re`) and confirmed against the clean ROM (`roms/Rampage - World Tour (USA).z64`) using Capstone/byte reads (`CPU = ROM + 0x7FFFF400` for the boot segment).

### 2.1 Player Struct & Globals
- `g_players[3]`: `CPU 0x800BF868`, stride `0x1CC` (`3 × 0x1CC = 0x564` bytes). 1-based addressing in game code uses `0x800BF69C + id * 0x1CC` (`id ∈ {1, 2, 3}`).
  - `+0x00` (`u16`): player ID (`1`, `2`, `3`; `0` = inactive/unspawned)
  - `+0x02` (`s16`): `lives` (reserve lives; active health bar is 1 additional life)
  - `+0x04` (`s32`, 16.16 fixed-point): `health` (`0x00640000` = `100.0` max)
  - `+0x44` (`u16`, bit 0): `active` flag (`& 1`)
  - `+0x46` (`u16`): player action/state (`0x26`/`0x37` = dead/human)
  - `+0xAC` (`s32`, 16.16 fixed-point): `health_delta` (queued by `FUN_8004b90c`)
- `DAT_800dbb78` (`CPU 0x800DBB78`, `u16` / `sh`): PvP hit result flag cleared to `0` by `FUN_80057ee8` when no teammate is hit (`0x80058318: sh $zero, -0x4488($at)` where `$at = 0x800E0000`).

### 2.2 Persistent Options Struct (`g_unleashed_opts` @ `CPU 0x803F2000`, 16 bytes)
Persisted in SRAM `+0x6BC..+0x6CB` by Spec 1's `Sram_Save` / `Sram_Load`. **All-zeros = 100% vanilla behavior.**

| Offset | Type | Field | Valid Values & Vanilla Default (`0`) |
|---|---|---|---|
| `+0x00` | `u16` | `city_idx` | `0..133` (`0` = PEORIA) — Spec 2 |
| `+0x02` | `u8` | `damage_friends` | `0` = **ON** (vanilla), `1` = **OFF** |
| `+0x03` | `u8` | `share_lives` | `0` = **OFF** (vanilla), `1` = **ON** |
| `+0x04` | `u8` | `difficulty` | `0` = **MEDIUM** (`1.0x`), `1` = **EASY** (`0.5x`), `2` = **HARD** (`1.5x`) |
| `+0x05` | `u8` | `lives_mod` | `0` = **DEFAULT** (vanilla), `1` = **3**, `2` = **5**, `3` = **9**, `4` = **INF** |
| `+0x06` | `u8` | `damage_mod` | `0` = **1X** (vanilla), `1` = **2X**, `2` = **GOD** (`0x`), `3` = **0.5X** |
| `+0x07..+0x0F` | `u8[9]` | `reserved` | `0` (reserved for Spec 4+) |

**SRAM Load Clamping (`Sram_Load` in `src/sram_payload.py`):**
After copying the 16 bytes from `RAM_SRAM_BUF + 0x6BC` into `RAM_UNLEASHED_OPTS`:
- `city_idx >= 134` → `0`
- `damage_friends >= 2` → `0`
- `share_lives >= 2` → `0`
- `difficulty >= 3` → `0`
- `lives_mod >= 5` → `0`
- `damage_mod >= 4` → `0`

---

## 3. ROM Patch Sites & Byte Assertions

All 9 new hook sites are 8-byte `j <cave_target>; nop` trampolines inside the boot segment (`CPU = ROM + 0x7FFFF400`). None overlap any existing range in `allowed_ranges.json`.

| # | Function | CPU Range | ROM Range | Verified Original Bytes (8 B) | Original Disassembly | Purpose |
|---|---|---|---|---|---|---|
| H1 | `FUN_8002db68` | `0x8002DE4C..0x8002DE53` | `0x02EA4C..0x02EA53` | `84C30002 ACC00004` | `lh $v1, 2($a2); sw $zero, 4($a2)` | Share Lives + Infinite Lives on death |
| H2 | `FUN_80048f4c` | `0x80048F98..0x80048F9F` | `0x049B98..0x049B9F` | `962F0000 0002C0C0` | `lhu $t7, ($s1); sll $t8, $v0, 3` | Damage Friends OFF: Ground punch/grab PvP |
| H3 | `FUN_80049908` | `0x8004992C..0x80049933` | `0x04A52C..0x04A533` | `3C12800E 2652BB00` | `lui $s2, 0x800e; addiu $s2, $s2, -0x4500` | Damage Friends OFF: Air kick PvP |
| H4 | `FUN_8004b724` | `0x8004B724..0x8004B72B` | `0x04C324..0x04C32B` | `27BDFFE8 AFBF0014` | `addiu $sp, $sp, -0x18; sw $ra, 0x14($sp)` | Difficulty + Damage Modifier scaling |
| H5 | `FUN_8004c630` | `0x8004C630..0x8004C637` | `0x04D230..0x04D237` | `3C0E800E 95CEB788` | `lui $t6, 0x800e; lhu $t6, -0x4878($t6)` | Damage Friends OFF: Stomp/head-bounce PvP |
| H6 | `FUN_800557f4` | `0x800557F4..0x800557FB` | `0x0563F4..0x0563FB` | `27BDFFD0 AFB40028` | `addiu $sp, $sp, -0x30; sw $s4, 0x28($sp)` | Damage Friends OFF: Thrown projectile PvP |
| H7 | `FUN_80057ee8` | `0x80057EE8..0x80057EEF` | `0x058AE8..0x058AEF` | `27BDFFB8 3C0E800E` | `addiu $sp, $sp, -0x48; lui $t6, 0x800e` | Damage Friends OFF: Grab/combo/eat PvP |
| H8 | `FUN_800596d4` | `0x800596D4..0x800596DB` | `0x05A2D4..0x05A2DB` | `27BDFFC8 AFB30020` | `addiu $sp, $sp, -0x38; sw $s3, 0x20($sp)` | Damage Friends OFF: Special/roar PvP |
| H9 | `FUN_8005cd38` | `0x8005CE4C..0x8005CE53` | `0x05DA4C..0x05DA53` | `27BD0018 03E00008` | `addiu $sp, $sp, 0x18; jr $ra` | New Game Starting Lives (`3 / 5 / 9 / INF`) |

Plus existing shared ranges:
- `ROM 0xBC8000..0xBC9FFF` (`CPU 0x803F0000..0x803F1FFF`, 8,192 B): Shared code/rodata cave. Current usage (Specs 1+2): `3,728 B` (`45.5%`). Estimated Spec 3 addition: `~1,800 B` → total `~5,528 B` (`67.5%`, `~2,664 B` still free).
- `ROM 0x000010..0x000017`: CIC-6102 CRC1/CRC2 recalculated on build.

---

## 4. Detailed Hook & Cave Routine Specifications

### 4.1 `Cave_DeathLivesHook` (Target of H1 @ `0x8002DE4C`)
- **Entry State:** `$a2` = `Player *p`; `$a0`, `$a1`, `$a3`, `$ra`, `$sp`, `$s0..$s7` must be preserved (`$a0` is live through `0x8002DFB8: bne $a0, $v0, 0x8002dfc4`).
- **Registers Clobbered:** `$v1` (output), `$t0..$t7`, `$at`.
- **Logic:**
  1. Execute displaced `lh $v1, 2($a2)` and `sw $zero, 4($a2)`.
  2. Load `u8 lives_mod = *(u8*)(RAM_UNLEASHED_OPTS + 5)`.
  3. If `lives_mod == 4` (**INF**):
     - If `$v1 < 0`, set `$v1 = 0`.
     - Set `$v1 = $v1 + 1` (so `0x8002DE54: bnez $v1, 0x8002df7c` branches to respawn, and `0x8002DF84: addiu $t2, $v1, -1; sh $t2, 2($a2)` restores `p->lives` unchanged while setting `p->health = 0x00640000`).
     - Jump to `0x8002DE54; nop`.
  4. If `$v1 > 0` (`bgtz $v1`): jump to `0x8002DE54; nop` (normal respawn & decrement; using `bgtz` defensively prevents a hypothetically negative `p->lives` from underflowing further). If `$v1 < 0`, clamp `$v1 = 0`.
  5. Load `u8 share_lives = *(u8*)(RAM_UNLEASHED_OPTS + 3)`. If `share_lives == 0`: jump to `0x8002DE54; nop` (normal death).
  6. Scan `g_players[0..2]` (`$t0 = 0x800BF868`, `$t1 = 3`, stride `0x1CC`), tracking `$t2 = best_donor (0)`, `$t3 = best_lives (0)`:
     - If `$t0 == $a2`: skip.
     - If `(*(u16*)($t0 + 0x44) & 1) == 0`: skip (inactive).
     - Load `$t4 = *(s16*)($t0 + 2)`.
     - If `$t4 > $t3` (`slt $at, $t3, $t4; bnez $at`): `$t3 = $t4`, `$t2 = $t0`.
  7. If `$t2 != 0`:
     - `$t3 = $t3 - 1`; `sh $t3, 2($t2)` (decrement donor's reserve lives).
     - `$v1 = 1` (causes `0x8002DE54` to branch to respawn, writing `0` to `$a2->lives` and `0x00640000` to `$a2->health`).
  8. Jump to `0x8002DE54; nop`.

### 4.2 `Cave_ApplyStartLives` (Target of H9 @ `0x8005CE4C`) + `Cave_ApplyCitySelect` Fix
- **New-Game Routing Fix (`Cave_ApplyCitySelect` in `src/menu_payload.py`):**
  - In `FUN_80038c50` (`0x80038D60..0x80038D68`), when not in Attract Mode (`DAT_800bf786 != 0x120`) and dev level-select is off (`DAT_8007c030 == 0`), `FUN_80038c50` checks `RAM_DAY_CURRENT (0x800DB09E)`: if `0`, it calls `FUN_8005cd38()` (New Game player spawn + H9); if non-zero, it calls `FUN_8005cb90()` (stage-transition restore) and skips `FUN_8005cd38()`.
  - Therefore, `Cave_ApplyCitySelect` MUST leave `RAM_DAY_CURRENT (0x800DB09E) = 0` (already zeroed by `FN_RESET_WORLD_TOUR`) for all 134 cities `0..133`! City selection itself is driven by `RAM_CITY_GROUP (0x800DB0AA)`, `RAM_CITY_USA_IDX (0x800DB0A0)`, `RAM_CITY_SUB_IDX (0x800DB0A6)`, `RAM_CITY_GRP_CNT (0x800DB0A8)`, `RAM_DAY_COPY (0x800DB0A4)`, and `RAM_SECRET_STAGE_IDX (0x800DB0B4)`. Leaving `0x800DB09E = 0` ensures New Game ALWAYS enters `FUN_8005cd38()` → H9 on the first city, and subsequent cities naturally advance `0x800DB09E` (`0 -> 1 -> ...`) into `FUN_8005cb90()`.
- **Entry State (`Cave_ApplyStartLives` @ `0x8005CE4C`):** Both P3-inactive (`0x8005CE08: beq $t1, $zero, 0x8005ce4c` with delay slot `lw $ra, 0x14($sp)`) and P3-active (`0x8005CE48: lw $ra, 0x14($sp)`) converge at `0x8005CE4C` with `$ra` already restored.
- **Registers Clobbered:** `$t0..$t4`, `$at`. Leaf routine (no `jal`).
- **Logic:**
  1. Check Attract Mode: load `*(u16*)0x800BF786`; if `== 0x120`, skip straight to Step 6 (keep vanilla demo monster lives).
  2. Load `u8 lives_mod = *(u8*)(RAM_UNLEASHED_OPTS + 5)`.
  3. If `lives_mod == 0` or `lives_mod >= 5`: skip straight to Step 6.
  4. Look up reserve lives from 5-byte table `tbl_start_lives = [0, 2, 4, 8, 9]` (`3/5/9/INF` total lives).
  5. Loop `i = 0..2` over `g_players[i]` (`0x800BF868`, stride `0x1CC`):
     - If `*(u16*)p != 0`: `sh $t2, 2(p)`.
  6. Execute displaced `addiu $sp, $sp, 0x18; jr $ra; nop`.

### 4.3 `Cave_DamageScale` (Target of H4 @ `0x8004B724`)
- **Entry State:** `$a0` = positive damage (16.16 fixed-point), `$a1` = `Player *p`. Stack not yet adjusted.
- **Registers Clobbered:** `$a0` (scaled damage), `$t0`, `$t1`, `$at`. Preserves `$a1`, `$ra`, `$sp`, `$s0..$s7`.
- **Logic:**
  1. Load `u8 damage_mod = *(u8*)(RAM_UNLEASHED_OPTS + 6)`.
  2. If `damage_mod == 2` (**GOD**): `jr $ra; nop` (zero damage, zero damage rumble; healing calls `FUN_8004b90c` directly and is unaffected).
  3. If `$a0 <= 0` (`blez $a0`): branch directly to **Step 7** (displaced prologue), bypassing Steps 4–6 so a non-positive `$a0` is never clamped to `1`.
  4. Load `u8 difficulty = *(u8*)(RAM_UNLEASHED_OPTS + 4)`:
     - `difficulty == 1` (**EASY**): `sra $a0, $a0, 1` (`0.5x`)
     - `difficulty == 2` (**HARD**): `sra $t0, $a0, 1; addu $a0, $a0, $t0` (`1.5x`)
     - `difficulty == 0` (**MEDIUM**): unchanged (`1.0x`)
  5. Apply `damage_mod`:
     - `damage_mod == 1` (**2X**): `sll $a0, $a0, 1`
     - `damage_mod == 3` (**0.5X**): `sra $a0, $a0, 1`
     - `damage_mod == 0` (**1X**): unchanged
  6. Clamp: if `$a0 <= 0`, set `$a0 = 1`.
  7. Execute displaced `addiu $sp, $sp, -0x18; sw $ra, 0x14($sp)` and `j 0x8004B72C; nop`.

### 4.4 Friendly Fire PvP Hooks (Targets of H2, H3, H5, H6, H7, H8)
All 6 check `u8 damage_friends = *(u8*)(RAM_UNLEASHED_OPTS + 2)` (`0` = ON, `1` = OFF):

- **`Cave_PvpGround` (H2 @ `0x80048F98`):**
  - Preserves `$s1`, `$v0`, `$a3`, `$ra`, `$sp`, `$s0`. Uses `$t0`, `$at`.
  - If `damage_friends != 0`: `j 0x80049164; nop` (skips the 3-player PvP loop directly to building/enemy hit checks!).
  - Else: execute displaced `lhu $t7, 0($s1); sll $t8, $v0, 3` and `j 0x80048FA0; nop`.
- **`Cave_PvpAir` (H3 @ `0x8004992C`):**
  - Preserves `$s1`, `$a3`, `$ra`, `$sp`, `$s0`. Uses `$t0`, `$at`.
  - If `damage_friends != 0`: `j 0x80049AD4; nop` (skips the 3-player PvP loop directly to building/enemy hit checks, which reloads `$s2` itself at `0x80049AD8`!).
  - Else: execute displaced `lui $s2, 0x800E; addiu $s2, $s2, -0x4500` and `j 0x80049934; nop`.
- **`Cave_PvpStomp` (H5 @ `0x8004C630`):**
  - Stack not yet adjusted. Uses `$t0`, `$at`.
  - If `damage_friends != 0`: `jr $ra; nop`.
  - Else: execute displaced `lui $t6, 0x800E; lhu $t6, -0x4878($t6)` and `j 0x8004C638; nop`.
- **`Cave_PvpProjectile` (H6 @ `0x800557F4`):**
  - Stack not yet adjusted. Uses `$t0`, `$at`.
  - If `damage_friends != 0`: `jr $ra; nop`.
  - Else: execute displaced `addiu $sp, $sp, -0x30; sw $s4, 0x28($sp)` and `j 0x800557FC; nop`.
- **`Cave_PvpGrabEat` (H7 @ `0x80057EE8`):**
  - Stack not yet adjusted. Uses `$t0`, `$at`.
  - If `damage_friends != 0`: clear `*(u16*)0x800DBB78 = 0` (`lui $at, 0x800E; sh $zero, -0x4488($at)`) and `jr $ra; nop`.
  - Else: execute displaced `addiu $sp, $sp, -0x48; lui $t6, 0x800E` and `j 0x80057EF0; nop`.
- **`Cave_PvpSpecial` (H8 @ `0x800596D4`):**
  - Stack not yet adjusted. Uses `$t0`, `$at`.
  - If `damage_friends != 0`: `jr $ra; nop`.
  - Else: execute displaced `addiu $sp, $sp, -0x38; sw $s3, 0x20($sp)` and `j 0x800596DC; nop`.

---

## 5. Expanded Unleashed Submenu UI (7 Rows)

Replaces the 2-row Spec 2 submenu with a data-driven 7-row submenu inside `src/menu_payload.py` (States `10/11/12` unchanged; `RAM_UNLEASHED_CURSOR` @ `0x803F2010` now ranges `0..6`):

| Row | Y | Label (`X=60`, Left) | Value (`X=270`, Centered) | Object IDs (`unsel / sel / val`) | Left / Right | Confirm (A/START) |
|---|---|---|---|---|---|---|
| 0 | 85 | `CITY` | `<city_name>` (`0..133`) | `0x0420 / 0x0421 / 0x0430` | -1 / +1 (wrap 134) | +10 fast scroll |
| 1 | 103 | `DAMAGE FRIENDS` | `ON` / `OFF` | `0x0422 / 0x0423 / 0x0431` | Toggle `0 <-> 1` | Toggle `0 <-> 1` |
| 2 | 121 | `SHARE LIVES` | `OFF` / `ON` | `0x0424 / 0x0425 / 0x0432` | Toggle `0 <-> 1` | Toggle `0 <-> 1` |
| 3 | 139 | `DIFFICULTY` | `EASY` / `MEDIUM` / `HARD` | `0x0426 / 0x0427 / 0x0433` | Step `EASY <-> MEDIUM <-> HARD` | Step right |
| 4 | 157 | `LIVES` | `DEFAULT` / `3` / `5` / `9` / `INF` | `0x0428 / 0x0429 / 0x0434` | -1 / +1 (wrap 5) | +1 |
| 5 | 175 | `DAMAGE` | `GOD` / `0.5X` / `1X` / `2X` | `0x042A / 0x042B / 0x0435` | Step `GOD <-> 0.5X <-> 1X <-> 2X` | Step right |
| 6 | 199 | `RETURN TO MAIN MENU` | *(none)* | `0x042C / 0x042D / —` | — | Exit to State 12 |

- **Object ID Range:** `0x0420..0x0435` (22 IDs, contiguous; `Cave_UnleashedExit` kills `0x0420..0x0435` in a single loop before calling `FN_MENU_CLEANUP_BANNER`). Verified free of collisions with vanilla IDs (`<= 0x0415`) and Main Menu 7th item (`0x0416/0x0417`).
- **Logical Cycling for Zero-Default Options:**
  - `difficulty` (`0=MEDIUM, 1=EASY, 2=HARD`): `next_right = [2, 0, 1]` (`EASY->MEDIUM->HARD->EASY`), `next_left = [1, 2, 0]`.
  - `damage_mod` (`0=1X, 1=2X, 2=GOD, 3=0.5X`): `next_right = [1, 2, 3, 0]` (`GOD->0.5X->1X->2X->GOD`), `next_left = [3, 0, 1, 2]`.
- **Up/Down Navigation:** Wraps `0..6`, kills/redraws only the old and new row labels (not all 14 objects!) for snappy 60 fps responsiveness, sets cooldown `0x0B`, halves idle timer, plays `SFX_CURSOR` (`0x5B`).
- **B Button:** Exits from any row to State 12 (`SFX_CONFIRM`).

---

## 6. Allowed Ranges Delta (`allowed_ranges.json`)

Add the 9 new 8-byte hook ranges (`H1..H9`) from Section 3 to `rampage-world-tour-n64/allowed_ranges.json`. No existing ranges are widened or moved.

---

## 7. Risks & Edge Cases

1. **`$a0` liveness in `FUN_8002db68`:** `$a0` is compared at `0x8002DFB8`. `Cave_DeathLivesHook` must NOT modify `$a0`, `$a1`, `$a2`, `$a3`, `$ra`, or `$s0..$s7`.
2. **Loop-back branch at `0x8004915C` (`FUN_80048f4c`):** Branches back to `0x80048F98` (H2). When `damage_friends == 0` (ON), `Cave_PvpGround` runs displaced instructions and returns to `0x80048FA0` on every iteration (3 iterations max, ~18 extra cycles); when `OFF`, it jumps to `0x80049164` on iteration 1 and never loops.
3. **`FUN_80057ee8` hit flag (`0x800DBB78`):** Callers read `*(u16*)0x800DBB78` to know if a grab/eat occurred. `Cave_PvpGrabEat` explicitly zeroes `*(u16*)0x800DBB78` before returning when `damage_friends == OFF`.
4. **Mid-game join with `LIVES: INF`:** If P2/P3 joins mid-game via `FUN_8003969c` with `p->lives == 0`, `Cave_DeathLivesHook` still sets `$v1 = p->lives + 1 = 1` so the player respawns with full health and never loses their last life.
5. **Cave space:** Monitor build output to confirm total cave size stays well under `8,192 B` (`ROM 0xBC8000..0xBC9FFF`).

---

## 8. QA & Verification Plan

1. **Automated Build Checks (`python rampage-world-tour-n64/build_patch.py`):**
   - Clean ROM CRC32 (`211119DD`) + all byte assertions pass (`H1..H9` + Specs 1 & 2).
   - Capstone disassembly round-trip verification passes on all assembled cave instructions.
   - `verify_diff` passes with `0` unauthorized bytes.
   - Cave usage `< 8,192 B`.
   - CIC-6102 CRC1/CRC2 recalculated; BPS round-trip byte-identical.
2. **Emulator Runtime QA Checklist (RetroArch `mupen64plus_next` / Ares / RMG):**
   - *(Note: `tools.emu.ramcheck` is unavailable for N64 `.z64` because `tools/emu/libretro.py` lacks OpenGL HW-render support.)*
   - **Menu & SRAM:** Open `UNLEASHED`, cycle all 7 rows (Up/Down wrap, Left/Right/A wrap), exit with B and `RETURN TO MAIN MENU` — zero leftover text sprites, no crash. Save in Save menu, hard reset, load — all 6 Unleashed options restored.
   - **Damage Friends OFF:** 2P/3P game: punch, air-kick, stomp, grab, roar, and throw objects at teammate → zero damage/stun/knockback, while punches still damage buildings/enemies behind teammate.
   - **Share Lives ON:** 2P game: P1 dies at 0 reserve lives while P2 has `>= 1` reserve life → P2 loses 1 life, P1 respawns at full health. When P2 also has 0 reserves → P1 dies normally.
   - **Difficulty + Damage Mod:** Verify `GOD` takes 0 damage and 0 damage rumble while eating food still heals; verify `HARD + 2X` deals `3x` damage; `EASY + 0.5X` deals `0.25x` damage.
   - **Lives Mod:** Verify `3 / 5 / 9` starting lives on New Game (`p->lives = 2 / 4 / 8`) and `INF` respawns endlessly without decrementing `p->lives`.
