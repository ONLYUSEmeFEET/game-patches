# Rampage: World Tour (N64) — Project Context

## 1. Base ROM & Architecture
- **Target ROM:** `roms/Rampage - World Tour (USA).z64`
  - **Size:** `12,582,912` bytes (`0xC00000`, 12 MB, big-endian `.z64`)
  - **CRC32:** `211119DD`
  - **N64 Header:** Title `'RAMPAGE'`, Code `NRPE`, Version `0`, Entry `0x80000400`, CRC1 `0xC29FF9E4`, CRC2 `0x264BFE7D`
  - **Microcode:** `RSP Gfx ucode F3DEX 1.21` (`ROM 0x0BECF0`)
- **Reference ROM (for backporting):** `roms/Rampage 2 - Universal Tour (USA).z64`
  - **Size:** `12,582,912` bytes (`0xC00000`), **CRC32:** `7614EE0D`, Entry `0x80000400`, `F3DEX 1.23` (`ROM 0x093610`)
  - Built directly on top of the Rampage: World Tour N64 codebase (identical `TextObj` layout, identical `DrawTextObj`, leftover World Tour strings in `.rodata`).
- **CPU / ISA:** MIPS R4300i (Big-Endian, `MIPS:BE:64:64-32addr` / o32).
- **Address Mapping (Boot Segment):**
  - `ROM 0x001000..0x0BF500` → `CPU 0x80000400..0x800BE900` (`CPU = ROM + 0x7FFFF400`, `ROM = CPU - 0x7FFFF400`).
  - **Note:** All MIPS code is uncompressed inside the first 1 MB (`ROM 0x001000..0x07xxxx` main `.text`, plus a second code segment at `ROM 0x0C0000..0x0Dxxxx` DMA'd to `CPU 0x8013xxxx` at boot). Zero code overlays exist at `>= 0x200000`.
- **N64 Checksum Requirement:** Any modification to `ROM 0x001000..0x101000` requires recalculating N64 header CRC1/CRC2 (`0x10..0x17`, CIC-6102) before testing or BPS generation.

---

## 2. Verified 4 MB RDRAM Memory Map & Code Cave Strategy
Verified from `ramMain` (`CPU 0x80000400` / `ROM 0x001000`), `init_heap` (`CPU 0x80064D50` / `ROM 0x065950`), and boot DMA (`CPU 0x800616CC..0x80061760` / `ROM 0x0622CC..0x062360`):

| RDRAM Range | Purpose |
| :--- | :--- |
| `0x80000400..0x800BE900` | Main `.text` + `.rodata` + `.data` (loaded by IPL3 from `ROM 0x001000..0x0BF500`) |
| `0x800BE900..0x80137790` | Main `.bss` (size `0x00078E90`, zeroed by `ramMain`) |
| `0x8013xxxx..0x8015xxxx` | Second code segment DMA'd from `ROM 0x0C0000..0x0Dxxxx` at `0x80061750` |
| `0x8017xxxx..0x801D4CC0` | Framebuffers / audio / static buffers |
| `0x801D4CC0..0x803FFE00` | Dynamic Heap (~2.22 MB; `g_heap_start`=`0x8010FA58`, `g_heap_end`=`0x8010FA5C`, `g_heap_top`=`0x8010FA60`) |
| `0x803FFE00..0x80400000` | 512-byte boot asset table DMA'd from `ROM 0x0FD960..0x0FDAA0` (`0x140` bytes) |

### Active Safe Cave (Stock 4 MB N64 Compatible — Implemented in Specs 1–3)
- **ROM Payload Cave:** `ROM 0xBC8000..0xBC9FFF` (8 KB allocated inside the verified 237.6 KB free tail `ROM 0xBC4985..0xC00000`; Specs 1+2+3 use `6,148 / 8,192 B` = `75.0%`, `2,044 B` still free).
- **RDRAM Cave (`0x803F0000..0x803FFE00`, 63.5 KB):** Reserved by lowering `heap_end` at `CPU 0x80064D60` (`ROM 0x065960`: `ori $t7, $t7, 0x0000`), loaded at boot via `Boot_LoadPayload` (`CPU 0x800162E0`) calling `LoadCodeOverlay` (`0x80062740`) + `osInvalICache` (`0x8006B520`).
  - `0x803F0000..0x803F1FFF` (8 KB): Executable code & read-only data (Spec 1 SRAM driver + Spec 2/3 7-item Main Menu, 7-row Unleashed Submenu, 134-City Select, and 9 Gameplay Modifier hooks).
  - `0x803F2000..0x803F3FFF` (8 KB): Custom BSS (zeroed at boot by `LoadCodeOverlay`):
    - `0x803F2000` (`g_unleashed_opts`, 16 bytes, persisted in SRAM `+0x6BC..+0x6CB`, all-zeros = vanilla): `+0x00` (`u16`) `city_idx` (`0..133`), `+0x02` (`u8`) `damage_friends` (`0=ON, 1=OFF`), `+0x03` (`u8`) `share_lives` (`0=OFF, 1=ON`), `+0x04` (`u8`) `difficulty` (`0=MEDIUM, 1=EASY, 2=HARD`), `+0x05` (`u8`) `lives_mod` (`0=DEFAULT, 1=3, 2=5, 3=9, 4=INF`), `+0x06` (`u8`) `damage_mod` (`0=1X, 1=2X, 2=GOD, 3=0.5X`), `+0x07..+0x0F` reserved for Spec 4+.
    - `0x803F2010` (`g_unleashed_cursor`, `s16`): current row in Unleashed Submenu (`0..6`).
  - `0x803F4000..0x803F47FF` (2 KB): 16-byte-aligned SRAM DMA staging buffer (`0x800` bytes).
  - `0x803F4800..0x803FFDFF` (~45.5 KB): Free reserved RDRAM for future specs.
- **Do NOT use:** `ROM 0x0FDC2E..0x0FFAC0` (zero run inside a `.pal` asset table containing `r3pal.pal` / `ianim.pal`).

---

## 3. Verified OS / Engine Functions (RWT)

| Symbol | CPU Addr | ROM Offset | Notes |
| :--- | :--- | :--- | :--- |
| `ramMain` | `0x80000400` | `0x001000` | Clears `.bss` (`0x800BE900`, len `0x78E90`), sets `$sp=0x800DE500`, jumps to `boot` |
| `DrawTextObj` | `0x80000A80` | `0x001680` | Renders a `TextObj *` in `$a0` (calls `0x800010A4` + `0x80000AA8` → `0x80000FE4` + `draw_cb`) |
| `DrawParsedTextObj` | `0x80000ADC` | `0x0016DC` | Renders dynamic string using `g_text_str_ptr` (`0x800BFE3C`) after `ParseTextObj` |
| `TextCb_Centered` | `0x80000B10` | `0x001710` | Sets style flags (`0x8002`, `0x00010001`, `0x8101`) and calls `TextSpawnGlyphs` (`0x80000BCC`) |
| `TextCb_Left` | `0x80000B50` | `0x001750` | Sets style flags (`0x8002`, `0x00010000`, `0x8101`) and calls `TextSpawnGlyphs` (`0x80000BCC`) |
| `TextSpawnGlyphs` | `0x80000BCC` | `0x0017CC` | Core glyph sprite spawner (BinDiff-matched to R2UT `0x800008BC`) |
| `ParseTextObj` | `0x800010A4` | `0x001CA4` | Parses `TextObj *` in `$a0` into active text state before `DrawParsedTextObj` |
| `GetPadPressed` | `0x8001228C` | `0x012E8C` | Edge-triggered button mask `(g_pad_held ^ prev) & g_pad_held` |
| `Menu_StartGame` | `0x800122AC` | `0x012EAC` | Main menu item 0 handler (`START GAME`, exclusive writer of `g_menu_state = 1`) |
| `Menu_MusicVol` | `0x80012328` | `0x012F28` | Main menu item 4 handler (`MUSIC VOLUME`) |
| `Menu_SfxVol` | `0x8001248C` | `0x01308C` | Main menu item 3 handler (`SFX VOLUME`) |
| `Menu_GameMode` | `0x80012654` | `0x013254` | Main menu item 1 handler (`GAME MODE`, cycles 1P/2P/3P) |
| `Menu_CtrlConfig` | `0x80012964` | `0x013564` | Main menu item 2 handler (`CONTROLLER CONFIG`) |
| `Menu_CtrlPak` | `0x80012C24` | `0x013824` | Main menu item 5 handler (`CONTROLLER PAK`, sets state `0x800BF7C4 = 7`) |
| `Menu_DrawMainMenu` | `0x80012CA0` | `0x0138A0` | Draws Main Menu items (hooked at `0x80012CC8` in Spec 2 for 7 items) |
| `Menu_CleanupBanner` | `0x80012E0C` | `0x013A0C` | Frees bottom-bar banner sprites (`0x800BFEF4..0x800BFEFC`) |
| `Menu_CleanupMainMenu` | `0x80012E90` | `0x013A90` | Kills Main Menu item objects (hooked at `0x80012EB0` in Spec 2 for 7 items) |
| `Menu_SetBanner` | `0x80012FC0` | `0x013BC0` | Spawns bottom-bar banner (`0`=Main Menu, `1`=Monster Select, `3`=Submenu) |
| `Menu_StateDispatch` | `0x80014B78` | `0x015778` | `switch (g_menu_state)` (hooked in Spec 2 for 7-item State 0, State 1 City Select, States 10–12 Unleashed) |
| `Menu_TickEpilogue` | `0x80015120` | `0x015D20` | Epilogue of `FUN_80014A6C` (`lw $ra, 0x14($sp); lw $v0, 0x1c($sp); jr $ra`) |
| `CPak_ShowMsg` | `0x8001538C` | `0x015F8C` | Displays popup msg `0x800798BC[$a0]` (caller must set `*(s16*)0x800DBD66 = 0xB4`) |
| `CPak_Load` | `0x800162D0` | `0x016ED0` | Hooked in Spec 1 → `j Sram_Load`; `0x800162E0` holds `Boot_LoadPayload` trampoline |
| `CPak_Save` | `0x80016754` | `0x017354` | Hooked in Spec 1 → `j Sram_Save` (returns `0x3E8` on success) |
| `CPak_UnpackOptions` | `0x80016E50` | `0x017A50` | Unpacks options from `g_save_buf + 0x6B4 * $a0` |
| `CPak_PackOptions` | `0x80017078` | `0x017C78` | Packs options into `g_save_buf + 0x6B4 * $a0` (must pass `$a0 = 0`) |
| `CPak_PackSaveGame` | `0x800171D8` | `0x017DD8` | Packs gameplay globals & players into `g_save_buf + 0x6B4 * $a0` |
| `CPak_UnpackSaveGame` | `0x80017430` | `0x018030` | Restores saved game (`$a0=0, $a1=skip_ctrl_chk`; returns `0`=none, `-1`=ctrl fail, `1`=ok) |
| `KillObjById` | `0x8002F674` | `0x030274` | Deletes active UI/text object(s) matching `u16 obj_id` in `$a0` |
| `ResetWorldTourProgress` | `0x8004D118` | `0x04DD18` | Leaf routine zeroing `0x800DB09E..0x800DB0B0` |
| `PlaySfx` | `0x8005D200` | `0x05DE00` | Plays sound effect `$a0` (`0x54` = confirm, `0x56` = error/alert, `0x5B` = cursor) |
| `boot` | `0x800600D0` | `0x060CD0` | Libultra thread/scheduler startup |
| `Boot_AfterOverlay` | `0x800603AC` | `0x060FAC` | Called at `0x8006177C` (tail-called by `Boot_LoadPayload`) |
| `LoadCodeOverlay` | `0x80062740` | `0x063340` | `LoadCodeOverlay(rom_start, rom_end, ram_start, bss_end)` |
| `init_heap` | `0x80064D50` | `0x065950` | Initializes dynamic heap (`0x801D4CC0..0x803FFE00`; patched to `0x803F0000`) |
| `osRecvMesg` | `0x80069CF0` | `0x06A8F0` | Libultra blocking message receive |
| `osInvalDCache` | `0x8006B290` | `0x06BE90` | Libultra D-cache invalidation |
| `osPiStartDma` | `0x8006B340` | `0x06BF40` | Libultra PI DMA transfer |
| `memcpy` | `0x8006B450` | `0x06C050` | Standard memory copy (`$a0=dst, $a1=src, $a2=len`) |
| `osInvalICache` | `0x8006B520` | `0x06C120` | Libultra I-cache invalidation (`cache 0x10/0x00`) |
| `osWritebackDCache` | `0x8006E440` | `0x06F040` | Libultra D-cache writeback (`cache 0x19/0x01`) |
| `__osDisableInt` | `0x8006E620` | `0x06F220` | Clears CP0 Status.IE and returns previous IE bit |
| `__osRestoreInt` | `0x8006E640` | `0x06F240` | Restores CP0 Status.IE from `$a0` |
| `osEPiRawStartDma` | `0x8006EB30` | `0x06F730` | Raw Extended PI DMA (used for Domain 2 SRAM `0xA8000000`) |

---

## 4. Verified Data Structures & Tables (RWT)

### `TextObj` (24-byte header + 4-byte-aligned ASCII string + optional format arg pointers)
- `+0x00`: `void *font_ptr` — `0x80077080` (standard menu font) or `0x80077200` (secondary font); each is a 96-entry (`0x180`-byte) ASCII `' '..'~'` glyph handle table (`0x4F00xxxx`).
- `+0x04`: `u32 flags` (`2` = standard).
- `+0x08`: `u16 x`, `+0x0A`: `u16 y`.
- `+0x0C`: `u32 color` (`0x0053` = unselected, `0x0164` = highlighted).
- `+0x10`: `void (*draw_cb)()` (`0x80000B50` left, `0x80000B10` centered).
- `+0x14`: `u32 obj_id` (for `KillObjById`).
- `+0x18`: `char text[]` (null-terminated ASCII, padded to 4-byte boundary; e.g. `DAY %d ` at `0x800B08E0` has `u32 *arg0 = 0x800D663C` right after the string).
- **CRITICAL (`FUN_80000fe4` NULL-sentinel pitfall):** `FUN_80000fe4` reads `puVar1 = *(u32*)((str + strlen(str) + 4) & ~3)` and treats it as a `printf` argument pointer if `(puVar1 & 0x80000000) == (puVar1 & 0xFF000000)`. That test **falsely matches `0x00000000`** (alignment padding!), causing a NULL dereference hang. Every custom `TextObj` MUST append a 4-byte non-pointer sentinel (`0x01000000`) after its 4-byte-padded NUL-terminated string.

### Menu Tables & State
- **Main Menu Table:** `CPU 0x80079674` (`ROM 0x07A274`), 6 × 16-byte entries, NULL-terminated at `0x800796D4`.
  - Entry layout: `{ TextObj *sel, TextObj *unsel, void (*handler)(), u16 sel_id, u16 unsel_id }`.
- **Controller Pak Submenu Table:** `CPU 0x800796DC` (`ROM 0x07A2DC`), 5 × 16-byte entries, NULL-terminated at `0x8007972C`.
- **Menu State Jump Table:** `CPU 0x80087584` (`ROM 0x088184`), 10 entries (States `0..9`; State `0` = Main Menu `0x80014BA4`, State `7` = Controller Pak `0x80015064`).
- **Menu RAM:**
  - `0x800BF7C4` (`s16`): `g_menu_state` (`0..9` vanilla; `10..12` Unleashed Submenu enter/loop/exit)
  - `0x800BF7D0` (`s16`): `g_menu_cooldown` (input debounce timer, set to `0x0B` on transition / `0x08` on fast city step)
  - `0x800BF7BC` (`s16`): `g_num_players_idx` (`0` = 1P, `1` = 2P, `2` = 3P)
  - `0x800BF7DE` (`s16`): `g_menu_cursor` (Main Menu selected row index, `0..6`)
  - `0x800BFE3C` (`u32`): `g_text_str_ptr` (`char*` used by `DrawParsedTextObj`)
  - `0x800D661C` (`s16`): `g_idle_timer` (30s Attract Mode timeout; halved on menu input)
  - `0x800D6632` (`s16`): `g_menu_subflag` (zeroed each menu frame)
  - `0x800DC474` (`u32`): `g_pad_held` (combined 1P–3P held button bitmask)
- **Pause Menu `TextObj`s:** `CPU 0x8009D8B4..0x8009D990` (`CONTINUE`, `QUIT`, `YES`, `NO`).

### City Tables (All 134 Cities Including Secret Levels)
- **City ASCII Strings:** `CPU 0x80084A40..0x80084FF0` (`ROM 0x085640..0x085BF0`), 134 consecutive null-terminated strings (`PEORIA` through `AREA 69`, `UNDERWORLD`, `WAREHOUSE`, `SUBURBIA`, `CALEB'S CITY`).
- **15-Group City Pointer Table:** `CPU 0x80085244..0x8008527F` (`ROM 0x085E44..0x085E7F`), 15 pointers to `{ u32 count; char *names[count]; }` (`grp 0` = 86 USA cities, `grp 1..13` = 43 World Tour cities, `grp 14` = 5 secret stages).
- **World-Tour / City RAM (`s16`):** `0x800DB09E` (`current_day`), `0x800DB0A0` (`usa_city_idx`), `0x800DB0A4` (`day_copy`), `0x800DB0A6` (`foreign_city_idx`), `0x800DB0A8` (`group_count`), `0x800DB0AA` (`current_group` `0..14`), `0x800DB0B2` (`secret_loop_flag`, must be `0`), `0x800DB0B4` (`secret_stage_idx` `0..4` for `grp 14` buildings/backgrounds).

### Player Struct Array (`g_players[3]`)
- **Base:** `CPU 0x800BF868`, **Stride:** `0x1CC` bytes (3 entries = `0x564` bytes total: P0=`0x800BF868`, P1=`0x800BFA34`, P2=`0x800BFC00`; 1-based code uses `0x800BF69C + id * 0x1CC`).
- **Verified Fields:**
  - `+0x00` (`u16`): player ID (`1`, `2`, `3`; `0` = unspawned)
  - `+0x02` (`s16`): **`lives`** (reserve lives; active health bar is 1 additional life; hooked in Spec 3 H1/H9)
  - `+0x04` (`s32`): **health** (16.16 fixed-point; `0x00640000` = `100.0` max health, verified at `0x80006438`)
  - `+0x44` (`u16`): status flags (bit 0 = active player)
  - `+0x46` (`u16`): player action/state (`0x26`/`0x37` = dead/human)
  - `+0xAC` (`s32`): **`health_delta`** (16.16 fixed-point; queued by `FUN_8004b90c`, applied & cleared per frame by `FUN_8002dfd8`)
  - `+0x118` (`s16`): initialized to `3` (or `7`) in `0x8000587C`
  - `+0x12C` (`s32`): previous/saved health
  - `+0x134` (`u16`): invulnerability/status timer

### Spec 3 Gameplay Functions & Hooks (Verified & Implemented)
- `FUN_8002db68` (`0x8002DB68`, hooked H1 @ `0x8002DE4C` / `ROM 0x02EA4C`): Player death / respawn / life decrement (Share Lives + Infinite Lives).
- `FUN_8004b724` (`0x8004B724`, hooked H4 @ `0x8004B724` / `ROM 0x04C324`): Sole central player damage routine (43 callers; Difficulty + Damage Modifier + GOD). Positive healing calls `FUN_8004b90c` (`0x8004B90C`) directly.
- `FUN_8005cd38` (`0x8005CD38`, hooked H9 @ `0x8005CE4C` / `ROM 0x05DA4C`): New Game player & starting-lives initializer (called by `FUN_80038c50` whenever `RAM_DAY_CURRENT == 0`; `Cave_ApplyCitySelect` leaves `0x800DB09E = 0` so all 134 cities route here on Day 1).
- 6 PvP Friendly-Fire entry points (all gated by `damage_friends` in Spec 3): `FUN_80048f4c` (H2 @ `0x80048F98`, ground punch/grab), `FUN_80049908` (H3 @ `0x8004992C`, air kick), `FUN_8004c630` (H5 @ `0x8004C630`, stomp), `FUN_800557f4` (H6 @ `0x800557F4`, thrown projectile), `FUN_80057ee8` (H7 @ `0x80057EE8`, grab/combo/eat; clears `*(u16*)0x800DBB78`), `FUN_800596d4` (H8 @ `0x800596D4`, special/roar).

### Spec 4 Polish, Branding & Extra Monster Colors (Verified & Implemented)
- **16 KB Cave Expansion:** `ROM 0xBC8000..0xBCBFFF` (`0x4000` B) -> `CPU 0x803F0000..0x803F3FFF` (14,416 / 16,384 B used). BSS relocated to `RAM_UNLEASHED_OPTS = 0x803F4000`, `RAM_UNLEASHED_CURSOR = 0x803F4010`, `RAM_SRAM_BUF = 0x803F6000..0x803F67FF` (100% compatible with existing SRAM saves).
- **Skip Controller Pak Boot Warning:** `S4-H1` (`0x80061838` / `ROM 0x062438`) and `S4-H2` (`0x80061840` / `ROM 0x062440`) NOP'd in `FUN_8006180c`; Rumble Pak init unaffected.
- **Controller Pak UI Scrub & Save Menu Polish:** Main Menu slot 5 (`g_main_menu_7[5]`, `Y=199`) renamed to `"SAVE / LOAD"`. All 5 Save/Load menu items shifted up (`Y = 95, 115, 135, 155, 179` in `ROM 0x0B0652..0x0B07FF`) to match the Unleashed Submenu framing (`top=95`, `RETURN TO MAIN MENU=179`).
- **Boot Defaults & SRAM Auto-Load (`FUN_800023b0` @ `ROM 0x002FB0..0x002FEB` + `hook_boot_autoload_sram` @ `0x062488` -> `Cave_BootInitAndAutoLoad`):** SFX Volume (`0x800BF7A8`) and Music Volume (`0x800BF7BA`) default to max (`0x7F` = 127), Auto-Save (`0x800BF7D4 = 1`, `0x8007CEFC = 1`) defaults to `ENABLED`, and `Cave_BootInitAndAutoLoad` silently restores any existing SRAM options, Unleashed settings, and all 15 High Scores (`0x8007D660..0x8007D713`) on boot.
- **Options + High Scores Auto-Save (`Cave_AutoSaveOptionsIfEnabled`):** Whenever `AUTO SAVE == ENABLED`, exiting the Unleashed Submenu (`Cave_UnleashedExit`) or starting a game (`Cave_ApplyCitySelect`) silently saves all options, Unleashed settings, and all 15 High Scores to SRAM while preserving any existing saved game (and `Sram_Save`/`Sram_Load` also persist the 3 saved-game monster color bytes from `g_save_buf+0x6D8..+0x6DA` in SRAM `+0x6CC..+0x6CE`).
- **Main Menu Branding:** `"UNLEASHED"` drawn at `(278,85)` (`COLOR_SEL`, `id=0x0418`) in `Cave_DrawMainItems` and killed in `Cave_CleanupMainItems` (Title Screen `©1997 Midway Games Inc.` intact).
- **9 Selectable Colors per Monster (`0..8`):**
  - `S4-H5a/b` (`0x80068628` / `ROM 0x069228`, `0x80068630` / `ROM 0x069230` in `FUN_80068604`) expand Monster Select Up/Down wrap from `0..3` -> `0..8`.
  - `S4-H6` (`0x8006874C` / `ROM 0x06934C` -> `Cave_GetMonsterPalette`) serves 15 deterministic 512-byte RGBA5551 themed palettes (**Toxic**, **Shadow**, **Arctic**, **Crimson**, **Golden** × George/Lizzie/Ralph) at `g_custom_monster_pals` (`0x803F1A50`, generated from clean ROM `0x0FFCC0..0x100EBF`, preserving invariant eye/teeth/claw indices including George's amber eyes at idx 9).
  - `S4-H7` (`0x80030C10` / `ROM 0x031810` -> `Cave_HudBarColor1`) and `S4-H8` (`0x80030C88` / `ROM 0x031888` -> `Cave_HudBarColor2`) serve matching RGB555 HUD health-bar fill & border colors (`g_hud_bar_fill_custom` / `g_hud_bar_border_custom`) for all 15 custom palettes (`4..8`) while keeping vanilla tables (`0x8007B6F8` / `0x8007B710`) for `0..3`.
- **Current Build Checksums (Specs 1–6 / v1.1):** Output ROM `CRC32=65FF9D53` (`MD5=CAD55DB47734433F879E6CB3569F1264`, `SHA1=697655BF1832A33F7E815EEDB2CFB92EE71BA79E`), CIC-6102 `4DE0F78E / 1D2AE47F`, BPS Patch `15,011 B` (`Rampage - World Tour Unleashed 64 v1.1.bps`, `Patch CRC32=2144DF1C`, round-trip OK; `v1.0.bps` archived in `archived/`).

### Spec 6 v1.1 QoL & High Scores Menu (Verified & Implemented)
- **Controller Config Auto-Save (`S6-H1` @ `0x800144AC` / `ROM 0x0150AC` -> `Cave_CtrlConfigExitAutoSave`):** Hooks `FUN_800143e8` (Menu State 4) to call `Cave_AutoSaveOptionsIfEnabled` after `FN_MENU_SET_BANNER(0)`, persisting all 3 players' button configs (`0x80085BF0..0x80085C4F`) whenever `AUTO SAVE == ENABLED`.
- **Restore Save QoL (`S6-H2` @ `0x80037F6C` / `ROM 0x038B6C` + `Sram_Load`):**
  - Patches `uRam800bfe8e` from `0x05` (5 frames) to `0x78` (120 frames, matching New Game in `FUN_800382b4`) so `RESTORE GAME` displays the City Name intro screen cleanly.
  - Inside `Sram_Load` after `CPak_UnpackSaveGame(0, 0)` succeeds, zeroes every player's score (`player + 0x24 = 0`) and restores every active player's health (`player + 0x04 = 0x00640000`).
- **6-Row Unleashed Submenu (`UNLEASHED_NUM_ROWS = 6`, `Y = 79, 99, 119, 139, 159, 179`):**
  - Added Row 3 **`VIEW HIGH SCORES`** (`STATE_HS_ENTER/LOOP/EXIT = 13/14/15`): renders official George / Lizzie / Ralph Top Five screens (`FUN_80011f58`), cycling with Left/Right/A and restoring Unleashed Menu cleanly on B (`FUN_80039d8c` + `FUN_800152e0` + `FUN_80015130`).
  - Added Row 4 **`RESET SCORES`** (`X=290` centered status `""` -> `CONFIRM?` -> `ERASED!`): 2-press confirmed reset copying the 180-byte vanilla Midway default High Scores table (`g_default_high_scores`, clean ROM `0x07E260..0x07E313`) into `0x8007D660` and saving to SRAM (`Sram_Save(0, 0)`).

### Spec 5 Title Branding, Rumble Pak Removal, Damage Scaling & Media-Inspired Palettes (Verified & Implemented)
- **Title Screen Branding (`S5-H1` @ `0x80011BF8` / `ROM 0x0127F8` -> `Cave_TitleDrawUnleashed`):** Moved `"UNLEASHED"` off the Main Menu onto the Title Screen (`FUN_80011b80`), centered at `(200, 92)` in solid non-blinking yellow (`COLOR_UNSEL = 0x0053`, `obj_id = 0x0000` for automatic Title Screen teardown).
- **Remove Blinking `"to use a rumble pak, insert it now"` Prompts:** `S5-H2` (`0x8003840C` / `ROM 0x03900C`: `b 0x80038450` in `FUN_80038384`) skips the Day 1 15-second prompt; `S5-H3` (`0x80017868` / `ROM 0x018468`: `b 0x8001789c` in `FUN_8001776c`) skips the post-city Auto-Save prompt.
- **Streamlined 4-Row Unleashed Submenu (`UNLEASHED_NUM_ROWS = 4`):** `CITY` (default `PEORIA`), `DAMAGE FRIENDS` (`OFF` default / `ON`), `DMG SCALING` (`VANILLA` default / `PER CITY` / `MILD` / `OFF`), `RETURN TO MAIN MENU`. Removed `LIVES`, `SHARE LIVES`, `DIFFICULTY`, and `GOD` (plus Spec 3 hooks `H1`, `H4`, `H9`).
- **Arcade Survival-Timer Damage Scaling (`player + 0x2C`):**
  - `S5-H4` (`0x8004B7C8` / `ROM 0x04C3C8` -> `Cave_DamageScalingCurve` in `FUN_8004b724`, non-delay-slot): controls the `>= 0x13ED` flat quarter-muncher escalation (`VANILLA` = full `+0x8000..+0x13000`, `MILD` = halved `+0x4000..+0x9800`, `OFF` = `0` bonus).
  - `S5-H5` (`0x80039058` / `ROM 0x039C58` -> `Cave_CityStartDmgReset` in `FUN_80038c50`): resets `*(u32*)(g_players[0..2] + 0x2C) = 0` at the start of every city when `DMG SCALING == PER CITY`.
- **15 Unique Monster Palettes + Matching HUD Health Bars (5 per monster, zero vanilla overlap):** George (`Cobalt Ape`, `Yeti/Albino`, `Mecha-Kong`, `Infernal Ape`, `Scarlet Ape`), Lizzie (`Classic Godzilla`, `Burning Godzilla`, `Reptar`, `Mecha-Lizzie`, `Crimson Rex`), Ralph (`Silver Werewolf`, `Blood Moon`, `Jon Talbain`, `Dire Wolf`, `Amaterasu`).

### Save Buffer & Cartridge SRAM Replacement
- **RAM Save Buffer (`g_save_buf`):** `CPU 0x800DBD68`, stride/size **`0x6B4` bytes (1,716 bytes)**.
  - `+0x28..0x4A`: day/city/world-tour globals (`0x800DB09E..`)
  - `+0x4C..0x5AF`: verbatim `0x564`-byte copy of `g_players[3]` (`0x800BF868`)
  - `+0x5B0`: `has_saved_game` flag
  - `+0x5B2..0x6B3`: options block (SFX/music volume, controller config, etc., unpacked by `0x80016E50`)
  - All 16 code references to `0x800DBD68` live inside `0x80016360..0x800175A4` (`CPak_PackSaveGame` = `0x800171D8`, `CPak_UnpackSaveGame` = `0x80017430`).
- **Save/Popup RAM & Message Table:**
  - `0x800BF7C8` (`s16`, `sh`/`lh`): `g_cpak_action` (`0`=idle, `1`=restore game, `3`=save options, `4`=autosave)
  - `0x800BF7D4` (`s16`, `sh`/`lh`): `g_auto_save` (`0`=DISABLED, `1`=ENABLED)
  - `0x800DBD64` (`s16`, `sh`/`lh`): `g_cpak_state` (`1`=done)
  - `0x800DBD66` (`s16`, `sh`/`lh`): `g_cpak_msg_timer` (popup auto-dismiss countdown; set to `0xB4` = 180 frames)
  - `0x800798BC` (`ROM 0x07A4BC`): UI popup `TextObj*` table (`0x07`=load failed, `0x0A`=Data loaded, `0x0B`=Data saved, `0x0C`=No previously saved game)
- **Implemented Save Hardware (Spec 1):** **256 Kbit (32 KB) Cartridge SRAM** (`PI_DOM2_ADDR2` = `0x08000000`), 2 KB block (`"RWTU"` magic + ver `1` + `0x6B4` `g_save_buf` + reserved Unleashed options + 32-bit checksum), accessed via interrupt-safe `Sram_Dma` (`__osDisableInt` + `PI_STATUS & 0x0B` retry + `osEPiRawStartDma` + `PI_STATUS_CLEAR_INTR` + `__osRestoreInt`). N64 Advanced Homebrew Header set (`0x34..0x37 = 01 01 01 FF`, `0x3C..0x3F = 45 44 45 30`).

---

## 5. Planned v1 Feature Scope (Tier 1 + Cartridge SRAM)
1. **Cartridge SRAM Save Replacement** (replace Controller Pak with 32 KB SRAM so Rumble Pak stays inserted)
2. **Custom Submenu** (`OPTIONS` / `UNLEASHED` entry in Main Menu → new submenu state)
3. **City Select** (all 134 cities including the 5 secret/hidden stages)
4. **Damage Friends: ON / OFF** (Friendly Fire toggle, backported from R2UT `0x800813E6`)
5. **Share Lives: ON / OFF** (Shared Lives toggle, backported from R2UT `0x800813E8` / `0x80025818`)
6. **Difficulty: EASY / MEDIUM / HARD** (backported from R2UT)
7. **Lives Modifier** (Starting lives / Infinite lives)
8. **Damage Modifier** (Damage scaling / God Mode)

---

## 6. Open Recon Targets (To Verify Before Spec)
- [x] Exact RWT `osInvalICache` (`0x8006B520`), `osWritebackDCache` (`0x8006E440`), `osPiStartDma` (`0x8006B340`).
- [x] RWT player struct base (`0x800BF868`), stride (`0x1CC`), `lives` (`+0x02`), `health` (`+0x04`), `active` (`+0x44`), `health_delta` (`+0xAC`), and save buffer (`0x800DBD68`, `0x6B4` bytes).
- [x] Exact `lives` offset (`+0x02`) and death/respawn (`FUN_8002db68`) + New Game init (`FUN_8005cd38`) (implemented & DIFF-verified in Spec 3).
- [x] RWT monster-vs-monster collision/damage routines (all 6 PvP sites H2/H3/H5/H6/H7/H8 implemented & DIFF-verified in Spec 3).
- [x] RWT central damage routine (`FUN_8004b724` / `FUN_8004b90c`, Difficulty + Damage Modifier implemented & DIFF-verified in Spec 3).
- [x] RWT new-game initialization routine (Menu State `1` via `Menu_StartGame` `0x800122EC` + `ResetWorldTourProgress` `0x8004D118` + `0x800DB09E..0x800DB0B4` implemented & DIFF-verified in Spec 2/3).
- [x] Exact Controller Pak low-level read/write calls in `0x800162D0..0x80017430` replaced with 32 KB Cartridge SRAM PI DMA (Spec 1 implemented & DIFF-reviewed).
- [x] **Spec 4 (Menu Polish, Branding & 9 Monster Colors):** Skip boot warning, scrub Controller Pak UI + Auto-Save hint, Main Menu `UNLEASHED` branding, and 5 new themed palettes per monster (implemented, live RetroArch verified, & Goldfish DIFF-verified).
- [ ] **Future Spec (Playable Balanced V.E.R.N. — On Hold):** Trace V.E.R.N. toxic-waste transformation flags/timer, sprite/animation tables, stat/damage multipliers, and Monster Select / Unleashed toggle integration.
