# Patch Spec: Phase 2 Milestone 2A — 128-Byte EEPROM Persistence, 3-Slot Seeded Determinism, Frame-Cap & DX Options Menu

- **Project:** `alien-vs-predator-dx`
- **Target ROM:** `roms/Alien vs Predator (World).j64`, CRC32 `DC187F82`, size `4,194,304` bytes (`0x400000`) → expanded to `6,291,456` bytes (`0x600000`, 6 MiB flat)
- **CPU / ISA:** Motorola 68000 (Big-Endian) + Atari Jaguar Tom GPU / Jerry DSP
- **Address mapping:**
  - Cartridge ROM: `CPU = 0x00800000 + file_offset` (base `$800000..$BFFFFF`, expansion cave `$C00000..$DFFFFF`)
  - Unpacked 68000 DRAM binary: `DRAM $00008000..$0002EE57` (`159,320` bytes); `dram_offset = cpu_addr - 0x008000`.
- **Status:** Implemented (v0.2-2a; Goldfish DIFF review passed)

## 1. Goal
Build the Phase 2A persistent infrastructure on top of Phase 1's 6 MiB expansion and boot-time DRAM patcher:
1. **128-Byte Stock EEPROM Persistence (`$0004BFEC..$0004C003`):** Store a DX magic tag (`$A5D1`), global 16-bit `dx_flags`, and 3 per-slot 16-bit `rng_seed` values in the **24 unused tail bytes** of retail AVP's 128-byte 93C46 EEPROM mirror (`cartcopy[100..123]`), keeping all 3 retail save slots (`0..59`), all 5 high scores (`60..99`), and the retail checksum (`Check_EE`) 100% intact, with automatic non-destructive migration for blank or vanilla `.eep` files.
2. **3-Slot Seeded Determinism (Option A):** Each save slot stores its own 16-bit `rng_seed`. Reloading a slot seeds AVP's native PRNG (`$00030AA4/$00030AA6`) deterministically per sublevel inside `RAND_SET` (`$000153FA`), so item and enemy placements stay consistent across reloads. Starting a New Game rolls a fresh non-zero seed.
3. **In-Game DX Options Menu + Frame Cap (`PERF_FRAME_CAP`, bits 11–12):** Pressing unused **Keypad `*`** in-game (when `#` is not held) freezes player/enemy logic and opens a native 3-line HUD banner menu (`DX OPTIONS`) where `Up/Down` selects an option (`ACID NERF`, `DX HONOR`, `1BTN CYC`, `CAP`, `SEED`), `Left/Right/A/B` toggles/cycles the setting (marking a dirty flag), and `*` or `C` closes the menu, flushes any dirty `dx_flags` change once to EEPROM via retail `Write_EE()` (`$00020212`), and resumes gameplay.

**Must NOT change:** Any of the 3 retail 20-byte save slots (`$4BF88..$4BFC3`), any of the 5 high scores (`$4BFC4..$4BFEB`), `* + #` soft reset, Phase 1 hooks 1–4, or any GPU/DSP/JOYSTICK hardware bus rules.

## 2. Verified Facts

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | Retail EEPROM mirror `cartcopy[128]` lives at `$0004BF88..$0004C007` (60 B = 3 save slots `$4BF88`, `$4BF9C`, `$4BFB0`; 40 B = 5 high scores `$4BFC4..$4BFEB`; **24 B unused `$4BFEC..$4C003`**; 4 B checksum `$4C004`). `Write_EE` (`$020212`) calls `Check_EE` (`$0201D4`: sums 31 longs `$4BF88..$4C003`, `eori.l #$1234FAC3`) and writes all 64 words via `eewrite` (`$020240`, keeps `JOYSTICK` bit 8 `$0100` set). | DRAM `0x18198..0x1823C` | `$00020198..$0002023C` | `peek` + Capstone disasm of `Init_EE`/`Check_EE`/`Read_EE`/`Write_EE`/`eewrite`. |
| F2 | Startup calls `Init_EE` at `$000085F2` (`4E B9 00 02 01 98`) and video/region init (`$00009022`, which sets `AVP_VBCOUNT` at `$0002EEA0.w` = `5` NTSC / `4` PAL) at `$00008608`. `$0002EE84.l` (low word `$0002EE86.w`) is the 32-bit VBlank frame timer. | DRAM `0x005F2`, `0x00608`, `0x00F32` | `$000085F2`, `$00008608`, `$0002EE84` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F3 | `SaveGame` at `$0000D202..$0000D20D` pops 32-bit slot `d0.l` (`0..2`), calls `MakeSave` (`$0000D0CE`, `61 00 FE C8`, checks unsigned `d0.l <= 2`), then calls `Write_EE` (`$00020212`, `4E B9 00 02 02 12`). | DRAM `0x05202..0x0520D` | `$0000D202..$0000D20D` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F4 | `LoadGame` (`$00008890..$000088A6`) writes the loaded slot pointer (`$4BF88`, `$4BF9C`, or `$4BFB0`) into `$0004BF70.l` (`savegame`); `$0000C404` clears `$0004BF70.l` after load so subsequent New Games see `0`. | DRAM `0x00890..0x008A6`, `0x04404` | `$00008890..$000088A6`, `$0000C404` | `peek` + Capstone disasm of `dram_008000.bin` (`$0F61C` reads `$4BF70.l`). |
| F5 | Native PRNG seed `$0000F68C` (`33 F9 00 F0 00 04 00 03 0A A4`, called from player init `$0000F5F6` on New Game and Load Game after video init `$009022` and before `$00C404`) copies `HC`/`VC` into `$00030AA4.w`/`$00030AA6.w`; `RAND_SET` (`$000153FA`: `3A 39 00 02 F1 DA`) calls `$0000F6A2` to spawn level items/enemies. | DRAM `0x0768C`, `0x0D3FA` | `$0000F68C`, `$000153FA` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F6 | Main in-level loop `$0000C576..$0000C5AA` executes `jsr $0000F7AE.l` (`4E B9 00 00 F7 AE`, whose first instruction `bsr.w $00008DF0` polls the joypad) then `jsr $00015478.l` (`4E B9 00 01 54 78`, AMPs), followed by HUD update (`$00C59A: bsr.w $D418`), VBlank swap (`$00C59E: bsr.w $D3C8`), HUD overlay (`$00C5A2: bsr.w $D422`), and Pause check (`$00C5A6: bsr.w $CA3C`). | DRAM `0x04576..0x045AA` | `$0000C576..$0000C5AA` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F7 | HUD 3-line message banner (`$00039834 = AVP_NEW_MESSAGE`) accepts a 24-byte struct `{ $00FF00FF, ptr_l1, ptr_l2, ptr_l3, $00FF0005, 0 }` with Pascal-length-prefixed strings. `$0135E4` reads `$00039834.l` and loads its `info` word into `$00039838.l` (`msg_info`, status byte `$0003983B`); clearing `$00039834.l` and `$00039838.l` suppresses drawing cleanly. Font table at `$000255F8` (`41 5A 23 23 30 39 3A 3A 00`) supports `A-Z`, `#`, `0-9`, `:`, and space (`0x20`); max 14 chars/line (`14 * 13 = 182 <= 192` px). | DRAM `0x1D2D8`, `0x1D5F8`, `0x0B5E4` | `$000252D8`, `$000255F8`, `$000135E4` | `peek` + Capstone disasm of `dram_008000.bin`. |

## 3. Hypotheses (unverified)

| # | Hypothesis | How it will be verified before/after implementation |
| :- | :--- | :--- |
| H1 | Calling retail `Write_EE()` (`$00020212`) on boot auto-migration (`$000085F2`) and once on DX Options Menu close (`$0000C576`) completes cleanly without audio/video glitches or VBlank lockups in BigPEmu and on real Jaguar hardware. | Toggle options in BigPEmu, close menu, hard-reset/relaunch the ROM, and verify `dx_flags` persists in `.eep` with zero audio/video glitches. |
| H2 | Refreshing `$00039834 = #$0004F020` every frame while `dx_menu_open != 0` keeps the 3-line HUD banner steadily visible without flicker, and clearing `$00039834`/`$00039838` on exit clears it cleanly. | Open, navigate, toggle, and close the DX Options Menu in BigPEmu across Marine, Predator, and Alien campaigns. |
| H3 | `$0004F000..$0004F07F` (128 bytes inside the statically unreferenced `$0004F000..$0004FBF7` gap) is never written by Tom GPU, Blitter, or Jerry DSP across boot, title, level load, pause, and combat. | Verify `$0004F000..$0004F07F` in BigPEmu memory viewer (including sentinel pattern in `$0004F060..$0004F07F`) across Marine/Predator/Alien campaigns and sublevel transitions. |

## 4. Hook Sites

*(Hooks 0–4 from Phase 1 remain intact. `dx_boot_init` at `$00C00000` uses a compact table-driven patch loop inside `$C00000..$C000FF` to patch Hooks 1–9 into DRAM and clear `$0004F000..$0004F01F`. `M68kAsm` adds 16-bit `bra_w`/`beq_w`/`bne_w` helpers for Hook 9.)*

### Hook 5: `hook_dram_init_ee` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$000085F2..$000085F7` (6 bytes; `dram_008000.bin` offset `0x005F2`)
- **Original bytes (unpacked DRAM):** `4E B9 00 02 01 98` (`jsr $00020198.l` = `Init_EE`)
- **Replacement:** `jsr $00C00300.l` (`4E B9 00 C0 03 00`)
- **Register contract:** Preserves `d0-d4/a0` via `movem.l` (covering `eewrite`'s `d4.w` clobber); stack balance `0`.
- **Behavior (`$00C00300`, `dx_init_ee`, ~118 B in `$C00300..$C0037F`, `128 B` slot):**
  1. `clr.b $0004F002.l` (`dx_menu_open = 0`) and `clr.b $0004F004.l` (`dx_menu_dirty = 0`) so `* + #` soft reset always starts with the menu closed.
  2. `jsr $00020198.l` (retail `Init_EE`: reads 64 words into `$4BF88..$4C007`, validates retail checksum or runs `Default_EE`).
  3. `cmpi.w #$A5D1, $0004BFEC.l`; if equal → `move.w $0004BFEE.l, $0004F000.l` (`dx_flags`) and `rts`.
  4. Else (auto-migrate blank or vanilla `.eep` without touching slots `0..2` or high scores):
     - `move.w #$A5D1, $0004BFEC.l`, `move.w #$00E0, $0004BFEE.l`, `move.w #$00E0, $0004F000.l`
     - `move.w #$ACE1, $0004BFF0.l`, `move.w #$B33F, $0004BFF2.l`, `move.w #$CAFE, $0004BFF4.l`
     - Clear `$0004BFF6..$0004C003` (14 bytes)
     - `jsr $00020212.l` (`Write_EE`) and `rts`.

### Hook 6: `hook_dram_save_seed` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$0000D204..$0000D20D` (10 bytes; `dram_008000.bin` offset `0x05204`)
- **Original bytes (unpacked DRAM):** `61 00 FE C8 4E B9 00 02 02 12` (`bsr.w $0000D0CE; jsr $00020212.l`)
- **Replacement:** `jsr $00C00380.l; nop; nop` (`4E B9 00 C0 03 80 4E 71 4E 71`)
- **Register contract:** Input `d0.l` = save slot (`0..2`). Saves/restores `d0.l` across `MakeSave` via stack; `a0`/`d4` are already clobbered by `MakeSave`/`Write_EE` (live `a3` untouched). Stack balance `0`.
- **Behavior (`$00C00380`, `dx_save_slot_seed`, ~64 B in `$C00380..$C003DF`, `96 B` slot):**
  1. `move.l d0, -(sp)` → `jsr $0000D0CE.l` (`MakeSave`) → `move.l (sp)+, d0`.
  2. `cmpi.l #2, d0; bhi.s .sync_flags` → `add.w d0, d0; lea $0004BFF0.l, a0; move.w $0004F008.l, (0, a0, d0.w)`.
  3. `.sync_flags:` `move.w #$A5D1, $0004BFEC.l`; `move.w $0004F000.l, $0004BFEE.l`.
  4. `jsr $00020212.l` (`Write_EE`) and `rts`.

### Hook 7: `hook_dram_init_seed` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$0000F68C..$0000F695` (10 bytes; `dram_008000.bin` offset `0x0768C`)
- **Original bytes (unpacked DRAM):** `33 F9 00 F0 00 04 00 03 0A A4` (`move.w $00F00004.l, $00030AA4.l`)
- **Replacement:** `jsr $00C003E0.l; nop; nop` (`4E B9 00 C0 03 E0 4E 71 4E 71`)
- **Register contract:** Preserves `d0/d1/a0` via `movem.l`. Stack balance `0`.
- **Behavior (`$00C003E0`, `dx_init_active_seed`, ~142 B in `$C003E0..$C0047F`, `160 B` slot):**
  1. `clr.b $0004F002.l` (`dx_menu_open = 0`) and `clr.b $0004F004.l` (`dx_menu_dirty = 0`).
  2. If `$0004F006.w == 0`: `move.w $0002EEA0.l, $0004F006.l` (capture stock `AVP_VBCOUNT`: 5 NTSC / 4 PAL).
  3. Read `$0004BF70.l` (`savegame`):
     - `$0004BF88` → `d0 = $0004BFF0.w` (Slot 0 seed)
     - `$0004BF9C` → `d0 = $0004BFF2.w` (Slot 1 seed)
     - `$0004BFB0` → `d0 = $0004BFF4.w` (Slot 2 seed)
     - Else (New Game) → `d0 = $00F00004.w ^ $00F00006.w ^ $0002EE86.w`
  4. If `d0 == 0` → `move.w #$ACE1, d0`. Store `d0` in `$0004F008.w` (`dx_active_seed`), `$0004F00A.w` (`dx_rng_state`), and `$00030AA4.w`.

### Hook 8: `hook_dram_rand_set` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$000153FA..$000153FF` (6 bytes; `dram_008000.bin` offset `0x0D3FA`)
- **Original bytes (unpacked DRAM):** `3A 39 00 02 F1 DA` (`move.w $0002F1DA.l, d5`)
- **Replacement:** `jsr $00C00480.l` (`4E B9 00 C0 04 80`)
- **Register contract:** Preserves `d0/d1` via `movem.l`, sets `d5.w = $0002F1DA.w` (displaced instruction). Stack balance `0`.
- **Behavior (`$00C00480`, `dx_seed_level_rng`, ~74 B in `$C00480..$C004DF`, `96 B` slot):**
  1. `d0 = $0004F008.w` (`dx_active_seed`; if `0`, `move.w #$ACE1, d0`), `d1 = $0002F5AA.w` (`AVP_CUR_LEVEL`).
  2. `mulu.w #$1021, d1`; `eor.w d1, d0`; if `d0 == 0` → `move.w #$ACE1, d0`; write `d0` to `$00030AA4.w`.
  3. `eori.w #$ACE1, d0`; `add.w $0002F5AA.w, d0`; if `d0 == 0` → `move.w #$ACE1, d0`; write `d0` to `$00030AA6.w`.
  4. Displaced: `move.w $0002F1DA.l, d5`; `rts`.

### Hook 9: `hook_dram_dx_options_menu` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$0000C576..$0000C581` (12 bytes; `dram_008000.bin` offset `0x04576`)
- **Original bytes (unpacked DRAM):** `4E B9 00 00 F7 AE 4E B9 00 01 54 78` (`jsr $0000F7AE.l; jsr $00015478.l`)
- **Replacement:** `jsr $00C00500.l; nop; nop; nop` (`4E B9 00 C0 05 00 4E 71 4E 71 4E 71`)
- **Register contract:** Saves/restores `d0-d4/a0-a2` via `movem.l` (covering `eewrite`'s `d4.w` clobber); when menu is closed, executes `jsr $0000F7AE.l; jsr $00015478.l` identically to retail. Stack balance `0`.
- **Behavior (`$00C00500`, `dx_options_menu_hook`, `812 B` in `$C00500..$C008FF`, `1,024 B` slot):**
  1. **Apply `PERF_FRAME_CAP` (bits 11–12 of `dx_flags` at `$0004F000.w`)** to `AVP_VBCOUNT` (`$0002EEA0.w`):
     - First guard: if `$0004F006.w == 0`, copy `$0002EEA0.w` → `$0004F006.w` so `AVP_VBCOUNT` can never be zeroed.
     - `00` = Stock (`$0004F006.w`), `01` = 15 FPS NTSC (`5`), `10` = 20 FPS NTSC (`4`), `11` = Uncapped (`2`).
  2. **If `dx_menu_open` (`$0004F002.b`) == 0:**
     - Check Keypad `*` edge (`btst #0, $0002EE61.l` == 0) AND `#` NOT held (`btst #0, $0002EE6B.l` != 0).
     - If not pressed: restore regs, `jsr $0000F7AE.l; jsr $00015478.l; rts`.
     - If pressed: `move.b #1, $0004F002.l`, `clr.b $0004F004.l` (`dx_menu_dirty = 0`), consume `*` edge (`bset #0, $0002EE61.l`), render HUD banner, restore regs, `rts` (freezes gameplay).
  3. **If `dx_menu_open != 0` (gameplay frozen, 3D view + HUD banner live):**
     - **Poll joypad first:** `jsr $00008DF0.l` (clobbers `d0-d3` inside our saved reg block; refreshes `$0002EE60`/`$0002EE68` and keeps `* + #` soft reset active!).
     - **`*` edge (`$2EE61` bit 0, `#` not held) OR `C` edge (`$2EE62` bit 5):**
       - `clr.b $0004F002.l` (`dx_menu_open = 0`)
       - `bset #0, $0002EE61.l` (consume `*` edge so Frame M+1 Step 2 cannot immediately re-open!)
       - `clr.l $00039834.l; clr.l $00039838.l` (clear HUD banner)
       - If `dx_menu_dirty` (`$0004F004.b`) != 0: `clr.b $0004F004.l`, `move.w #$A5D1, $0004BFEC.l`, `move.w $0004F000.l, $0004BFEE.l`, `jsr $00020212.l` (`Write_EE` called **once** on close!).
       - Restore regs, `rts`.
     - **`Up` edge (`$2EE61` bit 4):** decrement `dx_menu_idx` (`$0004F003.b`, wrap `0 -> 4`).
     - **`Down` edge (`$2EE61` bit 5):** increment `dx_menu_idx` (`$0004F003.b`, wrap `4 -> 0`).
     - **`Left` (`$2EE61` bit 6) / `Right` (`$2EE61` bit 7) / `A` (`$2EE60` bit 5) / `B` (`$2EE60` bit 1) edge:**
       - Row `0`: toggle bit 6 (`OPT_ACID_NERF`), set `dx_menu_dirty = 1`
       - Row `1`: toggle bit 7 (`OPT_DX_HONOR`), set `dx_menu_dirty = 1`
       - Row `2`: toggle bit 5 (`OPT_CYCLE_BTN`), set `dx_menu_dirty = 1`
       - Row `3`: cycle bits 11–12 (`PERF_FRAME_CAP`: `00 → 01 → 10 → 11 → 00`), set `dx_menu_dirty = 1`
       - Row `4`: read-only (`SEED: XXXX`, shows current slot's 4-hex-digit seed)
     - Build 24-byte HUD message struct at `$0004F020` pointing to `DX OPTIONS`, the selected row string (`<= 14` chars, `{A-Z, 0-9, :, space}`), and `UD SEL  B TOG`; write `move.l #$0004F020, $00039834.l`, restore regs, `rts` (skipping `$F7AE`/`$15478`).

## 5. Code Caves & Custom RAM

### Expansion Cave Layout (`dx_6mib_expansion_cave`, ROM `0x400000..0x5FFFFF`)
| Slot | File Offset | CPU Addr | Capacity | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `dx_boot_init` | `0x400000..0x4000FF` | `$00C00000..$00C000FF` | `256 B` | Table-driven DRAM patcher for Hooks 1–9 + `$04F000..$04F01F` init + `jmp $8000` |
| `dx_acid_tick` | `0x400100..0x40013F` | `$00C00100..$00C0013F` | `64 B` | Hook 1 (Phase 1, `30 B`) |
| `dx_predator_honor` | `0x400140..0x40019F` | `$00C00140..$00C0019F` | `96 B` | Hook 2 (Phase 1, `64 B`) |
| `dx_weapon_cycle` | `0x4001A0..0x40021F` | `$00C001A0..$00C0021F` | `128 B` | Hook 3 (Phase 1, `100 B`) |
| `dx_predator_vision_cycle` | `0x400220..0x4002BF` | `$00C00220..$00C002BF` | `160 B` | Hook 4 (Phase 1, `112 B`) |
| `dx_init_ee` | `0x400300..0x40037F` | `$00C00300..$00C0037F` | `128 B` | Hook 5: EEPROM load + auto-migrate (`$A5D1`) + clear menu state |
| `dx_save_slot_seed` | `0x400380..0x4003DF` | `$00C00380..$00C003DF` | `96 B` | Hook 6: Save active seed into `cartcopy` slot before `Write_EE` |
| `dx_init_active_seed` | `0x4003E0..0x40047F` | `$00C003E0..$00C0047F` | `160 B` | Hook 7: Load slot seed or roll new-game seed + capture stock `AVP_VBCOUNT` |
| `dx_seed_level_rng` | `0x400480..0x4004DF` | `$00C00480..$00C004DF` | `96 B` | Hook 8: Deterministic per-level PRNG seed in `RAND_SET` |
| `dx_options_menu_hook` | `0x400500..0x4008FF` | `$00C00500..$00C008FF` | `1,024 B` | Hook 9: In-game DX Options Menu + `PERF_FRAME_CAP` (`812 B` used) |
| `dx_menu_strings` | `0x400900..0x400AFF` | `$00C00900..$00C00AFF` | `512 B` | Pascal-length-prefixed HUD menu strings |
| `dx_cry_luts` | `0x401000..0x4015FF` | `$00C01000..$00C015FF` | `1,536 B` | 6×256-byte CRY chroma LUTs (Phase 2B, 8-byte aligned) |

### Custom DRAM (`$0004F000..$0004F07F`, inside `$0004F000..$0004FBF7`)
- `$0004F000` (`u16`): `dx_flags`
- `$0004F002` (`u8`): `dx_menu_open` (`0`/`1`), `$0004F003` (`u8`): `dx_menu_idx` (`0..4`)
- `$0004F004` (`u8`): `dx_menu_dirty` (`0`/`1`), `$0004F005` (`u8`): reserved (`0`)
- `$0004F006` (`u16`): `dx_stock_vbcount` (captured from `$0002EEA0`)
- `$0004F008` (`u16`): `dx_active_seed`, `$0004F00A` (`u16`): `dx_rng_state`
- `$0004F020..$0004F037` (`24 B`): Dynamic HUD message struct (`{ $00FF00FF, l1, l2, l3, $00FF0005, 0 }`)
- `$0004F040..$0004F05F` (`32 B`): Dynamic Pascal string buffer (`\x0ASEED: XXXX`)

## 6. Game-State Edge Cases
- **Vanilla `.eep` migration:** Existing retail 3 save slots (`0..59`) and 5 high scores (`60..99`) are untouched; `dx_init_ee` only writes `$4BFEC..$4C003` and recalculates `$4C004`.
- **`* + #` Soft Reset:** Hook 9 ignores `*` when `#` is held (`$0002EE6B` bit 0 == 0), calls `jsr $00008DF0.l` while open so `* + #` still works inside the menu, and both `dx_init_ee` (Hook 5) and `dx_init_active_seed` (Hook 7) clear `dx_menu_open` and `dx_menu_dirty`.
- **Pause (`Pause` button) while DX Options Menu is open:** `$0000C5A6` (`bsr.w $CA3C`) runs after Hook 9; Pause/Save works normally, and Quit/Load clears `dx_menu_open` via Hook 5/7.
- **Save slot `SaveCont` (`d0.l > 2`):** Hook 6 checks unsigned `d0.l <= 2` (`cmpi.l #2, d0; bhi.s`) so non-slot `MakeSave` calls never write past `$4BFF4`.
- **Zero seed guard:** Both `dx_init_active_seed` and `dx_seed_level_rng` force non-zero seeds (`$ACE1`).
- **PAL vs NTSC `PERF_FRAME_CAP`:** `15 FPS` (`5`) and `20 FPS` (`4`) are NTSC nominal labels (`60 / (vbcount - 1)`); `STOCK` restores the captured `dx_stock_vbcount` (`5` NTSC / `4` PAL).

## 7. allowed_ranges.json Changes
No new ranges needed — all changes stay inside `0x0020A6..0x0020AB` and `0x400000..0x5FFFFF`.

## 8. Test Plan
- **Build gates:** `python alien-vs-predator-dx/build_patch.py` passes `verify_diff` (0 unauthorized), Capstone disassembly verification, DRAM original-byte assertions for all 9 hooks, and BPS round-trip.
- **BigPEmu verification (stock clocks, scripts disabled):**
  1. **Custom DRAM safety (H3):** Watch `$0004F000..$0004F07F` across Marine, Predator, and Alien campaigns + sublevel transitions; verify no unexpected writes.
  2. **EEPROM Migration & Persistence:** Boot on blank & vanilla `.eep`, open DX Options (`*`), toggle `ACID NERF` to `OFF` and `CAP` to `20 FPS`, close (`*`, triggering single `Write_EE`), hard-reset/relaunch, and confirm settings persisted while retail save slots & high scores remain intact.
  3. **3-Slot Seeded Determinism:** Test independent seeds across Slots 0, 1, 2; verify reload reproduces exact item/enemy layout (including Sublevel 2+); verify Load → Quit/Game Over → New Game rolls a fresh seed.
  4. **DX Options Freeze & Controls (Marine, Predator, Alien):** Open DX Options (`*`) with an enemy visible — confirm freeze, `Up/Down` scrolls all 5 rows cleanly, `B` toggles live, `Pause` while open works, `*`/`C` resumes without immediate re-open, and `* + #` soft-resets cleanly both inside and outside the menu.

## Review Log
| Date | Mode | Reviewer | Severity | Finding | Resolution (Fix / Reject + evidence / Ask user) |
| :- | :- | :- | :- | :- | :- |
| 2026-11-29 | SPEC | hook_safety | Blocker | Skipping `$0000F7AE` when `dx_menu_open != 0` skips the only in-level joypad poll (`$00008DF0`), freezing/instantly closing the menu; closing with `*` would leave stale `*` edge and re-open next frame. | **Fix:** Added `jsr $00008DF0.l` at start of Hook 9 Step 3 and `bset #0, $0002EE61.l` to consume `*` edge on both open and close. |
| 2026-11-29 | SPEC | regression | Major | `dx_menu_open` could survive `* + #` soft reset; Hook 7 omitted `clr.b $4F002`; Hook 8 lacked zero-seed guard; `dx_stock_vbcount` unguarded if 0; `Write_EE` called on every toggle. | **Fix:** Added `clr.b $4F002`/`$4F004` to both Hook 5 and Hook 7, added zero-seed guards in Hook 8, guarded `dx_stock_vbcount == 0` in Hook 9, switched to `dx_menu_dirty` flushing `Write_EE` once on menu close, documented `$4BF70` clear (`$C404`) and `$39838` (`$135E4`). |
| 2026-11-29 | SPEC | ground_truth | Major | Expanded custom DRAM `$0004F000..$0004F07F` lacked runtime verification in §3/§8. | **Fix:** Added H3 and §8 item 1 BigPEmu watch over `$0004F000..$0004F07F`. |
| 2026-11-29 | SPEC | ground_truth, hook_safety, regression | Nit | `bsr.w` target offsets off by 2 B in F6/§6; `$2EE84`/`$2EE86` undocumented; Hook 6 addressing mode; `M68kAsm` `Bcc.W` note; PAL frame-cap note. | **Fix:** Corrected all 4 `bsr.w` targets, documented `$2EE84`/`$2EE86`, spelled out `lea $4BFF0, a0` in Hook 6, noted `Bcc.W` and NTSC nominal cap labels. |
| 2026-11-29 | SPEC | hook_safety (R2) | Major | Hook 5/7/8 cave slots (`96/112/64 B`) too tight; `eewrite` (`$20240`) clobbers `d4.w`. | **Fix:** Expanded cave slots to `128/160/96 B` (moving `dx_cry_luts` to `$C01000`), added `d4` to `movem.l` save/restore in Hooks 5 and 9, restored exact `$C59A/$D418` targets. |
| 2026-11-29 | DIFF | ground_truth | Major/Nit | `PROJECT_CONTEXT.md` §4/§6 lagged behind Phase 2A cave map & DRAM layout; stale slot comments in spec §4 / `phase2a_cave.py`. | **Fix:** Synced `PROJECT_CONTEXT.md` §4/§6, spec §4, and `phase2a_cave.py` docstrings. |
| 2026-11-29 | DIFF | hook_safety | Nit | 0 Blockers, 0 Majors; hand-decoded all 10 routines in built ROM; noted same docstring sync + 2 B redundant `tst_w_dn`. | **Fix:** Synced docstrings (leaving built ROM byte-identical). |
