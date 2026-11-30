# Patch Spec: Title Screen DX Logo (`48×56` 16-Bit CRY Post-Intro Composite)

- **Project:** `alien-vs-predator-dx`
- **Target ROM:** `roms/Alien vs Predator (World).j64`, CRC32 `DC187F82`, 4 MiB → 6 MiB flat (`$800000..$DFFFFF`)
- **CPU / ISA:** Motorola 68000 (Big-Endian) + Atari Jaguar 16-bit CRY
- **Status:** Implemented & Verified (`v0.2-2b`, CRC32 `E1C70C5C`, Jaguar 16-bit RGB16 `R5B5G6` at `$0001FBF0`, `X=256, Y=78`)

## 1. Goal
Composite the custom `48×56` **DX** logo (`alien-vs-predator-dx/assets/dx_logo.png`, converted to Jaguar 16-bit CRY with `$0000` transparency) onto the live `320×280` 16-bit CRY title screen background (`*(u32*)$0004BF38`) at `(X=256, Y=48)` — upper-right next to/below the right edge of the `ALIEN vs PREDATOR` logo and cleanly above the `Y=110` (`$11300`) menu strip — **only after the Predator title animation finishes**, appearing right when the title screen credits and menu appear.

## 2. Verified Facts
| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | Title screen sequence (`$0001F118..$0001F12F`): `$01F118: jsr $01FA3A` runs the Predator intro animation, points live display `$7FA4` at `($0004BF38)` (`$01FBAA`), and blits credits onto `($0004BF38)` (`$01FD0A`); immediately after, `$01F11E: jsr $0001FD76.l` (`4EB9 0001 FD76`) draws the title menu overlay onto `$4BE18`. | DRAM `0x17118..0x1712F` | `$0001F11E` | Capstone disasm of `dram_008000.bin`. |
| F2 | `($0004BF38)` (`Asset $D0`, `JP80` `40×35` blocks = `320×280` 16-bit CRY) is raw linear `320`-px-wide 16-bit CRY (`640` B/row) with no header (`$01FB42` adds `$11300 = 320*110*2`; `$01FD1A` blits directly into `($0004BF38)`). | DRAM `0x17B42`, `0x17D1A` | `$0004BF38` | Capstone disasm of `dram_008000.bin`. |

## 3. Hook Site & Cave Layout
| Hook # | DRAM Addr | Original Bytes | Replacement Bytes | Target | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 14 | `$0001F11E` | `4EB90001FD76` (6 B) | `4EB900C00EE0` (6 B) | `$00C00EE0` | `dx_title_logo_hook` — call `$0001FD76`, then composite `48×56` 16-bit CRY DX logo onto `($0004BF38)` at `(256, 48)` |

### Cave Slots
- `$00C00B80..$00C00C7F` (`256 B`): Relocated DRAM patch table (`16` hooks = `232 B` / `256 B`)
- `$00C00EE0..$00C00F7F` (`160 B`): Hook 14 `dx_title_logo_hook` (~56 B, between `SLOT_AUTOMAP_HOOK` `$C00DE0..$C00EDF` and `SLOT_CRY_LUTS` `$C01000..$C015FF`)
- `$00C02800..$00C03CFF` (`5,376 B`): `48×56` big-endian 16-bit CRY `dx_logo` bitmap (`$0000` = transparent; `0x402800..0x403CFF` in ROM)

## 4. Routine Logic (`dx_title_logo_hook`, `$00C00EE0`)
```asm
dx_title_logo_hook:
    jsr     $0001FD76.l             ; draw title menu & credits (also lets $01FD0A Blitter finish)
    movem.l d0-d2/a0-a1, -(sp)
    movea.l $0004BF38.l, a1         ; a1 = base of 320x280 16-bit CRY title bg
    adda.w  #$7A00, a1              ; Y=48 * 640 + X=256 * 2 = 31232 ($7A00 < $8000)
    lea.l   $00C02800.l, a0         ; a0 = 48x56 16-bit CRY DX logo in ROM
    moveq   #55, d2                 ; 56 rows (dbra)
.row:
    moveq   #47, d1                 ; 48 pixels/row (dbra)
.col:
    move.w  (a0)+, d0               ; read CRY pixel
    beq.s   .skip                   ; $0000 = transparent
    move.w  d0, (a1)
.skip:
    addq.l  #2, a1
    dbra    d1, .col
    adda.w  #$0220, a1              ; advance to next row: (320 - 48) * 2 = 544 ($0220)
    dbra    d2, .row
    movem.l (sp)+, d0-d2/a0-a1
    rts
```

## 5. Safety & Verification
- **Timing:** Does not run until `$01FA3A` (Predator intro animation) completes, so the DX logo appears right when the title credits and menu show up.
- **Bounds:** `Y = 48..103` (`< 280`, strictly above `Y = 110` menu strip), `X = 256..303` (`< 320`, 16 px right margin). Max write offset = `66,526` B (`< 179,200` B `D0` buffer).
- **Registers & Stack:** `movem.l d0-d2/a0-a1` saved/restored around blit; `$0001FD76` runs first with original registers.
- **Visual Verification:** `4×` decode-back preview (`alien-vs-predator-dx/work/dx_logo_preview.png`) inspected via `read_file` with 0 pinholes and accurate Jaguar CRY colors.

## 6. Review Log
| Date | Phase | Reviewer | Severity | Summary | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-11-29 | SPEC | ground_truth + hook_safety | Pass | 0 Blockers; verified `$0001F11E` post-intro timing, `($0004BF38)` 320×280 CRY format, and cave slots. | Implemented in `phase2b_cave.py` & `build_patch.py`. |
| 2026-11-29 | DIFF | ground_truth + hook_safety | Pass | 0 Blockers on built ROM `0F67E6B4`; all 16 hooks (`232/256 B`), `56 B` hook asm, and `5,376 B` CRY logo verified with 0 overlaps. | Ready for BigPEmu playtest. |
