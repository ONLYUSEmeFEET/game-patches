# Patch Spec: Phase 1 — Proof of Life (Boot DRAM Patcher + Acid Nerf + Predator Honor + 1-Button Weapon/Vision Cycle)

- **Project:** `alien-vs-predator-dx`
- **Target ROM:** `roms/Alien vs Predator (World).j64`, CRC32 `DC187F82`, size `4,194,304` bytes (`0x400000`) → expanded to `6,291,456` bytes (`0x600000`, 6 MiB flat)
- **CPU / ISA:** Motorola 68000 (Big-Endian) + Atari Jaguar Tom GPU / Jerry DSP
- **Address mapping:**
  - Cartridge ROM: `CPU = 0x00800000 + file_offset` (4 MiB base `$800000..$BFFFFF`, 2 MiB expansion cave `$C00000..$DFFFFF`)
  - Unpacked 68000 DRAM binary: gzip chunks at `ROM 0x003804` and `ROM 0x00E840` decompress linearly to `DRAM $00008000..$0002EE57` (`159,320` bytes); `dram_offset = cpu_addr - 0x008000`.
- **Status:** Implemented (v0.1; Goldfish DIFF review passed)

## 1. Goal
Prove the end-to-end 6 MiB flat expansion and boot-time DRAM patcher pipeline on Atari Jaguar by shipping three self-contained, toggleable (`dx_flags`) gameplay improvements:
1. **Acid Damage Nerf (`OPT_ACID_NERF`, bit 6):** Dead Alien acid pools deal `1` HP per frame instead of `3` HP per frame (3× slower), while preserving the sizzle SFX and danger.
2. **Predator Honor Rebalance (`OPT_DX_HONOR`, bit 7):** Rebalances Predator kill honor from retail (`+1x` vis melee, `+0.5x` vis ranged, `-1x` inv melee, `-2x` inv ranged) to DX (`+1x` vis melee, `+1x` vis ranged, `+0.5x` inv melee, `-0.25x` inv ranged) so cloaked play does not lock players out of Predator gear.
3. **1-Button Weapon & Predator Vision Cycling (`OPT_CYCLE_BTN`, bit 5):** Pressing unused **Keypad `0`** (`bit 4` of `AVP_JOY_EDGE`) cycles owned Marine/Predator weapons (`1 → 2 → ... → max_weap → 1`); pressing unused **Keypad `#`** (`bit 0`, when `*` is not held) cycles Predator vision through **OFF → all 5 vision modes (`$08 → $00 → $0C → $04 → $10`) → OFF**.

**Must NOT change:** The 8 KB Jaguar boot/security header (`$800000–$801FFF`), compressed ROM chunks (`0x003804..0x014100`), Alien combat controls (A/B/C), retail keypad weapon keys `1..4`, `Option` cloak toggle, Keypad `6` vision cycle, `* + #` soft reset, audio mute bit 8 on `JOYSTICK`, or any GPU/DSP bus rules.

## 2. Verified Facts

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | Clean ROM is 4 MiB headered `.j64` (`4,194,304` B, CRC32 `DC187F82`, SHA-1 `FD8C89250EBC1E403838B2E589D1F69E3FE2FE02`). Header `$800404 = $00802000`. | `0x000000..0x3FFFFF` | `$00800000..$00BFFFFF` | `tools.patchkit.peek --info`; `build_patch.py`. |
| F2 | Boot stub decompresses two gzip (`1F 8B 08 00`) chunks (`ROM 0x3804` → `0x18300` B at `$008000`, `ROM 0xE840` → `0xEB58` B at `$020300`), then branches (`$8020A2: beq.s $8020A6`) over `illegal` (`$8020A4`) to `jmp $00008000.l` (`4E F9 00 00 80 00`). | `0x0020A6..0x0020AB` | `$008020A6..$008020AB` | `peek --expect` on clean ROM; Capstone disasm; Python `zlib.decompressobj(-15)` matches `avp.c` bytes at DRAM `$009022` and `$00C4EE`. |
| F3 | Player 1 joypad polling (`$008DF0..$008E7A`) writes active-LOW held state to `$0002EE68.l` (byte `$0002EE69` bit 0 = `*`) and active-LOW newly pressed edge to `$0002EE60.l` (byte `$0002EE63`: bit 4 = `0`, bit 2 = `6`, bit 0 = `#`; byte `$0002EE62` bit 1 = `Option`). | DRAM `0x00DF0..0x00E7A` | `$00008DF0..$00008E7A` | Capstone disasm of `dram_008000.bin` + Jaguar joypad matrix rotation verification. |
| F4 | Marine/Predator weapon selection (`$01038A..$01044E`, single caller `$010324` from `$0102CE`, whose sole caller is `$00F812` in-level combat loop via `$00C576`): `$0103CC..$0103DE` dispatches via jump table `$00024740` indexed by `$0002F362.w` (selectable weapon count `0..4`; entry 0 = `$010438`). `$010438` executes `tst.w d5; beq.w $1044e` (`4A 45 67 00 00 12`), checks `btst d5, $2F30A.l` (owned mask), and writes `move.w d5, $2F30C.l` (`AVP_NEW_WEAPNO`). Current weapon is `$0002F306.w`. Note: `$01014E` (called at `$010314` for Predator) clobbers `d0`, so Hook 3 must read `$0002EE63.l` directly instead of `d0`. | DRAM `0x083CC..0x0844E` | `$000103CC..$0001044E` | Capstone disasm of `dram_008000.bin`; `$00E21E..$00E244` confirms `$2F306`/`$2F30A`/`$2F30C`. |
| F5 | Predator cloak/vision toggle (`$0102DA..$0102F3`): when `$2F1DA.w == 8`, `$0102E6..$0102F3` is `08 00 00 09 66 00 00 08 46 39 00 03 0A 95` (`btst #9, d0; bne.w $102f4; not.b $30a95.l`). `$0102F4..$010314` leaves `d0` untouched before `bsr.w $01014E`, which tests `$02039C` (`0x00000004`, bit 2) on `d0` at `$01024C..$01025E` to cycle `$30A88.w` (`+4`, wrap `$14`). | DRAM `0x0824C..0x082F3` | `$0001024C..$000102F3` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F6 | Predator Honor calculation (`$01738A..$0173FE`): after `cmpi.w #8, $2F1DA.l; bne.w $173ee`, `$0173CC..$0173ED` checks `btst #11, d1` (`AMP_FLAG_INVHIT`) and `btst #10, d1` (`AMP_FLAG_CLOSEHIT`) on `d0.l`, then `$0173EE` adds `d0.l` to `$00030A76.l` (`AVP_SCORE`) and clamps `>= 0`. No external branches target `$0173CE..$0173ED`. | DRAM `0x0F3CC..0x0F3FE` | `$000173CC..$000173FE` | `peek` + Capstone disasm of `dram_008000.bin` + `avp_common.h`. |
| F7 | Dead Alien acid pool tick (`$01749C..$0174F4`, assigned to `amp->mode` at `$017380`) checks `AVP_AMP_PROXFLAG` (`$042AE0`), plays sizzle SFX, and executes `subi.w #3, $30A6A.l` (`04 79 00 03 00 03 0A 6A`) at `$0174DE` followed by `rts` (`4E 75`). Player death check at `$00C582..$00C594` (`move.w $30a6a.l, d0; neg.w d0; bmi.w $c594; clr.w $30a6a.l`) treats `<= 0` as dead immediately. | DRAM `0x0F4DE..0x0F4E7`, `0x04582..0x04594` | `$000174DE..$000174E7`, `$0000C582..$0000C594` | `peek` + Capstone disasm of `dram_008000.bin`. |
| F8 | BSS ends at `$0004C008` (`$0085B2`), and the 8-byte maze header starts at `$0004FBF8` (`AVP_MAZE_DATA = $0004FC00`). Static scan across ALL `159,320` bytes of `dram_008000.bin` (both Chunk 1 `$008000..$0202FF` and Chunk 2 `$020300..$02EE57`) shows zero references to `$0004F000..$0004FBF7` (`3,064` bytes). | DRAM `0x005B2`, `0x070B4` | `$0004F000..$0004FBF7` | `peek --find "00 04 F0"` across full `dram_008000.bin` (0 hits). |
| F9 | Soft-reset (`* + #`, `$00010001`) is polled at `$008F18..$008F4E`: holding `*` + `#` for 12 frames branches to `$008594` (in DRAM, immediately before `$0085A4`), which neither re-decompresses ROM nor clears `$0004F000..$0004FBF7`. | DRAM `0x00F18..0x00F4E` | `$00008F18..$00008F4E` | Capstone disasm of `dram_008000.bin`. |

## 3. Hypotheses (unverified)

| # | Hypothesis | How it will be verified before/after implementation |
| :- | :--- | :--- |
| H1 | `$0004F000..$0004F0FF` (256 bytes inside the unreferenced `$04F000..$04FBF7` gap) is never written by Tom GPU, Blitter, or Jerry DSP during boot, title, attract, level load, pause, or combat. | Fill `$0004F008..$0004F0FF` with a sentinel pattern (`$A55A`) in BigPEmu / inspect the entire `$0004F000..$0004F0FF` range across title, Marine/Predator/Alien level loads, pause, soft reset, and combat. |
| H2 | Keypad `0` (`bit 4`) and Keypad `#` (`bit 0`) are not bound to any in-level gameplay action in retail Marine/Predator campaigns (other than `* + #` soft reset). | Confirmed absent from `$020368..$0203CF`; verify in BigPEmu during Marine/Predator gameplay, pause/map, terminals, and elevators. |

## 4. Hook Sites

### Hook 0: `hook_boot_jmp_to_dx_cave` (ROM patch)
- **File offset / CPU addr:** `0x0020A6..0x0020AB` / `$008020A6..$008020AB`
- **Original bytes (clean ROM):** `4E F9 00 00 80 00`
- **Original instructions:** `jmp $00008000.l`
- **Replacement bytes/instructions:** `4E F9 00 C0 00 00` (`jmp $00C00000.l`)
- **Callers / xrefs:** Branch target of `$008020A2` (`beq.s $008020A6`, skipping `illegal` at `$008020A4`) after both gzip chunks decompress to DRAM.
- **Register contract:** No live input registers (`$008000 -> $0085A4` immediately sets `a7 = #$7548`). `dx_boot_init` initializes `$0004F000..$0004F007`, patches Hooks 1–4 into DRAM, and jumps to `$00008000.l`.
- **Stack balance:** `0`.
- **Cave routine `$00C00000` (`dx_boot_init`, `128` bytes, fits in `$C00000..$C000FF`):**
  ```asm
  ; Initialize DX RAM ($0004F000..$0004F007)
  move.w #$00E0, $0004F000.l     ; dx_flags = OPT_CYCLE_BTN(5)|OPT_ACID_NERF(6)|OPT_DX_HONOR(7)
  clr.w  $0004F002.l             ; reserved
  clr.w  $0004F004.l             ; dx_acid_tick = 0
  clr.w  $0004F006.l             ; reserved

  ; Patch Hook 1: $000174DE (8 B) -> jsr $00C00100.l ; nop
  move.l #$4EB900C0, $000174DE.l
  move.l #$01004E71, $000174E2.l

  ; Patch Hook 2: $000173CC (8 B) -> jmp $00C00140.l ; nop
  move.l #$4EF900C0, $000173CC.l
  move.l #$01404E71, $000173D0.l

  ; Patch Hook 3: $00010438 (6 B) -> jmp $00C001A0.l
  move.l #$4EF900C0, $00010438.l
  move.w #$01A0,     $0001043C.l

  ; Patch Hook 4: $000102E6 (14 B) -> jsr $00C00220.l ; nop ; nop ; nop ; nop
  move.l #$4EB900C0, $000102E6.l
  move.l #$02204E71, $000102EA.l
  move.l #$4E714E71, $000102EE.l
  move.w #$4E71,     $000102F2.l

  jmp    $00008000.l             ; enter retail AVP DRAM startup
  ```

### Hook 1: `hook_dram_acid_tick` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$000174DE..$000174E5` (8 bytes; `dram_008000.bin` offset `0x0F4DE`)
- **Original bytes (unpacked DRAM):** `04 79 00 03 00 03 0A 6A`
- **Original instructions:** `subi.w #$3, $00030A6A.l`
- **Replacement bytes/instructions:**
  ```asm
  jsr  $00C00100.l     ; 4E B9 00 C0 01 00 (6 B)
  nop                  ; 4E 71             (2 B)
  ```
- **Callers / xrefs:** Fall-through from `$0174DA` inside Dead Alien Acid Pool handler (`$01749C`).
- **Register contract:** Clobbers CCR only (memory-only ops; zero data/address registers touched).
- **Stack balance:** `jsr` + `rts`, net `0`. Returns to `$0174E6` (`rts`).
- **Cave routine `$00C00100` (`dx_acid_tick`, 46 bytes, fits in `$C00100..$C0013F`):**
  ```asm
  btst   #6, $0004F001.l      ; OPT_ACID_NERF?
  beq.s  .vanilla
  addq.w #1, $0004F004.l      ; dx_acid_tick++
  btst   #0, $0004F005.l      ; odd tick?
  beq.s  .done                ; even tick: skip damage (0.5 HP/frame)
  subi.w #1, $00030A6A.l      ; deal 1 HP
  .done:
  rts
  .vanilla:
  subi.w #3, $00030A6A.l
  rts
  ```

### Hook 2: `hook_dram_predator_honor` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$000173CC..$000173D3` (8 bytes; `dram_008000.bin` offset `0x0F3CC`)
- **Original bytes (unpacked DRAM):** `08 01 00 0B 67 00 00 12`
- **Original instructions:** `btst #$b, d1; beq.w $0173E4`
- **Replacement bytes/instructions:**
  ```asm
  jmp  $00C00140.l     ; 4E F9 00 C0 01 40 (6 B)
  nop                  ; 4E 71             (2 B)
  ```
- **Callers / xrefs:** Fall-through from `$0173C8` (`bne.w $0173EE` when `AVP_PLAYER_TYPE == 8`). No branches target `$0173CE..$0173ED`.
- **Register contract:** Inputs: `d0.l` (base points), `d1.w` (`amp->flagword`). Output: `d0.l` (signed honor delta). Clobbers: `d0.l`, CCR only.
- **Stack balance:** `0` (`jmp` in, `jmp $000173EE.l` out).
- **Cave routine `$00C00140` (`dx_predator_honor`, 64 bytes, fits in `$C00140..$C0019F`):**
  ```asm
  btst   #7, $0004F001.l      ; OPT_DX_HONOR?
  beq.s  .vanilla
  btst   #11, d1              ; invisible kill?
  beq.s  .done                ; visible (melee OR ranged): full +1x
  btst   #10, d1              ; invisible melee?
  bne.s  .inv_melee
  asr.l  #2, d0               ; invisible ranged: -0.25x
  neg.l  d0
  bra.s  .done
  .inv_melee:
  asr.l  #1, d0               ; invisible melee: +0.5x
  bra.s  .done
  .vanilla:
  btst   #11, d1
  beq.s  .van_vis
  neg.l  d0
  btst   #10, d1
  bne.s  .done
  asl.l  #1, d0
  bra.s  .done
  .van_vis:
  btst   #10, d1
  bne.s  .done
  asr.l  #1, d0
  .done:
  jmp    $000173EE.l
  ```

### Hook 3: `hook_dram_weapon_cycle` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$00010438..$0001043D` (6 bytes; `dram_008000.bin` offset `0x08438`)
- **Original bytes (unpacked DRAM):** `4A 45 67 00 00 12`
- **Original instructions:** `tst.w d5; beq.w $01044E`
- **Replacement bytes/instructions:**
  ```asm
  jmp  $00C001A0.l     ; 4E F9 00 C0 01 A0 (6 B)
  ```
- **Callers / xrefs:** Fall-through from `$010434` AND direct jump-table target `$00024740[0]` when `$0002F362.w == 0` (`$0103CC..$0103DE`). Never reached by Alien (`$010320` branches to `$010332`).
- **Register contract:** Input: `d5.w` (`0` or `1..4`). Reads `AVP_JOY_EDGE` byte `$0002EE63.l` directly (safe even when `$01014E` clobbered `d0`) and respects `$0002F362.w` (`max_weap`). Preserves `d1/d2/d3` via `movem.l d1-d3, -(sp)` / `movem.l (sp)+, d1-d3`. Outputs `d5.w` (`1..max_weap`) to `$01043E.l`, or exits via `jmp $0001044E.l` (`rts`).
- **Stack balance:** `0` on every exit path.
- **Cave routine `$00C001A0` (`dx_weapon_cycle`, `100` bytes, fits in `$C001A0..$C0021F`):**
  ```asm
  tst.w  d5
  bne.s  .apply               ; direct 1/2/3/4 press takes priority
  btst   #5, $0004F001.l      ; OPT_CYCLE_BTN?
  beq.s  .none
  btst   #4, $0002EE63.l      ; Keypad 0 newly pressed (active-LOW in AVP_JOY_EDGE)?
  bne.s  .none
  movem.l d1-d3, -(sp)
  move.w $0002F362.l, d3      ; max selectable weapons (0..4)
  cmpi.w #1, d3
  ble.s  .pop_none            ; 0 or 1 selectable weapon: do not cycle
  move.w $0002F30C.l, d1      ; start from pending AVP_NEW_WEAPNO if non-zero
  bne.s  .have_cur
  move.w $0002F306.l, d1      ; else start from AVP_CUR_WEAPNO
  .have_cur:
  move.w d3, d2
  subq.w #1, d2               ; loop counter = max_weap - 1 (dbra runs max_weap times)
  .next:
  addq.w #1, d1
  cmp.w  d3, d1
  ble.s  .chk
  moveq  #1, d1               ; wrap > max_weap -> 1
  .chk:
  btst   d1, $0002F30A.l      ; owned in AVP_NEW_WEAPS?
  bne.s  .found
  dbra   d2, .next
  .pop_none:
  movem.l (sp)+, d1-d3
  .none:
  jmp    $0001044E.l          ; rts
  .found:
  move.w d1, d5
  movem.l (sp)+, d1-d3
  .apply:
  jmp    $0001043E.l          ; btst d5, $2F30A.l; beq $1044E; move.w d5, $2F30C.l; rts
  ```

### Hook 4: `hook_dram_predator_vision_cycle` (applied to DRAM by `$00C00000` at boot)
- **DRAM CPU addr:** `$000102E6..$000102F3` (14 bytes; `dram_008000.bin` offset `0x082E6`)
- **Original bytes (unpacked DRAM):** `08 00 00 09 66 00 00 08 46 39 00 03 0A 95`
- **Original instructions:**
  ```asm
  btst  #$9, d0
  bne.w $000102F4
  not.b $00030A95.l
  ```
- **Replacement bytes/instructions:**
  ```asm
  jsr  $00C00220.l     ; 4E B9 00 C0 02 20 (6 B)
  nop                  ; 4E 71             (2 B)
  nop                  ; 4E 71             (2 B)
  nop                  ; 4E 71             (2 B)
  nop                  ; 4E 71             (2 B)
  ```
- **Callers / xrefs:** Fall-through from `$0102E2` when `AVP_PLAYER_TYPE == 8` (Predator only).
- **Register contract:** Input: `d0.l` (`AVP_JOY_EDGE`, active-LOW). Output: `d0.l` (bit 2 cleared when `#` pressed while cloak/vision is active, so `$01014E -> $010250` runs the native spectrum cycle; nothing after `$01014E` depends on bit 2 of `d0` since Hook 3 reads `$0002EE63.l` directly and retail `$0103E0..$010437` only tests bits 3, 7, 18, 19). Clobbers: CCR only.
- **Stack balance:** `jsr` + `rts`, net `0`.
- **Cave routine `$00C00220` (`dx_predator_vision_cycle`, `62` bytes, fits in `$C00220..$C0027F`):**
  ```asm
  btst   #9, d0               ; retail Option button (active-LOW)?
  bne.s  .check_dx
  not.b  $00030A95.l          ; retail cloak/vision toggle
  rts                         ; if Option was pressed this frame, don't also process #
  .check_dx:
  btst   #5, $0004F001.l      ; OPT_CYCLE_BTN?
  beq.s  .done
  btst   #0, d0               ; Keypad # newly pressed (active-LOW)?
  bne.s  .done
  btst   #0, $0002EE69.l      ; is * also held (bit 16 of $2EE68 = soft-reset combo)?
  beq.s  .done                ; yes (* held active-LOW): ignore # to avoid soft-reset glitch
  tst.b  $00030A95.l          ; cloak/vision currently OFF?
  bne.s  .cycle_mode
  not.b  $00030A95.l          ; turn cloak/vision ON
  rts
  .cycle_mode:
  bclr   #2, d0               ; synthesize active-LOW Keypad 6 edge for $01014E/$010250
  .done:
  rts
  ```

## 5. Code Caves & Custom RAM

### Expansion Cave Layout (`dx_6mib_expansion_cave`, ROM `0x400000..0x5FFFFF` / CPU `$00C00000..$00DFFFFF`)
| Slot | File Offset | CPU Addr | Capacity | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `dx_boot_init` | `0x400000..0x4000FF` | `$00C00000..$00C000FF` | `256 B` | Boot-time DRAM patcher + `$04F000` init + `jmp $8000` |
| `dx_acid_tick` | `0x400100..0x40013F` | `$00C00100..$00C0013F` | `64 B` | Hook 1: Acid Damage Nerf (`46 B` used) |
| `dx_predator_honor` | `0x400140..0x40019F` | `$00C00140..$00C0019F` | `96 B` | Hook 2: Predator Honor Rebalance (`64 B` used) |
| `dx_weapon_cycle` | `0x4001A0..0x40021F` | `$00C001A0..$00C0021F` | `128 B` | Hook 3: 1-Button Weapon Cycle (`100 B` used) |
| `dx_predator_vision_cycle` | `0x400220..0x40027F` | `$00C00220..$00C0027F` | `96 B` | Hook 4: 1-Button Predator Vision Cycle (`62 B` used) |
| `dx_cry_luts` | `0x400800..0x400DFF` | `$00C00800..$00C00DFF` | `1,536 B` | Relocated 6×256-byte CRY chroma LUTs (8-byte aligned; Phase 2) |
| Free expansion | `0x400E00..0x5FFFFF` | `$00C00E00..$00DFFFFF` | `2,093,568 B` | Reserved for Phase 2+ |

*(Relocating `dx_cry_luts` from `0x400008` in bootstrap `build_patch.py` to `0x400800` eliminates all overlap with Phase 1 routines.)*

### Custom RAM (`$0004F000..$0004F0FF`, 256 B, 8-byte aligned)
- `$0004F000` (`u16`): `dx_flags` — initialized at boot (`$00C00000`) to `$00E0` (`OPT_CYCLE_BTN | OPT_ACID_NERF | OPT_DX_HONOR`).
- `$0004F002` (`u16`): reserved (`0`).
- `$0004F004` (`u16`): `dx_acid_tick` — frame parity counter for `OPT_ACID_NERF`.
- Free-space evidence: zero references across all `159,320` B of `dram_008000.bin` (Chunk 1 + Chunk 2), sitting between BSS end (`$04C008`) and maze header (`$04FBF8`).

## 6. Game-State Edge Cases
- **Title / Menu / Pause / Terminals / Elevators:** `$0102CE` is called only from `$00F812` inside the active in-level combat loop (`$00C576 -> $00F7AE`). Keypad `0` and `#` cannot fire on title, pause, terminals, or elevators.
- **Soft reset (`* + #`):** `$008F18..$008F4E` branches to `$008594` in DRAM (does not re-decompress ROM or clear `$0004F000`), so patched DRAM hooks and `dx_flags` survive soft reset. Hook 4 also checks `*` held (`$0002EE69` bit 0) so `* + #` does not spuriously toggle Predator vision.
- **Marine with 1 weapon / mid-switch double-tap / `$0002F362` cap:** `dx_weapon_cycle` checks `$0002F362 <= 1`, seeds from `AVP_NEW_WEAPNO` (`$2F30C`) when a switch is already pending, and wraps at `$0002F362`.
- **Alien campaign (`AVP_PLAYER_TYPE == 4`):** Skips Hooks 2, 3, and 4 completely; Hook 1 still reduces acid pool damage if Alien stands in acid.
- **Lethal acid drain:** `$00C582` treats `energy <= 0` as immediately dead, so `subi.w #1` crossing `0` kills cleanly without delay.
- **Simultaneous `Option` + `#`:** Hook 4 returns immediately after handling `Option`, preventing double-triggering on the same frame.
- **Predator vision transition cooldown (`$30A8A != 0`):** Hook 4 delegates spectrum cycling to retail `$01014E -> $010250`, preserving cooldown and audio cleanup.

## 7. allowed_ranges.json Changes
No new ranges needed — both ranges are already declared in `alien-vs-predator-dx/allowed_ranges.json`:
- `0x0020A6..0x0020AB` (`hook_boot_jmp_to_dx_cave`, `hook`)
- `0x400000..0x5FFFFF` (`dx_6mib_expansion_cave`, `cave`)

## 8. Test Plan
- **Build gates:** `python alien-vs-predator-dx/build_patch.py` passes `verify_diff` (0 unauthorized bytes) and BPS round-trip verification.
- **BigPEmu stock-clock verification (`S:\RetroGames\Atari - Jaguar\BigPEmu\BigPEmu.exe`, scripts disabled):**
  1. **Custom RAM freedom (H1):** Watch `$0004F000..$0004F0FF` across boot, title, Marine/Predator/Alien level loads, pause, combat, and `* + #` soft reset; verify `$0004F000 == $00E0` and `$0004F006..$0004F0FF` remain untouched.
  2. **Acid Damage Nerf:** Watch `$00030A6A` (`AVP_PLAYER_ENERGY`) and `$0004F004` (`dx_acid_tick`) while standing in a dead Alien acid pool; verify `-1` HP every 2nd frame (0.5 HP/frame) + sizzle SFX + clean death at `0`.
  3. **Predator Honor Rebalance:** Watch `$00030A76` (`AVP_SCORE`) across visible melee (`+1x`), visible ranged (`+1x`), cloaked melee (`+0.5x`), and cloaked ranged (`-0.25x`, clamped `>= 0`).
  4. **1-Button Weapon & Vision Cycle:** Watch `$0002F306`/`$0002F30C` on Keypad `0` (Marine & Predator, single-weapon and multi-weapon, rapid double-tap). Watch `$00030A95`/`$00030A96`/`$00030A88` on Keypad `#` (activate when off, cycle spectrums when active, verify `Option` still deactivates, verify `* + #` soft-resets cleanly without vision glitch).
  5. **Vanilla fallback (`$0004F000 = $0000`):** Zero `$0004F000` in BigPEmu debugger and confirm retail behavior (`-3` HP/frame acid, `-2x` cloaked ranged honor, `0`/`#` inert).

## Review Log
| Date | Mode | Reviewer | Severity | Finding | Resolution (Fix / Reject + evidence / Ask user) |
| :- | :- | :- | :- | :- | :- |
| 2026-11-29 | SPEC | hook_safety, ground_truth, regression | Blocker | Hook 4 header/code block patched 8 B (`$102E6..$102ED`), leaving `$102EE` (`not.b $30A95.l`) intact, contradicting inline 14 B note. | **Fix:** Updated Hook 4 to full 14 B (`$0102E6..$0102F3`, `jsr $00C00220.l` + 4×`nop`), removed contradictory note. |
| 2026-11-29 | SPEC | hook_safety | Major | Hook 3 read `d0`, which `$01014E` clobbers during Predator vision SFX calls. | **Fix:** Changed Hook 3 to test `btst #4, $0002EE63.l` directly from memory. |
| 2026-11-29 | SPEC | hook_safety | Major | Hook 3 ignored `$0002F362` weapon cap (`$00024740[0] -> $010438`). | **Fix:** Added `$0002F362 <= 1` guard and dynamic wrap at `$0002F362` in `dx_weapon_cycle`. |
| 2026-11-29 | SPEC | ground_truth, hook_safety, regression | Major | CRY LUTs at `$C00008` in bootstrap `build_patch.py` collided with `$C00100..$C0027F`; `dx_boot_init` lacked asm listing. | **Fix:** Added full `dx_boot_init` asm listing in §4 and explicit cave layout table in §5 moving `dx_cry_luts` to `$00C00800`. |
| 2026-11-29 | SPEC | regression | Major | `* + #` soft-reset path and `#` interference unverified; `$0002F30C` double-tap; `<= 0` acid death check; `$0102CE` callers. | **Fix:** Disassembled `$008F18..$008F4E` (jumps to `$8594` in DRAM, preserving hooks/`$4F000`), guarded `#` when `*` held (`$2EE69` bit 0), seeded Hook 3 from `$2F30C`, verified `$0C582` treats `<= 0` as dead, verified `$0102CE` sole caller `$0F812`, expanded §8 test plan including `dx_flags = $0000`. |
| 2026-11-29 | SPEC | ground_truth | Major | F8 static scan only cited Chunk 1; H1 test only checked `$4F000`. | **Fix:** Updated F8 to cite full 159,320 B scan (Chunk 1 + Chunk 2 = 0 hits) and expanded H1/§8 to verify `$0004F000..$0004F0FF`. |
| 2026-11-29 | SPEC | ground_truth | Nit | Hook 0 called `$8020A6` fall-through from `$8020A2` instead of branch target over `illegal`. | **Fix:** Updated Hook 0 caller wording. |
| 2026-11-29 | SPEC | hook_safety (R2) | Blocker | `dx_boot_init` wrote `$00C00200` for Hook 4 instead of `$00C00220`, landing mid-instruction at end of `dx_weapon_cycle`. | **Fix:** Updated `dx_boot_init` to `move.l #$02204E71, $000102EA.l`. |
| 2026-11-29 | SPEC | hook_safety (R2) | Nit | Minor doc byte counts (`128 B`, `100 B`, `62 B`) and `$0004F000..$0004F007` range. | **Fix:** Updated exact assembled byte counts and range. |
| 2026-11-29 | SPEC | hook_safety (R3) | — | 0 Blockers, 0 Majors, 0 Nits — all hooks, registers, stack balances, alignments, and cave slots verified. | **Passed** |
| 2026-11-29 | DIFF | ground_truth | Nit | `AVP_MAX_WEAP` (`$2F362`), DX RAM layout (`$4F000`/`$4F004`), and Phase 1 cave slot map missing from `PROJECT_CONTEXT.md`. | **Fix:** Synced `PROJECT_CONTEXT.md` §4 & §6. |
| 2026-11-29 | DIFF | hook_safety | — | 0 Blockers, 0 Majors, 0 Nits — all 400 B of built ROM 68000 cave routines hand-disassembled and verified. | **Passed** |
