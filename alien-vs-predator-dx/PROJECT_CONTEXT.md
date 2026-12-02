# Alien vs. Predator DX (Atari Jaguar) — Project Context

> Single source of truth for reverse-engineered addresses, hardware rules, code caves, and build/test commands.

## 1. Target Platform & Toolchain
- **System**: Atari Jaguar (real-hardware 6 MiB flat cartridge target, `$800000–$DFFFFF`, no bank switching)
- **CPU / ISA**: Motorola 68000 (Big-Endian) + Tom GPU / Blitter / Object Processor + Jerry DSP
- **Display / Color Format**: 16-bit CRY (high byte `C[7:4] | R[3:0]`, low byte `Y[7:0]`), 4-bpp/8-bpp CLUT at `$F00400–$F005FF`
- **Save Chip**: Stock 128-byte 93C46 EEPROM (64 × 16-bit words, `$00–$3F`), keeping all 3 retail save slots
- **Emulator**: BigPEmu (`S:\RetroGames\Atari - Jaguar\BigPEmu\BigPEmu.exe`, with stock clocks & scripts disabled for hardware parity testing)
- **Build Command**: `python alien-vs-predator-dx/build_patch.py`
- **Patch Format**: BPS-only via shared `tools/patchkit`

## 2. Clean Source ROM (Confirmed)
- **Filename**: `roms/Alien vs Predator (World).j64` (headered 4 MiB `.j64`)
- **Size**: `4,194,304` bytes (`0x400000`)
- **CRC32**: `DC187F82`
- **SHA-1**: `fd8c89250ebc1e403838b2e589d1f69e3fe2fe02`
- **SHA-256**: `b31ca5c2415881ce50d0c076d327297547214a6240f0058b0f225a74f7ce440b`
- **Expanded Target Size**: `6,291,456` bytes (`0x600000`, 6 MiB flat; `$800000–$DFFFFF`)
- **Cartridge Header (`0x000400` / `$800400`)**:
  - `0x000400`: `04040404` (32-bit ROM bus width)
  - `0x000404`: `00802000` (Entry point `$802000`)
  - `0x000408`: `00000000` (Flags)

## 3. Boot Flow & Compressed DRAM Architecture (Confirmed)
AVP's main 68000 executable is **gzip-compressed in ROM** and decompressed into main DRAM at boot by the stub at `$802000`:
- `ROM 0x002000` (`$802000`): `60 00 00 0E` (`bra.w $802010`)
- `ROM 0x002070` (`$802070`): `bsr.w $8022cc` (setup), `bsr.w $8030e6` (init inflate)
- `ROM 0x00207C` (`$80207C`): Decompress Chunk 1 (`ROM 0x003804..0x00E83E`, gzip `1f 8b 08 00`) → **DRAM `$008000..$0202FF`** (`99,072` B / `0x18300`, 68000 game code)
- `ROM 0x002094` (`$802094`): Decompress Chunk 2 (`ROM 0x00E840..0x014100`, gzip `1f 8b 08 00`) → **DRAM `$020300..$02EE57`** (`60,248` B / `0xEB58`, initialized data / GPU / DSP)
- `ROM 0x0020A6` (`$8020A6`): `4E F9 00 00 80 00` (`jmp $00008000.l`)

### DX Injection Architecture (Boot-Time DRAM Patcher)
- Patch **6 bytes** at `ROM 0x0020A6..0x0020AB`: `jmp $00008000.l` → `jmp $00C00000.l`.
- The 8 KB Jaguar security header (`$800000–$801FFF`) and both compressed ROM chunks stay **100% untouched**.
- Our expansion code cave at **`$00C00000` (`ROM 0x400000..0x5FFFFF`)** patches the unpacked 68000 code directly in DRAM (`$008000..$0202FF`), initializes DX RAM state, and jumps to `$00008000`.

## 4. Code & Data Caves (With Provenance)
| File Offset Range | CPU Address Range | Kind | Capacity | Provenance | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `0x000000..0x00028A` | `$800000..$80028A` | data | `651 B` | Atari `jagcrypt` RSA-519 / big-endian MD5 signature (`src/jag_sign.py`) | Real-hardware Jaguar BIOS boot signature (`$8002C0..$C00000`) |
| `0x0020A6..0x0020AB` | `$8020A6..$8020AB` | hook | `6 B` | Disassembled boot stub (`jmp $8000.l`) | Boot redirect to `$C00000` DX init/patcher |
| `0x400000..0x5FFFFF` | `$C00000..$DFFFFF` | cave | `2 MiB` | Flat 6 MiB Jaguar cartridge expansion | DX boot patcher, 68k hooks, CRY LUTs, UI, minimap |

### Expansion Cave Slot Map (`$00C00000..$00DFFFFF`)
- `$00C00000..$00C000FF` (`0x400000`, `188 / 256 B`): `dx_boot_init` (table-driven DRAM patcher for Hooks 1–9 + DX RAM init + `jmp $8000`)
- `$00C00100..$00C0013F` (`0x400100`, `30 / 64 B`): `dx_acid_tick` (Hook 1: Acid Damage Nerf — 1 HP/frame)
- `$00C00140..$00C0019F` (`0x400140`, `64 / 96 B`): `dx_predator_honor` (Hook 2: Predator Honor Rebalance)
- `$00C001A0..$00C0021F` (`0x4001A0`, `100 / 128 B`): `dx_weapon_cycle` (Hook 3: 1-Button Weapon Cycle on Keypad `0`)
- `$00C00220..$00C002BF` (`0x400220`, `112 / 160 B`): `dx_predator_vision_cycle` (Hook 4: 1-Button Predator Vision Cycle on Keypad `#`, OFF → 5 modes → OFF)
- `$00C00300..$00C0037F` (`0x400300`, `98 / 128 B`): `dx_init_ee` (Hook 5: 128-byte EEPROM load + auto-migrate `$A5D1`)
- `$00C00380..$00C003DF` (`0x400380`, `60 / 96 B`): `dx_save_slot_seed` (Hook 6: Save active 16-bit seed to `cartcopy` slot before `Write_EE`)
- `$00C003E0..$00C0047F` (`0x4003E0`, `142 / 160 B`): `dx_init_active_seed` (Hook 7: Load slot seed or roll New Game seed + capture stock `AVP_VBCOUNT`)
- `$00C00480..$00C004DF` (`0x400480`, `74 / 96 B`): `dx_seed_level_rng` (Hook 8: Deterministic per-level PRNG seed in `RAND_SET`)
- `$00C00500..$00C008FF` (`0x400500`, `812 / 1,024 B`): `dx_options_menu_hook` (Hook 9: In-game DX Options Menu `*` + live `PERF_FRAME_CAP`)
- `$00C00900..$00C00AFF` (`0x400900`, `176 / 512 B`): `dx_menu_strings` (Pascal-length-prefixed HUD menu strings)
- `$00C00B00..$00C00B5F` (`0x400B00`, `68 / 96 B`): `dx_safe_spawn` (Hook 10: always-on 5-tile safe enemy spawn bubble around player in `RAND_SET` `$015450`)
- `$00C01000..$00C015FF` (`0x401000`, `1,536 B`): `dx_cry_luts` (6 × 256-byte CRY chroma LUTs, 8-byte aligned; Phase 2B)

*(Note: Retail 4 MiB ROM also has 11,516 bytes of trailing padding at `0x3FD304..0x3FFFFF`, left untouched.)*

## 5. Locked-In Feature Scope & `dx_flags` Bitmask (EEPROM Word `$01`)
| Bit(s) | Flag Name | Feature |
| :--- | :--- | :--- |
| 0 | `OPT_INF_AMMO` | All 4 starting weapons unlocked + infinite weapon ammo (Marine & Predator; Medi-Comp stays finite) |
| 1 | *(unused — cut)* | ~~Custom OP color map~~ (removed per user playtest feedback) |
| 2 | `OPT_MAP_FIXED` | Built-in automap orientation (`0` = Rotating, `1` = Fixed North-Up) |
| 3 | `OPT_FLOOR_COLORS` | Colored walls per floor (built-in automap + 3D corridor CRY tinting on load) |
| 4 | *(unused — cut)* | ~~Custom OP compass~~ (removed per user playtest feedback) |
| 5 | `OPT_CYCLE_BTN` | *(Always ON — enforced `$01E0`)* 1-button weapon & Predator vision cycling |
| 6 | `OPT_ACID_NERF` | *(Always ON — enforced `$01E0`)* Reduced acid damage (`1 HP/frame`) |
| 7 | `OPT_DX_HONOR` | *(Always ON — enforced `$01E0`)* Rebalanced Predator Honor penalties |
| 8 | `OPT_ALIEN_KEEP_MAP` | *(Always ON — enforced `$01E0`)* Aliens retain explored automap layout on same-sublevel cocoon respawn |
| 9 | `OPT_RANDOMIZER` | Softlock-proof seeded keycard & item randomizer (Xorshift16 + Tiered Forward-Fill) |
| 10 | `OPT_ROGUELIKE` | Permadeath mode (wipes save slot checksum on death) |
| 11–12 | `PERF_FRAME_CAP` | Frame-pacing (`00` Stock 12 NTSC/12.5 PAL, `01` 10 FPS (`6`), `10` 15 FPS (`4`), `11` Uncapped (`2`)) |
| 13 | *(unused — cut)* | ~~2×-wide wall columns~~ (requires custom GPU Blitter pass) |
| 14 | `PERF_COMPACT_VIEW` | Compact "Turbo" 256-px 3D viewport (GPU `31..289` + OP `IWIDTH=64, XPOS=32` pure black bars, 20% less GPU & OP bus bandwidth) |
| 15 | *(unused — cut)* | ~~Tighter draw distance~~ (removed per user playtest feedback) |

**Explicitly Cut:** All 1993 prototype content (Acid-Hop/Jump, Body Armor, Grenade Launcher, prototype textures), Pro Controller L/R strafe, rotary/ST mouse support, Alien cocoon HUD counter, quick-save shortcut.

**Phase 3 Planned Addition:** Main-menu / title-screen **DX Options Menu** so pre-run options (`OPT_RANDOMIZER`, `OPT_ROGUELIKE`, `OPT_FLOOR_COLORS`, `OPT_MINIMAP`, etc.) can be configured before starting a New Game.

## 6. Key DRAM Addresses & Routines
*(Cross-referenced from BigPEmu `avp_common.h` / `avp.c` and verified in decompressed `dram_008000.bin`)*

### Confirmed DRAM Variables
- `$0002EE60` (`u32`): `AVP_JOY_EDGE` — Player 1 active-LOW newly pressed button bitmask (computed at `$008E4A..$008E74`)
- `$0002EE68` (`u32`): `AVP_JOY_HELD` — Player 1 active-LOW held button bitmask (bit 29=A, 28=Pause, 25=B, 23=Right, 22=Left, 21=Down, 20=Up, 19=1, 18=4, 17=7, 16=`*`, 13=C, 9=Option, 7=2, 6=5, 5=8, 4=`0`, 3=3, 2=6, 1=9, 0=`#`)
- `$0002EE84` (`u32`): VBlank/frame timer (low 16-bit word at `$0002EE86` used for New Game seed entropy)
- `$0002EEA0` (`u16`): `AVP_VBCOUNT` — native VBlank frame-pacing divisor (`5` = 15 Hz NTSC, `4` = 20 Hz NTSC / 16.6 Hz PAL, `2` = 60 Hz)
- `$0002F1CE` (`s32`): `AVP_X_POS`, `$0002F1D2` (`s32`): `AVP_Y_POS`, `$0002F1D6` (`s32`): `AVP_CENTER_ANGLE`
- `$0002F1DA` (`u16`): `AVP_PLAYER_TYPE` (`0` = Human/Marine, `4` = Alien, `8` = Predator)
- `$0002F306` (`u16`): `AVP_CUR_WEAPNO` (current equipped weapon `1..4`)
- `$0002F30A` (`u8`): `AVP_NEW_WEAPS` (owned weapon bitmask, bits `1..4`), `$0002F30C` (`u16`): `AVP_NEW_WEAPNO` (requested weapon switch)
- `$0002F362` (`u16`): `AVP_MAX_WEAP` (selectable weapon count `0..4`, indexes jump table `$00024740`)
- `$0002F378` (`u8`): `AVP_IN_PAUSE`
- `$0002F5AA` (`u16`): `AVP_CUR_LEVEL`
- `$00030A6A` (`u16`): `AVP_PLAYER_ENERGY`, `$00030A6C` (`u16`): `AVP_MAX_ENERGY`
- `$00030A72` (`u32`): `AVP_PAIN_COLLS` (pain screen-flash CRY table pointer)
- `$00030A76` (`u32`): `AVP_SCORE` (Predator Honor / score)
- `$00030A7C` (`u16`): `AVP_PAIN`
- `$00030A88` (`u16`): Predator vision spectrum index (`0, 4, 8, 12, 16` into `$0247C8`)
- `$00030A8A` (`u16`): Predator vision transition countdown timer
- `$00030A95` (`u8`): Predator cloak/vision toggle (`0` = off, `$FF` = on), `$00030A96` (`u8`): cloak/vision state (`0` = off, `1` = deactivating, `2` = active)
- `$00030AA4` (`u16`), `$00030AA6` (`u16`): Native PRNG state (seeded from `HC`/`VC` at `$0000F68C`, stepped by `$0000F6A2`)
- `$000310D6` (`u32`): `AVP_AUTOMAP_RECT_PTR` — pointer to 8-byte automap viewport rect (`{ u16 x, y, w, h }` at `$24EDE` Marine / `$24EE6` Alien / `$24EEE` Predator), **NOT** a CRY color! Passed to GPU mailbox `$7F94.w` at `$013556`.
- `$00039834` (`u32`): `AVP_NEW_MESSAGE` — pointer to 24-byte HUD 3-line message struct (`{ u32 $00FF00FF, char* l1, char* l2, char* l3, u32 $00FF0005, u32 0 }`, Pascal-length-prefixed strings; font supports `A-Z`, `0-9`, `:`, `#`, space, max 14 chars/line); `$00039838` (`u32`): `AVP_MSG_INFO` (loaded from `$39834` by `$0135E4`; clearing both suppresses banner drawing)
- `$0003EAE0`: `AVP_COLLMAP` (64×64×2 = 8 KB), `$00040AE0`: `AVP_OBJMAP` (8 KB), `$0004FC00`: `AVP_MAZE_DATA` (8-byte header at `$0004FBF8`)
- `$0004BF70` (`u32`): `savegame` — pointer to loaded save slot in `cartcopy` (`$4BF88` Slot 0, `$4BF9C` Slot 1, `$4BFB0` Slot 2, or `0` = New Game)
- `$0004BF88..$0004C007` (`128 B`): `cartcopy` — 128-byte 93C46 EEPROM mirror (`0..59` = 3×20 B save slots; `60..99` = 5 high scores; **`100..123` = `$0004BFEC..$0004C003` unused 24 B covered by `Check_EE()`**; `124..127` = `$0004C004` 32-bit checksum `sum(longs 0..30) ^ $1234FAC3`)
- `$0004F000..$0004FBF7` (`3,064 B`): Unreferenced DRAM gap between BSS end (`$04C008`) and maze header (`$04FBF8`) — DX runtime RAM (confirmed working in Phase 1 BigPEmu playtest):
  - `$0004F000` (`u16`): `dx_flags` (default `$01E0` = `OPT_CYCLE_BTN | OPT_ACID_NERF | OPT_DX_HONOR | OPT_ALIEN_KEEP_MAP`, enforced on boot and EEPROM load)
  - `$0004F002` (`u16`): `dx_menu_open` (`u8` at `$4F002`) / `dx_menu_idx` (`u8` at `$4F003`)
  - `$0004F004` (`u8`): `dx_menu_dirty` (`0`/`1`), `$0004F005` (`u8`): reserved (`0`)
  - `$0004F006` (`u16`): `dx_stock_vbcount` (saved retail `AVP_VBCOUNT` for `PERF_FRAME_CAP == 00`)
  - `$0004F008` (`u16`): `dx_active_seed` (active run's non-zero 16-bit RNG seed)
  - `$0004F00A` (`u16`): `dx_rng_state` (16-bit Xorshift working state)
  - `$0004F00C` (`u16`): `dx_spawn_tries` (retry counter for 15-tile safe spawn fallback)
  - `$0004F00E` (`u16`): `dx_map_level` (sublevel ID of retained Alien automap)
  - `$0004F010` (`u8`): `dx_panels_tinted` (`1` once wall panels are tinted, forces cache bypass on reload)
  - `$0004F014` (`u32`): `dx_active_slot_ptr` (persistent active EEPROM save slot ptr `$4BF88`/`$4BF9C`/`$4BFB0` — survives retail `$00C404 clr.l $4BF70` for `OPT_ROGUELIKE`)
  - `$0004F020..$0004F07F` (`96 B`): Dynamic DX Options 3-line HUD message struct + Pascal string buffers
  - `$0004F100..$0004F1FF` (`256 B`): Shuffled copy of active level's `$30A30` corpse/keycard drop table (`OPT_RANDOMIZER`)
  - `$0004F200..$0004F2FF` (`256 B`): Temporary array of up to 128 floor-pickup object indices (`dx_randomizer_floor`)

### Phase 2B/2C Cave Layout (`$00C00B00..$00C03CFF`)
- `$00C00B00..$00C00B7F` (`128 B`): Hook 10 `dx_safe_spawn` (15-tile radius + 64/128-try fallback)
- `$00C00B80..$00C00C7F` (`256 B`): Free space (old patch table slot)
- `$00C00C80..$00C00CDF` (`96 B`): Hook 11 `dx_alien_keep_map` (`$0134F8`)
- `$00C00CE0..$00C00DDF` (`256 B`): Hooks 12A/12B/12C + `dx_tint_wall_panel` (`$00F262`/`$00F286`/`$00F2EE`)
- `$00C00DE0..$00C00EDF` (`256 B`): Hook 13 `dx_automap_hook` (`$013536`, built-in Fixed North-Up)
- `$00C00EE0..$00C00F7F` (`160 B`): Hook 14 `dx_title_logo_hook` (`$0001FBF0`, reveals 48×56 Jaguar RGB16 `R5B5G6` DX logo at `(244, 52)` overlapping bottom-right of `R` in `PREDATOR`)
- `$00C00F80..$00C00FFF` (`128 B`): Hook 15 `dx_roguelike_death` (`$0000C3D8`, wipes active save slot in EEPROM on true death)
- `$00C01000..$00C015FF` (`1,536 B`): `dx_cry_luts` (6 × 256-byte clamped CRY chroma LUTs)
- `$00C01600..$00C017FF` (`512 B`): Hook 16 `dx_randomizer_corpses` (`$0000F846`, softlock-proof seeded corpse/keycard shuffle)
- `$00C01800..$00C018FF` (`256 B`): `dx_randomizer_floor` (called from Hook 8 `RAND_SET`, seeded floor-pickup shuffle)
- `$00C01900..$00C019FF` (`256 B`): Hook 17 `dx_compact_op_hook` (`$0000D3E0`, OP `IWIDTH=64/XPOS=32/DATA+64` pure black bars)
- `$00C01B00..$00C01CFF` (`512 B`): Relocated DRAM patch table (23 hooks, `334 B` used)
- `$00C01E00..$00C027FF` (`2,560 B`): Ultra-lean 5-row contextual in-game `dx_options_menu_v3` (`882 B` used; remembers last cursor position)
- `$00C02800..$00C03CFF` (`5,376 B`): `48×56` Jaguar 16-bit RGB16 (`R5B5G6`) title screen DX logo (`assets/dx_logo.png`)
- `$00C04000..$00C0427F` (`640 B`): 5-item Main Menu list (`DX OPTIONS`) + Main-Menu DX Options row strings (`540 B` used)
- `$00C04280..$00C042BF` (`64 B`): Hook 20 `dx_main_menu_down_lim` (`$01F4C8`)
- `$00C042C0..$00C0433F` (`128 B`): Hook 21 `dx_main_menu_dispatch` (`$01F19C`)
- `$00C04340..$00C04FFF` (`3,264 B`): Full-screen 11-row native `dx_main_menu_options` (`994 B` used)

### Confirmed DRAM Code Sites (Verified Byte-Matched)
- `$0085A4..$00861E`: DRAM startup (`a7 = #$7548`, calls `Init_EE` at `$0085F2`, video init `$9022` at `$008608`)
- `$008890..$0088A6`: `LoadGame` — sets `$0004BF70` (`savegame`) to `$4BF88 + slot * 20`
- `$008DF0..$008E7A`: Player 1 joypad matrix poll (writes `$0002EE68` held and `$0002EE60` edge)
- `$009022..$009094`: Video/region init (reads `CONFIG` `$F14002` bit 4 for PAL/NTSC and sets `AVP_VBCOUNT` at `$00905C` / `$009090`)
- `$00C4EE`: `AVP_PCADDR_COPY_VIEWPOS_A`
- `$00C576..$00C5AA`: Main in-level loop (`jsr $F7AE` player, `jsr $15478` AMPs, death check, HUD update `$D418`, swap/VBlank `$D3C8`, HUD overlay `$D422`, Pause `$CA3C`)
- `$00C944`: Reads `AVP_VBCOUNT` (`$0002EEA0`) in frame-pacing wait
- `$00D0CE..$00D20E`: `MakeSave` (`$0D0CE`) and `SaveGame` (`$0D204: bsr.w $D0CE; jsr $20212.l`)
- `$00F68C..$00F6C4`: Native PRNG seed (`$0F68C`) and step (`$0F6A2`)
- `$0153FA..$015476`: `RAND_SET` — level item/enemy spawner (calls `$00F6A2`)
- `$020198..$0202C8`: Retail 93C46 EEPROM subsystem (`Init_EE` `$20198`, `Default_EE` `$201A8`, `Check_EE` `$201D4`, `Read_EE` `$201F2`, `Write_EE` `$20212`, `eewrite` `$20240`, `eeread` `$2029C`)
- `$01014E..$0102CC`: **Predator Vision State Machine** — checks `$30A96`/`$30A95`, cycles vision mode via Keypad `6` (`$2039C` at `$010250`) indexing `$0247C8` (`$30A88 += 4`, wrapping at `$14`).
- `$0102CE..$01044E`: **Combat / Weapon / Cloak Input** — `Option` (`bit 9`) toggles `$30A95` for Predator at `$0102E6`; Marine/Predator weapon keys `1..4` (`$2038C..$20398`) set `d5` and check `btst d5, $2F30A` at `$01043E` before writing `$2F30C`.
- `$01738A..$0173FE`: **Kill Score / Predator Honor Calculation** — checks `AMP_FLAG_PHIT` (bit 7), looks up base points from `$029CAA[creature*4]`, then for Predator (`AVP_PLAYER_TYPE == 8`): invisible (`AMP_FLAG_INVHIT` bit 11) + ranged → `-2x` (`neg.l; asl.l #1`), invisible + melee (`AMP_FLAG_CLOSEHIT` bit 10) → `-1x` (`neg.l`), visible + melee → `+1x`, visible + ranged → `+0.5x` (`asr.l #1`), then `add.l d0, $30A76.l` (clamped `>= 0`).
- `$01749C..$0174F4`: **Dead Alien Acid Pool Tick** — assigned to `amp->mode` at `$017380`; calls `AVP_PCADDR_AMP_RANGE_PLAYER` (`$0163D0`), checks `AVP_AMP_PROXFLAG` (`$042AE0`), plays sizzle SFX (`$22348`), and executes `subi.w #3, $30A6A.l` (`AVP_PLAYER_ENERGY`) at `$0174DE` every frame.

### Hypotheses / To Verify in Ghidra / BigPEmu
- Runtime verification that `$0004F000..$0004FBF7` is never written by GPU/Blitter/DMA across title, level load, and gameplay

## 7. Real-Hardware Safety Rules (Atari Jaguar)
- **68000 → GPU/DSP bus rule**: Always use `move.l` (never `move.w`, `move.b`, or `clr.l`) when accessing GPU/DSP local RAM or registers; never stop GPU/DSP directly from 68k via `G_CTRL`/`D_CTRL`.
- **JOYSTICK audio mute bug**: Always keep bit 8 (`$0100`) set on every write to `JOYSTICK` (`$F14000`) or real Jaguar hardware mutes audio.
- **Bus contention**: Use `stop #$2000` when waiting on VBlank; keep per-frame 68000 hooks minimal (~11k instructions/frame budget on stock silicon).
- **Object Processor alignment**: All OP objects and bitmap data must be 8-byte (phrase) aligned; splice into the Object List strictly during VBlank.

## 8. Ghidra Projects
- Cart ROM (`$800000`): `~/tools/ghidra-projects/alien-vs-predator-dx/Alien_vs_Predator_World_.j64`
- Decompressed 68k DRAM (`$008000`): `~/tools/ghidra-projects/alien-vs-predator-dx/dram_008000.bin`
