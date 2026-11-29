"""Verified symbols and constants for Rampage: World Tour (USA) N64."""

from __future__ import annotations

# Clean ROM identity
CLEAN_ROM_SIZE = 12_582_912  # 0xC00000 (12 MB)
CLEAN_ROM_CRC32 = "211119DD"
BOOT_CPU_OFFSET = 0x7FFFF400  # CPU = ROM + 0x7FFFF400 (for boot 1 MB)


def cpu_to_rom(cpu: int) -> int:
    return cpu - BOOT_CPU_OFFSET


# Cave & RDRAM layout (Specs 1–4: 16 KB code/rodata/palettes + BSS + SRAM buf)
ROM_CAVE_START = 0x00BC8000
ROM_CAVE_END = 0x00BCC000
ROM_CAVE_SIZE = ROM_CAVE_END - ROM_CAVE_START  # 0x4000 (16 KB)

RAM_CAVE_CODE = 0x803F0000   # 0x803F0000..0x803F3FFF (16 KB code + rodata + custom palettes)
RAM_CAVE_BSS = 0x803F4000    # 0x803F4000..0x803F5FFF (8 KB custom BSS, zeroed at boot)
RAM_UNLEASHED_OPTS = 0x803F4000    # 16-byte persistent Unleashed options (+0x00 u16 city_idx)
UNLEASHED_OPTS_SIZE = 0x0010
RAM_UNLEASHED_CURSOR = 0x803F4010  # s16 current row in Unleashed Submenu (0..5)
RAM_HS_MONSTER = 0x803F4012        # s16 active monster in High Scores viewer (0=George, 1=Lizzie, 2=Ralph)
RAM_ERASE_HS_STATE = 0x803F4014    # s16 Erase High Scores confirm state (0=idle, 1=CONFIRM?, 2=ERASED!)
RAM_SRAM_BUF = 0x803F6000    # 0x803F6000..0x803F67FF (2 KB 16-byte aligned SRAM staging buf)
RAM_CAVE_END = 0x803FFE00    # End of reserved RDRAM (63.5 KB total)

# SRAM block format (0x800 bytes at SRAM offset 0)
SRAM_BLOCK_SIZE = 0x0800
SRAM_MAGIC = 0x52575455      # "RWTU"
SRAM_VERSION = 0x00010000    # version=1 (u16), reserved=0 (u16)
SRAM_SAVE_BUF_OFF = 0x0008   # +0x008..+0x6BB: 0x6B4-byte copy of g_save_buf
SRAM_UNLEASHED_OFF = 0x06BC  # +0x6BC..+0x6CB: 16-byte copy of g_unleashed_opts
SRAM_CHECKSUM_OFF = 0x07FC   # +0x7FC..+0x7FF: 32-bit checksum over +0x000..+0x7FB

# Verified RWT Engine / Libultra functions (CPU addresses)
FN_DRAW_TEXT_OBJ = 0x80000A80
FN_DRAW_PARSED_TEXT = 0x80000ADC
FN_TEXT_CB_CENTERED = 0x80000B10
FN_TEXT_CB_LEFT = 0x80000B50
FN_PARSE_TEXT_OBJ = 0x800010A4
FN_DRAW_HIGH_SCORES = 0x80011F58
FN_GET_PAD_PRESSED = 0x8001228C
FN_MENU_START_GAME = 0x800122AC
FN_MENU_MUSIC_VOL = 0x80012328
FN_MENU_SFX_VOL = 0x8001248C
FN_MENU_GAME_MODE = 0x80012654
FN_MENU_CTRL_CONFIG = 0x80012964
FN_MENU_CTRL_PAK = 0x80012C24
FN_MENU_DRAW_MAIN = 0x80012CA0
FN_MENU_CLEANUP_BANNER = 0x80012E0C
FN_MENU_CLEANUP_MAIN = 0x80012E90
FN_MENU_SET_BANNER = 0x80012FC0
FN_MENU_TICK_EPILOGUE = 0x80015120
FN_MENU_INIT_BG = 0x80015130
FN_MENU_RESET_OBJS = 0x800152E0
FN_CPAK_SHOW_MSG = 0x8001538C
FN_CPAK_LOAD = 0x800162D0
FN_BOOT_TRAMPOLINE = 0x800162E0
FN_CPAK_SAVE = 0x80016754
FN_CPAK_UNPACK_OPTIONS = 0x80016E50
FN_CPAK_PACK_OPTIONS = 0x80017078
FN_CPAK_PACK_SAVE_GAME = 0x800171D8
FN_CPAK_UNPACK_SAVE_GAME = 0x80017430
FN_KILL_OBJ_BY_ID = 0x8002F674
FN_CLEAR_SCREEN = 0x80039D8C
FN_RESET_WORLD_TOUR = 0x8004D118
FN_PLAY_SFX = 0x8005D200
FN_BOOT_AFTER_OVERLAY = 0x800603AC
FN_LOAD_CODE_OVERLAY = 0x80062740
FN_OS_INVAL_DCACHE = 0x8006B290
FN_MEMCPY = 0x8006B450
FN_OS_INVAL_ICACHE = 0x8006B520
FN_OS_WRITEBACK_DCACHE = 0x8006E440
FN_OS_DISABLE_INT = 0x8006E620
FN_OS_RESTORE_INT = 0x8006E640
FN_OS_EPI_RAW_START_DMA = 0x8006EB30

# Verified RWT Tables & Fonts (CPU addresses)
FONT_MENU_STD = 0x80077080
TBL_MAIN_MENU_ORIG = 0x80079674   # 6 × 16-byte entries
TBL_CITY_GROUPS = 0x80085244      # 15 group pointers totaling 134 cities
NUM_CITIES = 134
NUM_CITY_GROUPS = 15

# Verified RWT RAM globals (CPU addresses)
RAM_GAME_STATE_ID = 0x800BF786    # u16: 0x120 = Attract Mode, 0x150 = In-Game
RAM_MENU_STATE = 0x800BF7C4       # s16 (sh/lh): 0..9 vanilla, 10..12 Unleashed
RAM_CPAK_ACTION = 0x800BF7C8      # s16 (sh/lh)
RAM_MENU_COOLDOWN = 0x800BF7D0    # s16 (sh/lh)
RAM_MENU_CURSOR = 0x800BF7DE      # s16 (sh/lh): Main Menu cursor (0..6)
RAM_PLAYERS = 0x800BF868          # Player[3], stride 0x1CC (+0x00 id, +0x02 lives, +0x04 hp, +0x44 active)
PLAYER_STRIDE = 0x01CC
RAM_TEXT_STR_PTR = 0x800BFE3C     # u32 (char*): dynamic string ptr for DrawParsedTextObj
RAM_SUBSTATE_INIT = 0x800BFE96    # s16 (sh/lh): 0=needs init, 1=initialized (used by Menu & High Scores)
RAM_HS_SCREEN_IDX = 0x800BFEB2    # u16 (sh/lhu): High Scores monster index (0=George, 1=Lizzie, 2=Ralph)
RAM_HIGH_SCORES = 0x8007D660      # 15 entries x 12 bytes (0xB4 B) = 3 monsters x Top 5
RAM_IDLE_TIMER = 0x800D661C       # s16 (sh/lh): 30s Attract Mode timeout counter
RAM_MENU_SUBFLAG = 0x800D6632     # s16 (sh/lh): zeroed in menu states
RAM_DAY_CURRENT = 0x800DB09E      # s16
RAM_CITY_USA_IDX = 0x800DB0A0     # s16
RAM_DAY_COPY = 0x800DB0A4         # s16
RAM_CITY_SUB_IDX = 0x800DB0A6     # s16
RAM_CITY_GRP_CNT = 0x800DB0A8     # s16
RAM_CITY_GROUP = 0x800DB0AA       # s16 (0..14)
RAM_SECRET_LOOP_FLG = 0x800DB0B2  # s16 (must be 0 on grp 14 launch)
RAM_SECRET_STAGE_IDX = 0x800DB0B4 # s16 (0..4 for grp 14 buildings/bg)
RAM_PVP_HIT_FLAG = 0x800DBB78     # u16 (sh): cleared to 0 by FUN_80057ee8 when no PvP hit
RAM_CPAK_STATE = 0x800DBD64       # s16 (sh/lh)
RAM_AUTO_SAVE = 0x800BF7D4        # s16 (sh/lh): 0=DISABLED, 1=ENABLED
RAM_CPAK_MSG_TIMER = 0x800DBD66   # s16 (sh/lh), 0xB4 = 180 frames
RAM_SAVE_BUF = 0x800DBD68         # 0x6B4 bytes (1,716 bytes)
SAVE_BUF_SIZE = 0x06B4
RAM_PAD_HELD = 0x800DC474         # u32: combined 1P-3P held buttons

# g_unleashed_opts (16 bytes @ 0x803F4000, persisted in SRAM +0x6BC..+0x6CB)
OPT_OFF_CITY = 0x00               # u16: 0..133 (0 = PEORIA)
OPT_OFF_DMG_FRIENDS = 0x02        # u8:  0 = OFF (default), 1 = ON (vanilla)
OPT_OFF_SHARE_LIVES = 0x03        # u8:  reserved / unused (0, kept for SRAM compatibility)
OPT_OFF_DIFFICULTY = 0x04         # u8:  reserved / unused (0, kept for SRAM compatibility)
OPT_OFF_LIVES_MOD = 0x05          # u8:  reserved / unused (0, kept for SRAM compatibility)
OPT_OFF_DAMAGE_MOD = 0x06         # u8:  DMG SCALING: 0=VANILLA, 1=PER CITY, 2=MILD, 3=OFF

# Verified UI colors, pad masks, message IDs, and SFX IDs
COLOR_UNSEL = 0x0053
COLOR_SEL = 0x0164

PAD_UP = 0x00100401
PAD_DOWN = 0x00200802
PAD_LEFT = 0x00401004
PAD_RIGHT = 0x00802008
PAD_CONFIRM = 0x11044110
PAD_BACK = 0x04010040

MSG_LOAD_FAILED = 0x07
MSG_DATA_LOADED = 0x0A
MSG_DATA_SAVED = 0x0B
MSG_NO_SAVED_GAME = 0x0C
MSG_TIMER_FRAMES = 0x00B4         # 180 frames (3 seconds @ 60fps)

SFX_CONFIRM = 0x54
SFX_ERROR = 0x56
SFX_CURSOR = 0x5B

CPAK_SAVE_SUCCESS = 0x03E8        # 1000 (verified in Spec 1 F10)

# Custom Menu States & Object IDs (Spec 2 + Spec 3 + Spec 6)
STATE_UNLEASHED_ENTER = 10
STATE_UNLEASHED_LOOP = 11
STATE_UNLEASHED_EXIT = 12
STATE_HS_ENTER = 13
STATE_HS_LOOP = 14
STATE_HS_EXIT = 15

OBJ_UNLEASHED_MAIN_UNSEL = 0x0416
OBJ_UNLEASHED_MAIN_SEL = 0x0417

# 6-row Unleashed Submenu Object IDs (contiguous 0x0420..0x0435)
UNLEASHED_NUM_ROWS = 6
OBJ_SUB_BASE = 0x0420
OBJ_SUB_END_EXCL = 0x0436         # kills 0x0420..0x0435 in Cave_UnleashedExit
OBJ_SUB_VAL_BASE = 0x0430         # value IDs: rows 0..2 = 0x0430..0x0432, row 4 = 0x0434

# Spec 4 Save/Load submenu SRAM + Auto-Save hint Object IDs
OBJ_SAVE_HINT_1 = 0x0438
OBJ_SAVE_HINT_2 = 0x0439
