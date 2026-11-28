# Patch Spec: Boot DMA Code Cave & 32 KB Cartridge SRAM Save Replacement

- **Project:** `rampage-world-tour-n64`
- **Target ROM:** `roms/Rampage - World Tour (USA).z64`, CRC32 `211119DD`, size `12,582,912` bytes (`0xC00000`)
- **CPU / ISA:** MIPS R4300i (N64, `MIPS:BE:64:64-32addr` / o32 ABI, big-endian)
- **Address mapping:** Boot segment `ROM 0x001000..0x0BF500` ↔ `CPU 0x80000400..0x800BE900` (`CPU = ROM + 0x7FFFF400`, `ROM = CPU - 0x7FFFF400`).
- **Status:** Implemented (Goldfish DIFF passed on 2026-11-27; ready for emulator QA)

## 1. Goal
1. Establish a stock-4MB-compatible **63.5 KB RDRAM code/data cave** (`CPU 0x803F0000..0x803FFE00`) loaded at boot via PI DMA from the unused 237.6 KB tail of the 12 MB ROM (`ROM 0xBC8000..0xBCA000`, 8 KB initial payload).
2. Replace all **Controller Pak** save/load operations (`Boot_AutoLoad`, `RESTORE OPTIONS`, `SAVE OPTIONS`, `RESTORE GAME`, and between-stage `AUTO SAVE`) with **256 Kbit (32 KB) Cartridge SRAM** (`PI_DOM2_ADDR2` = `0x08000000`) so players can keep the **Rumble Pak** inserted permanently with zero Controller Pak prompts or pak swapping.
3. Preserve all existing gameplay, audio, graphics, Rumble Pak support, and save-data serialization (`CPak_PackOptions`, `CPak_UnpackOptions`, `CPak_PackSaveGame`, `CPak_UnpackSaveGame`). Set the N64 Advanced Homebrew Header (`ROM 0x000034..0x000037` and `0x00003C..0x00003F`) for 256 Kbit SRAM + 3P Rumble Paks, and recalculate N64 CIC-6102 header CRC1/CRC2 (`ROM 0x000010..0x000017`).

## 2. Verified Facts
All offsets and bytes were verified directly against clean `roms/Rampage - World Tour (USA).z64` (CRC32 `211119DD`).

| # | Fact | File offset | CPU addr | Evidence |
| :- | :--- | :--- | :--- | :--- |
| F1 | `ramMain` clears `.bss` (`0x800BE900`, len `0x00078E90` → ends `0x80137790`), sets `$sp=0x800DE500`, jumps to `boot` (`0x800600D0`) | `0x001000..0x001038` | `0x80000400..0x80000438` | Disasm `3c08800c 3c090007 2508e900 35298e90` |
| F2 | `init_heap` initializes dynamic heap `0x801D4CC0..0x803FFE00` (`g_heap_start=0x8010FA58`, `g_heap_end=0x8010FA5C`, `g_heap_top=0x8010FA60`) | `0x065950..0x0659B8` | `0x80064D50..0x80064DB8` | Disasm `0x80064D50`: `lui $t7, 0x803f`; `0x80064D60`: `35 ef fe 00` (`ori $t7, $t7, 0xfe00`) |
| F3 | Only 2 `lui 0x803f` refs exist in boot `.text` and overlay 1 (`ROM 0x001000..0x0D23B0`): `init_heap` (`0x80064D50`) and the 512-byte boot asset table DMA (`0x800616D8`, `0x140` bytes to `0x803FFE00`) | `0x0622D8`, `0x065950` | `0x800616D8`, `0x80064D50` | Full `peek --find "80 3F"` and `"80 40"` scan |
| F4 | Boot sequence loads code overlay 1 via `LoadCodeOverlay(0x000BF500, 0x000D23B0, 0x801377C0, 0x8014E020)` (`0x80062740`), then calls `0x800601C0(4)` and `0x800603AC()` | `0x062350..0x062383` | `0x80061750..0x80061783` | Disasm `0x8006176C: jal 0x80062740`; `0x8006177C: 0c 01 80 eb 00 00 00 00` (`jal 0x800603ac; nop`) |
| F5 | `LoadCodeOverlay(rom_start, rom_end, ram_start, bss_end)` calls `osInvalDCache` (`0x8006B290`), `osPiStartDma` (`0x8006B340`), `osRecvMesg` (`0x80069CF0`), and zeroes `[ram_start + (rom_end - rom_start) .. bss_end)` | `0x063340..0x0633EC` | `0x80062740..0x800627EC` | Disasm `0x80062740..0x800627EC` |
| F6 | Libultra cache, interrupt, & PI primitives linked in RWT: `osRecvMesg`=`0x80069CF0`, `osInvalDCache`=`0x8006B290`, `osPiStartDma`=`0x8006B340`, `memcpy`=`0x8006B450`, `osInvalICache`=`0x8006B520`, `osWritebackDCache`=`0x8006E440`, `__osDisableInt`=`0x8006E620` (`mfc0 $t0,$12; addiu $at,$zero,-2; and $t1,$t0,$at; mtc0; return old IE`), `__osRestoreInt`=`0x8006E640` (`mfc0 $t0,$12; or $a0; mtc0`), `osEPiRawStartDma`=`0x8006EB30` | `0x06A8F0..0x06F730` | `0x80069CF0..0x8006EB30` | Disasm of MIPS `cache` opcodes (`0x15/0x10/0x19`), `mfc0/mtc0 $12` (`0x8006E620`/`0x8006E640`), and `PI_BSD_DOM2_*` (`0xA4600024..0x30`) |
| F7 | `osEPiRawStartDma(OSPiHandle *pihandle, s32 direction, u32 devAddr, void *dramAddr, u32 size)` (`0x8006EB30`) reads 5th arg `size` from caller's `0x10($sp)` (`0x40($sp)` inside callee), reads `OSPiHandle` fields at `+0x05=latency`, `+0x06=pageSize`, `+0x07=relDuration`, `+0x08=pulse`, `+0x09=domain`, `+0x0C=baseAddress`, polls `PI_STATUS & 3 == 0`, programs `PI_BSD_DOM2_*` when `domain==1`, writes `PI_DRAM_ADDR` and `(baseAddress \| devAddr) & 0x1FFFFFFF` to `PI_CART_ADDR`, and starts RD (`dir==0`) or WR (`dir==1`) DMA. `__osCurrentHandle[0..1]` (`0x80085D70`) are valid non-NULL BSS pointers (`0x80136460`, `0x801364E0`). | `0x06F730..0x06F940` | `0x8006EB30..0x8006ED40` | Disasm `0x8006EB30..0x8006ED40` |
| F8 | Save buffer `g_save_buf` at `CPU 0x800DBD68` is `0x6B4` bytes (1,716 bytes, 8-byte aligned). Serialization routines (all take slot index `$a0 = 0`): `CPak_UnpackOptions(0)`=`0x80016E50`, `CPak_PackOptions(0)`=`0x80017078` (verified `$a0 * 0x6B4` stride at `0x80017078..0x800170B4`), `CPak_PackSaveGame(0)`=`0x800171D8`, `CPak_UnpackSaveGame(0, skip_ctrl_chk)`=`0x80017430`. When `*(s16*)(g_save_buf + 0x5B0) == 0` (no saved game), `CPak_UnpackSaveGame` returns **`0`**; when `skip_ctrl_chk == 0` and connected controllers < saved player count, it returns **`-1`**; on success it returns **`1`**. | `0x017A50..0x018284` | `0x80016E50..0x80017684` | Disasm of `0x80016E50`, `0x80017078`, `0x800171D8`, `0x80017430` |
| F9 | `CPak_Load(s32 show_ui, s32 restore_game)` at `0x800162D0` has only 3 callers: `0x80015898` (`show_ui=1, restore_game=1`), `0x800158E4` (`show_ui=1, restore_game=0`), `0x800176B8` (`Boot_AutoLoad`, `show_ui=0, restore_game=0`, which also calls `CPak_UnpackOptions(0)` at `0x800176E4` when `CPak_Load` returns `0`). All callers access `g_cpak_state` (`0x800DBD64`), `g_cpak_msg_timer` (`0x800DBD66`), and `g_cpak_action` (`0x800BF7C8`) as **16-bit halfwords (`lh`/`sh`)**. | `0x016ED0..0x017350` | `0x800162D0..0x80016750` | Disasm of `0x80015880..0x80015920`, `0x800162D0..0x80016750`, `0x8001768C..0x800176FC` |
| F10 | `CPak_Save(s32 show_ui, s32 save_game)` at `0x80016754` has only 2 callers: `0x80015914` (Menu `SAVE OPTIONS` / `AUTO SAVE` toggle, `save_game=0`) and `0x800177C0` (`Stage_AutoSave`, `show_ui=1, save_game=1`). Sets `*(s16*)0x800DBD64 = 1`, `*(s16*)0x800BF7C8 = 0`, and returns **`0x3E8` (`1000`) on success** (verified at `ROM 0x0177A0..0x0177CC` and caller check `ROM 0x016524..0x016530`, which reverts `AUTO SAVE` `0x800BF7D4` to `0` if `$v0 != 0x3E8`). | `0x017354..0x017A4C` | `0x80016754..0x80016E4C` | Disasm of `0x800158F4..0x80015988`, `0x80016BA0..0x80016BCC`, `0x800177AC..0x80017810` |
| F11 | UI popup helper `CPak_ShowMsg(u32 msg_idx)` at `CPU 0x8001538C` (`ROM 0x015F8C`) kills `obj_id 0x040F`, spawns popup bar `0x800BFF00`, and draws `TextObj*` from table `CPU 0x800798BC[msg_idx]`. It does **not** set the auto-dismiss timer `*(s16*)0x800DBD66`; callers must store `0xB4` (180 frames) to `*(s16*)0x800DBD66` so Menu State 7 (`0x8001581C..0x80015874`) dismisses the popup. Verified `0x800798BC` entries: `0x07`=`"Loading failed, no valid Rampage file exists"`, `0x0A`=`"Data loaded"`, `0x0B`=`"Data saved"`, `0x0C`=`"No previously saved game exists, game not restored"`. Confirmed SFX IDs via `PlaySfx` (`0x8005D200`): `0x54` = confirm/success, `0x56` = error/alert (used at `0x800164CC`). | `0x015F8C..0x015FFC`, `0x07A4BC..0x07A53B` | `0x8001538C`, `0x800798BC` | Direct dump of `0x800798BC[0..31]` and disasm of `0x8001538C`, `0x800164C0..0x800164CC` |
| F12 | `ROM 0xBC4985..0xC00000` (243,323 bytes / 237.6 KB) is all `0x00` trailing ROM padding. | `0xBC4985..0xC00000` | N/A (cart ROM) | Tail scan of clean ROM |
| F13 | Clean ROM header `0x000034..0x00003F` is `00 00 00 00 00 00 00 4E 52 50 45 00` (`NRPE`, ver `0`). | `0x000034..0x00003F` | N/A (header) | `peek --at 0x000034 --len 12` |

## 3. Hypotheses (unverified)
| # | Hypothesis | How it will be verified before/after implementation |
| :- | :--- | :--- |
| H1 | Lowering `heap_end` by 63.5 KB (`0x803FFE00` → `0x803F0000`, leaving ~2.16 MB of dynamic heap) never causes OOM across title screen, menus, 1P–3P gameplay, or stage transitions. | Emulator soak test checking `*(u32*)0x8010FA60` (`g_heap_top`) and free heap across title, menus, 3P gameplay, and stage transitions. |
| H2 | Wrapping `Sram_Dma` (`PI_STATUS` idle wait → `osEPiRawStartDma` → `PI_STATUS` completion wait → `PI_STATUS_CLEAR_INTR`) inside `__osDisableInt()` / `__osRestoreInt()` eliminates PI Manager races and spurious `OS_EVENT_PI` interrupts on both emulators (`mupen64plus_next`, `parallel_n64`, Ares) and real N64/EverDrive. | Emulator test saving options + game while menu music is playing, rebooting ROM, and confirming no audio/PI hang and clean `.sra` persistence. |
| H3 | Setting the N64 Advanced Homebrew Header (`0x34..0x37 = 01 01 01 FF` for 3P Rumble Paks; `0x3C..0x3F = 45 44 45 30` for `ED` magic, USA `'E'`, 256Kbit SRAM without RTC) enables automatic SRAM + Rumble Pak detection in modern emulators/flashcarts without breaking 3P controls or CIC-6102 boot. | Boot & `.sra` + Rumble Pak + 3P test in `mupen64plus_next_libretro.dll` and Ares/RMG. |

## 4. Hook Sites

### Hook 1: `header_crc_and_sram`
- File offset / CPU addr: `0x000010..0x000017` (CRC1/CRC2), `0x000034..0x000037` (Controller Ports 1–4), `0x00003C..0x00003F` (Advanced Homebrew Header)
- Original bytes (from clean ROM):
  - `0x000010..0x000017`: `C2 9F F9 E4 26 4B FE 7D`
  - `0x000034..0x000037`: `00 00 00 00`
  - `0x00003C..0x00003F`: `52 50 45 00` (`"RPE\0"`)
- Replacement bytes:
  - `0x000010..0x000017`: Recomputed CIC-6102 CRC1/CRC2 over `ROM 0x001000..0x101000`.
  - `0x000034..0x000037`: `01 01 01 FF` (Ports 1–3: Standard N64 Controller + Rumble Pak; Port 4: Empty).
  - `0x00003C..0x00003F`: `45 44 45 30` (`'E','D','E',0x30` — N64 Advanced Homebrew Header: `ED` magic, USA region `'E'`, byte `0x3F` high nibble `3` = 256 Kbit SRAM, low nibble `0` = no RTC).

### Hook 2: `hook_init_heap_reserve_cave`
- File offset / CPU addr: `0x065960..0x065963` / `0x80064D60..0x80064D63`
- Original bytes (from clean ROM): `35 EF FE 00`
- Original instruction (displaced): `ori $t7, $t7, 0xfe00` (`heap_end = 0x803FFE00`)
- Replacement instruction: `ori $t7, $t7, 0x0000` (`heap_end = 0x803F0000`, reserving `0x803F0000..0x803FFE00`)
- Register/stack contract: `$t7 = 0x803F0000`; all subsequent `subu $a1, $t7, $t6` and stores to `g_heap_end`/`g_heap_top` automatically use the reduced size. Zero extra registers clobbered; stack delta 0.

### Hook 3: `hook_boot_load_payload`
- File offset / CPU addr: `0x06237C..0x062383` / `0x8006177C..0x80061783`
- Original bytes (from clean ROM): `0C 01 80 EB 00 00 00 00` (`jal 0x800603ac; nop`)
- Replacement instructions: `jal 0x800162e0; nop` (`Boot_LoadPayload` trampoline inside replaced `CPak_Load` body)
- Register/stack contract: `$a0..$a3`, `$t0..$t9` dead at `0x8006177C`. Trampoline allocates `-0x18` frame (`sw $ra, 0x14($sp)`), calls `LoadCodeOverlay(0x00BC8000, 0x00BCA000, 0x803F0000, 0x803FFE00)` (`0x80062740`) and `osInvalICache(0x803F0000, 0x2000)` (`0x8006B520`), restores `$ra` and `$sp` (`+0x18`), and tail-jumps `j 0x800603ac; nop`. Net stack delta 0.

### Hook 4: `hook_cpak_load_to_sram` (+ `Boot_LoadPayload` trampoline)
- File offset / CPU addr: `0x016ED0..0x016F4F` / `0x800162D0..0x8001634F`
- Original bytes (first 16 bytes at `0x016ED0`): `27 BD FF D0 AF B2 00 1C 3C 12 80 0E 26 52 BD 64`
- Replacement:
  - `0x800162D0..0x800162D7`: `j 0x803F0000; nop` (`Sram_Load`)
  - `0x800162D8..0x800162DF`: `nop; nop`
  - `0x800162E0..0x8001634F`: `Boot_LoadPayload` trampoline (called by Hook 3).
- Callers / xrefs: `CPak_Load` (`0x800162D0`) has exactly 3 `jal` callers (`0x80015898`, `0x800158E4`, `0x800176B8`). Jump table `0x800875AC` is only referenced inside `CPak_Load`.
- Contract for `Sram_Load(s32 show_ui, s32 restore_game)`:
  1. Calls `Sram_Dma(0x803F4000, 0, 0x800, OS_READ=0)` (with interrupt-masked PI sync, see Section 5).
  2. Validates magic `"RWTU"` (`+0x000`), version `0x0001` (`+0x004`), and 32-bit checksum (`+0x7FC`).
  3. If invalid (blank/corrupt SRAM):
     - Writes `*(s16*)0x800DBD64 = 1` (`sh`), `*(s16*)0x800BF7C8 = 0` (`sh`).
     - If `show_ui != 0`: calls `CPak_ShowMsg(restore_game ? 0x0C : 0x07)` (`0x8001538C`), sets `*(s16*)0x800DBD66 = 0xB4` (`sh`), plays error SFX `PlaySfx(0x56)` (`0x8005D200`).
     - Returns `-1`.
  4. Copies `0x6B4` bytes from `0x803F4008` to `g_save_buf` (`0x800DBD68`) via `memcpy` (`0x8006B450`).
  5. If `restore_game == 0`:
     - If `show_ui != 0`, calls `CPak_UnpackOptions(0)` (`0x80016E50`, `$a0=0`). *(When `show_ui == 0`, `Boot_AutoLoad` at `0x800176E4` calls `CPak_UnpackOptions(0)` itself upon receiving `0`.)*
     - Sets `*(s16*)0x800DBD64 = 1` (`sh`), `*(s16*)0x800BF7C8 = 0` (`sh`).
     - If `show_ui != 0`: calls `CPak_ShowMsg(0x0A)` (`"Data loaded"`), sets `*(s16*)0x800DBD66 = 0xB4` (`sh`), plays `PlaySfx(0x54)`.
     - Returns `0`.
  6. If `restore_game == 1`:
     - Calls `res = CPak_UnpackSaveGame(0, 0)` (`0x80017430`, `$a0=0, $a1=0`).
     - If `res == 0` (no saved game, i.e., `*(s16*)(g_save_buf+0x5B0) == 0`): sets `*(s16*)0x800DBD64 = 1` (`sh`), `*(s16*)0x800BF7C8 = 0` (`sh`), if `show_ui != 0` calls `CPak_ShowMsg(0x0C)` + `*(s16*)0x800DBD66 = 0xB4` (`sh`) + `PlaySfx(0x56)`, returns `-1`.
     - If `res < 0` (`-1` = fewer controllers connected than saved player count): cleanly reject without launching disconnected slots — set `*(s16*)0x800DBD64 = 1` (`sh`), `*(s16*)0x800BF7C8 = 0` (`sh`), if `show_ui != 0` call `CPak_ShowMsg(0x07)` (`"Loading failed..."`) + `*(s16*)0x800DBD66 = 0xB4` (`sh`) + `PlaySfx(0x56)`, return `-1`.
     - If `res > 0` (`1` = success): sets `*(s16*)0x800DBD64 = 1` (`sh`), `*(s16*)0x800BF7C8 = 0` (`sh`), if `show_ui != 0` calls `CPak_ShowMsg(0x0A)` (`"Data loaded"`) + `*(s16*)0x800DBD66 = 0xB4` (`sh`) + `PlaySfx(0x54)`, returns `0`.
  - Preserves `$s0..$s4, $ra`. Balanced stack on every exit path.

### Hook 5: `hook_cpak_save_to_sram`
- File offset / CPU addr: `0x017354..0x01735B` / `0x80016754..0x8001675B`
- Original bytes: `3C 0E 80 0E 95 CE BD 64`
- Replacement: `j Sram_Save; nop` (resolved from assembled `Sram_Save` label in `0x803F0000..0x803F1FFF`, e.g., `0x803F0400`).
- Callers / xrefs: `CPak_Save` (`0x80016754`) has exactly 2 `jal` callers (`0x80015914`, `0x800177C0`).
- Contract for `Sram_Save(s32 show_ui, s32 save_game)`:
  1. If `save_game == 0`:
     - Reads existing SRAM via `Sram_Dma(0x803F4000, 0, 0x800, OS_READ=0)`.
     - If magic `"RWTU"` + version `0x0001` + checksum valid, copies `0x6B4` bytes from `0x803F4008` into `g_save_buf` (`0x800DBD68`) so saving options preserves any existing saved game.
     - Otherwise (blank/invalid SRAM), zeroes `g_save_buf` (`0x6B4` bytes) so no stale RAM bytes are persisted.
  2. Calls `CPak_PackOptions(0)` (`0x80017078` with **`move $a0, $zero`**!).
  3. If `save_game == 1`, calls `CPak_PackSaveGame(0)` (`0x800171D8` with `move $a0, $zero`).
  4. Prepares `0x803F4000..0x803F47FF`: writes magic `"RWTU"` (`+0x000`), version `0x0001` (`+0x004`), copies `0x6B4` bytes from `g_save_buf` (`0x800DBD68`) to `0x803F4008`, zeroes `+0x6BC..0x7FB` (or preserves Unleashed options block once Spec 2 is added), computes 32-bit checksum into `+0x7FC`.
  5. Calls `Sram_Dma(0x803F4000, 0, 0x800, OS_WRITE=1)`.
  6. Writes `*(s16*)0x800DBD64 = 1` (`sh`), `*(s16*)0x800BF7C8 = 0` (`sh`).
  7. If `show_ui != 0 && save_game == 0`: calls `CPak_ShowMsg(0x0B)` (`"Data saved"`), sets `*(s16*)0x800DBD66 = 0xB4` (`sh`), plays `PlaySfx(0x54)`.
  8. Returns **`0x3E8`** (success; `0` on failure). Preserves `$s0..$s4, $ra`. Balanced stack on every exit path.

## 5. Code Caves, SRAM DMA Synchronization & Custom RAM
| Label | Range (file offset) | Size needed / capacity | Free-space evidence | Collides with `allowed_ranges`? |
| :- | :- | :- | :- | :- |
| `cave_rom_payload` | `0xBC8000..0xBC9FFF` | ~1.5 KB / 8 KB (`0x2000`) | Verified `0xBC4985..0xC00000` (237.6 KB) zero padding | No (`allowed_ranges.json` is empty) |

### Interrupt-Safe `Sram_Dma(void *ram_addr, u32 sram_off, u32 len, s32 dir)` Sequence
1. Allocate an 8-byte-aligned **`0x30`-byte** stack frame (`0x00..0x13($sp)` for o32 arg home + 5th arg `size` at `0x10($sp)`; `0x14..0x2F($sp)` for saved `$s0..$s4, $ra`).
2. D-cache coherency: if `dir == 1` (`OS_WRITE`), call `osWritebackDCache(ram_addr, len)` (`0x8006E440`); if `dir == 0` (`OS_READ`), call `osInvalDCache(ram_addr, len)` (`0x8006B290`).
3. Atomically wait for PI idle with **no pending PI interrupt**:
   ```text
   retry:
     $s4 = __osDisableInt()                      # 0x8006E620
     if (*(volatile u32*)0xA4600010 & 0x0B) != 0: # DMA_BUSY | IO_BUSY | PI_STATUS_INTERRUPT
       __osRestoreInt($s4)                        # 0x8006E640 (let PI Manager service in-flight DMA!)
       goto retry
   ```
   When the loop exits, interrupts are masked AND no prior PI DMA or unserviced `OS_EVENT_PI` is pending.
4. Call `osEPiRawStartDma(&g_sram_pi_handle, dir, sram_off, ram_addr, len)` (`0x8006EB30`), where `g_sram_pi_handle` has verified field layout:
   - `+0x05` (`u8` latency) = `0x05`
   - `+0x06` (`u8` pageSize) = `0x0D`
   - `+0x07` (`u8` relDuration) = `0x02`
   - `+0x08` (`u8` pulse) = `0x0C`
   - `+0x09` (`u8` domain) = `0x01` (PI Domain 2)
   - `+0x0C` (`u32` baseAddress) = `0xA8000000` (maps to `0x08000000` via `& 0x1FFFFFFF`)
5. Poll `PI_STATUS` (`*(volatile u32*)0xA4600010 & 3`) until `0` (transfer complete; 2 KB SRAM DMA takes ~300 µs).
6. Clear the SRAM DMA's own completion interrupt: `*(volatile u32*)0xA4600010 = 2` (`PI_STATUS_CLEAR_INTR`), preventing any spurious `OS_EVENT_PI` from waking/desynchronizing the PI Manager.
7. Call `__osRestoreInt($s4)` (`0x8006E640`).

### Custom RDRAM Allocation (`0x803F0000..0x803FFE00`, 63.5 KB)
- `0x803F0000..0x803F1FFF` (8 KB): DMA'd executable code + read-only data (`Sram_Load`, `Sram_Save`, `Sram_Dma`, `g_sram_pi_handle`, future Spec 2/3 code).
- `0x803F2000..0x803F3FFF` (8 KB): Custom BSS (zeroed at boot by `LoadCodeOverlay`).
- `0x803F4000..0x803F47FF` (2 KB): 16-byte-aligned SRAM DMA staging buffer (`0x800` bytes).
- `0x803F4800..0x803FFDFF` (~45.5 KB): Reserved for future specs.

## 6. Game-State Edge Cases
- **Blank / uninitialized SRAM (`0x00` or `0xFF`):** Magic `"RWTU"` + checksum rejects cleanly; `Boot_AutoLoad` keeps defaults; `RESTORE OPTIONS` shows msg `0x07`, `RESTORE GAME` shows msg `0x0C`, both auto-dismiss after 180 frames (`0x800DBD66 = 0xB4`).
- **Options-only SRAM → `RESTORE GAME`:** `CPak_UnpackSaveGame(0, 0)` returns `0`; `Sram_Load` returns `-1` and shows msg `0x0C` + timer `0xB4`, so `0x800BF7DA` is never set to `-1` and no corrupt game launches.
- **Saving options when a game is already saved:** `Sram_Save(show_ui, 0)` pre-loads valid SRAM into `g_save_buf` before calling `CPak_PackOptions(0)`, preserving the saved game. If SRAM was blank, `g_save_buf` is zeroed first.
- **Toggling `AUTO SAVE` (`DISABLED` → `ENABLED`):** `0x80015404` sets `g_cpak_action = 3` → `Sram_Save(1, 0)` saves options to SRAM, shows `"Data saved"` (`0x0B`), sets `*(s16*)0x800DBD66 = 0xB4` so banner dismisses cleanly.
- **2P/3P `RESTORE GAME` with fewer controllers:** `CPak_UnpackSaveGame(0, 0)` returns `-1`; `Sram_Load` rejects cleanly with msg `0x07` + timer `0xB4` + SFX `0x56` instead of launching disconnected slots. *(Trade-off: reuses existing msg `0x07` `"Loading failed..."` in Spec 1 to avoid custom `TextObj` assets; can be refined to a custom `"Not enough controllers"` message in Spec 2.)*
- **Rumble Pak inserted in Controller 1:** Zero `osPfs*` calls; Rumble Pak works continuously with no swap prompts.
- **PI DMA concurrency:** Retry loop checking `PI_STATUS & 0x0B` under `__osDisableInt()` guarantees no in-flight ROM/audio DMA or pending `OS_EVENT_PI` is ever swallowed by `PI_STATUS_CLEAR_INTR`.
- **Soft reset / Warm reboot:** `ramMain` + `boot` re-run `init_heap` and `Boot_LoadPayload`, reloading `0x803F0000` and zeroing custom BSS `0x803F2000..0x803FFE00`.

## 7. `allowed_ranges.json` Changes
```json
[
  { "start": "0x000010", "end": "0x000017", "label": "n64_header_crc1_crc2", "kind": "header" },
  { "start": "0x000034", "end": "0x000037", "label": "n64_homebrew_controllers_header", "kind": "header" },
  { "start": "0x00003C", "end": "0x00003F", "label": "n64_homebrew_sram_header", "kind": "header" },
  { "start": "0x016ED0", "end": "0x016F4F", "label": "hook_cpak_load_and_boot_trampoline", "kind": "hook" },
  { "start": "0x017354", "end": "0x01735B", "label": "hook_cpak_save_to_sram", "kind": "hook" },
  { "start": "0x06237C", "end": "0x062383", "label": "hook_boot_load_payload", "kind": "hook" },
  { "start": "0x065960", "end": "0x065963", "label": "hook_init_heap_reserve_cave", "kind": "hook" },
  { "start": "0xBC8000", "end": "0xBC9FFF", "label": "cave_rom_payload", "kind": "cave" }
]
```

## 8. Test Plan
- **Build gates:** `patchkit.verify_diff()` 0 unauthorized bytes; `assert_and_patch` verifies every hook site; BPS round-trip byte-identical; CIC-6102 CRC1/CRC2 verified valid.
- **Emulator runner:** Headless `tools.emu.ramcheck` cannot load `mupen64plus_next_libretro.dll` because `tools/emu/libretro.py` does not expose an OpenGL HW-render context. N64 runtime verification therefore uses **RetroArch (`mupen64plus_next` / `parallel_n64`)** or **Ares / RMG** with live RAM inspection and `.sra` save-file verification.
- **Emulator QA Checklist:**
  1. **Boot & Cave Load (must FAIL on clean ROM, PASS on built ROM):** At Main Menu, `*(u32*)0x8010FA5C` (`g_heap_end`) == `0x803F0000` (clean: `0x803FFE00`), `*(u32*)0x803F0000` == expected first instruction of `Sram_Load`, `*(u32*)0x8010FA60` (`g_heap_top`) < `0x803F0000`.
  2. **Blank & Corrupt SRAM:** On blank `.sra` (`0x00`/`0xFF`), `RESTORE OPTIONS` shows msg `0x07` and `RESTORE GAME` shows msg `0x0C` (both auto-dismiss after 180 frames; `*(s16*)0x800BF7DA != -1`). Repeat with a valid `"RWTU"` header + flipped payload byte in `.sra` to verify checksum rejection.
  3. **Options-only SRAM & `AUTO SAVE` toggle:** Change SFX/Music Volume, toggle `AUTO SAVE` (`DISABLED` → `ENABLED`), confirm `*(s16*)0x800BF7D4 == 1` stays `ENABLED` (does not revert!), select `SAVE OPTIONS` (`"Data saved"`, dismisses after 180 frames, `*(s16*)0x800BF7D4` remains `1`). Select `RESTORE GAME` → still reports `"No previously saved game exists"` (`0x800BF7DA != -1`). Reboot → verify volume + `AUTO SAVE` restored on boot.
  4. **Stage Auto-Save, Options Preservation, & New Game Overwrite:** Start 1P game with Rumble Pak active, clear Day 1 (auto-saves), return to menu, change SFX volume & `SAVE OPTIONS`, reboot, select `RESTORE GAME` → verify Day 2 + player state restores cleanly AND new SFX volume persists. Also start a New Game and quit on Day 1 (prior Day 2 save remains intact), then clear Day 1 with `AUTO SAVE: ENABLED` (cleanly overwrites prior save).
  5. **2P/3P Restore Edge Case & Heap Soak:** Start 3P game, verify `g_heap_top < 0x803F0000` across gameplay & stage transition; test restoring a 2P save with 1 controller connected (cleanly rejected with error popup).
  6. **Soft Reset:** Warm reset verifies `0x803F0000` reloaded and custom BSS `0x803F2000..0x803FFE00` zeroed.

## Review Log
| Date | Mode | Reviewer | Severity | Finding | Resolution |
| :- | :- | :- | :- | :- | :- |
| 2026-11-27 | SPEC | ground_truth | Blocker | `CPak_PackOptions` (`0x80017078`) takes `$a0 = 0` slot index (`0x6B4 * $a0`). | **Fix:** Updated F8 and Hook 5 to mandate `move $a0, $zero` before `jal 0x80017078`. |
| 2026-11-27 | SPEC | ground_truth, regression | Major | N64 Advanced Homebrew Header byte `0x3F` is `(save_type<<4)\|flags` (not Rumble Pak); controllers live at `0x34..0x37`. | **Fix:** Verified spec; updated Hook 1 & Section 7 to `0x34..0x37 = 01 01 01 FF` and `0x3C..0x3F = 45 44 45 30`. |
| 2026-11-27 | SPEC | ground_truth, hook_safety | Major | `CPak_ShowMsg` (`0x8001538C`), `0x800798BC` msg IDs, and SFX `0x56` lacked Verified Fact evidence. | **Fix:** Added F11 with verified `0x800798BC` table entries (`0x07`, `0x0A`, `0x0B`, `0x0C`) and SFX `0x56`. |
| 2026-11-27 | SPEC | ground_truth | Major | `tools.emu.ramcheck` has no default `.z64` core mapping / lacks OpenGL HW context for `mupen64plus_next`. | **Fix:** Documented RetroArch (`mupen64plus_next`/`parallel_n64`) & Ares/RMG RAM-watch + `.sra` verification workflow in Section 8. |
| 2026-11-27 | SPEC | hook_safety | Blocker | `osEPiRawStartDma` lacks PI Manager synchronization and does not mask/clear `OS_EVENT_PI` (R2: unconditional `PI_STATUS_CLEAR_INTR` could swallow an in-flight ROM DMA interrupt). | **Fix:** Wrapped `Sram_Dma` in a `retry` loop checking `PI_STATUS & 0x0B` under `__osDisableInt()` before calling `osEPiRawStartDma`, then clearing only SRAM's own `PI_STATUS_CLEAR_INTR` before `__osRestoreInt()`. |
| 2026-11-27 | SPEC | regression, hook_safety | Blocker | `0x8001538C` does not set auto-dismiss timer `*(s16*)0x800DBD66`, leaving popups stuck. | **Fix:** Mandated `*(s16*)0x800DBD66 = 0xB4` (`sh`) whenever `show_ui != 0` and `0x8001538C` is called. |
| 2026-11-27 | SPEC | hook_safety | Major | `0x800DBD64`/`0x800DBD66`/`0x800BF7C8` must be 16-bit `sh` writes; `osEPiRawStartDma` 5th arg & `OSPiHandle` offsets unspecified. | **Fix:** Explicitly mandated `sh` in F9/Hooks 4–5 and documented `OSPiHandle` offsets, `0x10($sp)` slot, and `0x30`-byte frame in F7 & Section 5. |
| 2026-11-27 | SPEC | regression | Blocker | `CPak_UnpackSaveGame` (`0x80017430`) returns `0` (not `-1`) when `has_saved_game == 0`. | **Fix:** Fixed F8 and Hook 4 step 6 to check `res == 0` for no saved game and `res < 0` for insufficient controllers. |
| 2026-11-27 | SPEC | regression | Blocker (R2) | `CPak_Save` returns **`0x3E8`** on success (not `0`); returning `0` causes Menu State 7 (`0x80015924..0x80015988`) to revert `AUTO SAVE` (`0x800BF7D4`) to `DISABLED`. | **Fix:** Updated F10, Hook 5 step 8 to return `0x3E8` on success, and added `*(s16*)0x800BF7D4 == 1` check to Test 3. |
| 2026-11-27 | SPEC | regression | Major | Passing `$a1=1` to `CPak_UnpackSaveGame` skips 2P/3P controller-count check. | **Fix:** Changed Hook 4 to call `CPak_UnpackSaveGame(0, 0)` and cleanly reject `res < 0` with msg `0x07` + timer `0xB4` + SFX `0x56`. |
| 2026-11-27 | SPEC | regression | Major | Section 8 lacked concrete tests for heap high-water mark, blank/corrupt/options-only SRAM, options preserving game, `AUTO SAVE` toggle, 2P/3P restore, and soft reset. | **Fix:** Expanded Section 8 with concrete checks for all 6 scenarios (including corrupt checksum & New Game quit/overwrite). |
| 2026-11-27 | SPEC | ground_truth, hook_safety, regression | Nit | F4 `bss_end` `0x8014E020`; F1 range `0x001038`; F6 range `0x06A8F0..0x06F730`; duplicate `CPak_UnpackOptions(0)` on boot; zero `g_save_buf` on blank SRAM; `Sram_Save` label resolution; clean Hook 4 prose. | **Fix:** Corrected all in F1, F4, F6, Hook 4, Hook 5, and Section 5. |
| 2026-11-27 | DIFF | ground_truth | Nit | `PROJECT_CONTEXT.md` missing newly implemented Spec 1 functions, RAM globals, and active RDRAM cave layout. | **Fix:** Synced `PROJECT_CONTEXT.md` Sections 2, 3, 4, and 6. |
| 2026-11-27 | DIFF | hook_safety | None | 0 Blockers, 0 Majors, 0 Nits (all hooks, stack frames, `sh` writes, PI/IRQ retry loop, and cave bytes verified against built ROM `CRC32 71CEB705`). | Passed. |
