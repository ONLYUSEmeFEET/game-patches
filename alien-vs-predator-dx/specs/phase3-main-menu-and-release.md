# Patch Spec: Phase 3 — Main-Menu DX Options, Lean In-Game Menu & Final DX Logo Placement (`v1.0`)

- **Project:** `alien-vs-predator-dx`
- **Target ROM:** `roms/Alien vs Predator (World).j64`, CRC32 `DC187F82`, 4 MiB → 6 MiB flat (`$800000..$DFFFFF`)
- **CPU / ISA:** Motorola 68000 (Big-Endian) + Atari Jaguar RGB16 (`VMODE=$06C7` on menus) / CRY (`VMODE=$06C1` in-game)
- **Status:** Implemented & Goldfish DIFF Verified (`v1.0`, CRC32 `8108552C`) — ready for final BigPEmu playtest

## 1. Goal
Complete **Alien vs. Predator DX v1.0** by:
1. **Final DX Title Logo Placement (`(244, 44)`, `48×56`):** Matches the user's mockup pixel-for-pixel (`X=244..291`, `Y=44..99`, with the `X` overlapping the bottom-right of the `R` in `PREDATOR`).
2. **Native Main-Menu `DX OPTIONS` Entry:** Adds `"DX OPTIONS"` as the 5th item right below `"CREDITS"` on AVP's Main Menu (`$01FD76` / `$01F4C8` / `$01F19C`), rendered in AVP's exact native glowing menu font (`$01D462`) with `20`-px line spacing (`$4BEA8 = $14`, `Y = 96..192`) so all 5 items sit cleanly above the bottom copyright text.
3. **Full Main-Menu DX Options Screen (`$00C04200`):** Selecting `DX OPTIONS` opens a full-screen 11-row native menu on `$4BE18` (using `$01C47E` clear + `$01D462` text + `a*` cursor, `17`-px spacing `Y = 44..230`, strictly `A-Z`, `0-9`, space) so **every** DX option — including pre-run modes (`RANDOMIZER`, `PERMADEATH`, `ALIEN MAP`) — can be configured before starting a New Game:
   - Row 0: `RANDOMIZER` (bit 9)
   - Row 1: `PERMADEATH` (bit 10)
   - Row 2: `ALIEN MAP` (bit 8)
   - Row 3: `ACID NERF` (bit 6)
   - Row 4: `DX HONOR` (bit 7)
   - Row 5: `1BTN CYCLE` (bit 5)
   - Row 6: `MAP MODE` (bit 2: `FIX` / `ROT`)
   - Row 7: `FLOOR CLR` (bit 3)
   - Row 8: `FRAME CAP` (bits 11–12: `STOCK` / `15 FPS` / `20 FPS` / `UNCAP`)
   - Row 9: `COMPACT VW` (bit 14)
   - Row 10: `SAVE AND EXIT` (flushes `Write_EE` `$00020212` if dirty, restores `$4BEA8 = $14`, redraws Main Menu `$01FD76` + `$01FDFC`)
   - Controls: Up/Down navigate (`0..10` with wrap), Left/Right/A/B/C toggle (or exit on row 10), `*` / `Option` quick-save & exit.
4. **Lean In-Game DX Options Menu (`*`, 8 Contextual Rows):** Moves `RANDOMIZER`, `PERMADEATH`, and `ALIEN MAP` out of the in-game `*` menu onto the Main Menu, keeping the in-game `*` menu focused on mid-run tweaks (`ACID NERF`, Predator-only `DX HONOR`, Marine/Predator `1BTN CYC`, `MAP MODE`, `FLOOR CLR`, `CAP`, `COMPACT VW`, and read-only `SEED: XXXX`) while preserving the last cursor position.

## 2. Verified Facts

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | Main Menu line spacing `$4BEA8` is set to `$19` (`25`) at `$01FA50` (`23 FC 00 00 00 19 00 04 BE A8`, 10 B). Main Menu string list pointer `$4BE70` is set to `$0002B760` at `$01FDB2` (`23 FC 00 02 B7 60 00 04 BE 70`, 10 B). | DRAM `0x17A50`, `0x17DB2` | `$0001FA50`, `$0001FDB2` | Capstone disasm of `dram_008000.bin`. |
| F2 | Main Menu Down cursor limit at `$01F4C8` (`0C B9 00 00 00 03 00 04 BF 54`, 10 B) is shared by Main Menu (`$4BF5C == 0`) and Restore Game (`$4BF5C == 1`). | DRAM `0x174C8` | `$0001F4C8` | Capstone disasm of `dram_008000.bin`. |
| F3 | Main Menu selection dispatch at `$01F19C` (`0C B9 00 00 00 04 00 04 BF 54`, 10 B) followed by `$01F1A6: bne.w $1f1ae`. Button press clears `$4BF60 = 0` at `$01FE9E`; attract timeout triggers only when `$4BF60 >= $320` (`$01FEB8`). | DRAM `0x1719C`, `0x17E9E`, `0x17EB8` | `$0001F19C` | Capstone disasm of `dram_008000.bin`. |
| F4 | Main Menu text renderer `$01D462` draws `11×16` px glyphs from `$4BE70` onto `$4BE18` at `($4BEB0, $4BEB4)` with line stride `$4BEA8`. `$01C47E` clears `$4BE18` (`a0=$4BE18, d6=$118, d7=0`). `$01C370` polls P1 joypad into `d7` (active-HIGH! Confirmed at `$01FE3C: btst #$14, d7; beq` for Up, `$01FE68: btst #$15, d7` for Down, `$01FE94: and.l #$22002000, d6` for A/B/C). | DRAM `0x15462`, `0x17E3C..0x17E9A` | `$0001D462`, `$0001C370` | Capstone disasm of `dram_008000.bin`. |

## 3. Hook Sites & Cave Layout

| Hook # | DRAM Addr | Original Bytes | Replacement Bytes | Target | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 18 | `$0001FA50` | `23FC000000190004BEA8` (10 B) | `23FC000000140004BEA8` (10 B) | inline | Set Main Menu line spacing `$4BEA8 = $14` (20 px) for 5 items |
| 19 | `$0001FDB2` | `23FC0002B7600004BE70` (10 B) | `23FC00C040000004BE70` (10 B) | `$00C04000` | Point Main Menu text to 5-item list (`...CREDITS`, `DX OPTIONS`) |
| 20 | `$0001F4C8` | `0CB9000000030004BF54` (10 B) | `4EB900C041004E714E71` (10 B) | `$00C04100` | `dx_main_menu_down_lim` — max index `4` on Main Menu (`$4BF5C==0`), `3` on Restore Game |
| 21 | `$0001F19C` | `0CB9000000040004BF54` (10 B) | `4EB900C041404E714E71` (10 B) | `$00C04140` | `dx_main_menu_dispatch` — launch `dx_main_menu_options` when `$4BF54==4 && $4BF60==0` |

### Cave Slots (`$00C04000..$00C04FFF`, right after `SLOT_TITLE_LOGO_DATA` `$C02800..$C03CFF`)
- `$00C01B00..$00C01CFF` (`512 B`): Relocated DRAM patch table (`23` hooks = `334 B` / `512 B`)
- `$00C04000..$00C040FF` (`256 B`): 5-item Main Menu string list + Main-Menu DX Options row strings (`a  ...`, `ON`/`OFF`/`FIX`/`ROT`/`STOCK`/`15 FPS`/`20 FPS`/`UNCAP`)
- `$00C04100..$00C0413F` (`64 B`): Hook 20 `dx_main_menu_down_lim`
- `$00C04140..$00C041FF` (`192 B`): Hook 21 `dx_main_menu_dispatch`
- `$00C04200..$00C04BFF` (`2,560 B`): `dx_main_menu_options` (full-screen 11-row native Main-Menu DX Options screen)

## 4. Safety Details
- **Joypad polarity in `$01C370`:** Unlike in-game `$008DF0` (active-LOW), menu poll `$01C370` returns **active-HIGH** bits in `d7.l` (verified at `$01FE3C`/`$01FE68`/`$01FE94`: bit 20=Up, 21=Down, 22=Left, 23=Right, 29=A, 25=B, 13=C, 16=`*`, 9=`Option`). `dx_main_menu_options` waits for button release after each press (`jsr $01E15A; jsr $01C370; tst.l d7; bne`) just like `$01FE54`/`$01FE7E` so there is zero key-repeat bounce!
- **EEPROM safety:** `dx_main_menu_options` sets `dx_menu_dirty` on any toggle and calls `Write_EE` (`$00020212`) once on exit, saving `d0-d4/a0` cleanly.
- **Line spacing restoration:** Before returning to Main Menu, restores `$4BEA8.l = $14`, calls `$01FD76` (redraws 5-item Main Menu & resets `$4BF54 = 0`), and calls `$01FDFC` (waits for A/B/C release).

## 5. Review Log
| Date | Phase | Reviewer | Severity | Summary | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-11-29 | SPEC | ground_truth + hook_safety | Pass | 0 Blockers, 2 Warnings (ensure Hook 21 sets Z=0 on exit, extend `cave_end`). | Both applied in `phase3_cave.py` & `build_patch.py`. |
| 2026-11-29 | DIFF | ground_truth + hook_safety | Pass | 0 Blockers on built v1.0 ROM `8108552C`; all 23 hooks (`334/512 B`), `$C04000..$C04721` Main-Menu DX Options, lean 8-row in-game `*` menu, and `(244, 44)` DX logo verified with 0 overlaps. | Ready for final BigPEmu playtest. |
