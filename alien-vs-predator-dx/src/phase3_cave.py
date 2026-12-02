"""Phase 3 68000 expansion routines (Native Main-Menu DX Options + Lean In-Game Menu, v1.0).

Implements `specs/phase3-main-menu-and-release.md`:
  - Hook 18 ($0001FA50): Main Menu line spacing $4BEA8 = $14 (20 px for 5 items)
  - Hook 19 ($0001FDB2): Main Menu string list -> $00C04000 (adds 5th item "DX OPTIONS")
  - Hook 20 ($0001F4C8 -> $00C04200): Main Menu Down cursor limit (4 on Main Menu, 3 on Restore Game)
  - Hook 21 ($0001F19C -> $00C04240): Dispatch item 4 ($4BF60==0) -> dx_main_menu_options ($00C04300)
  - $00C04300: Full-screen 11-row native Main-Menu DX Options screen (all 10 toggles + SAVE AND EXIT)
  - $00C01E00: Lean 8-row contextual in-game DX Options Menu (*) (mid-run tweaks + cursor memory)
"""

from __future__ import annotations

import struct

from m68k_asm import M68kAsm
from phase1_cave import (
    AVP_CUR_WEAPNO,
    AVP_NEW_WEAPNO,
    AVP_NEW_WEAPS,
    DX_FLAGS_ADDR,
    DX_FLAGS_LO,
    DramHookSpec,
)
from phase2a_cave import (
    AVP_JOY_EDGE_B0,
    AVP_JOY_EDGE_B1,
    AVP_JOY_EDGE_B2,
    AVP_JOY_HELD_B3,
    AVP_MSG_INFO,
    AVP_NEW_MESSAGE,
    AVP_PLAYER_TYPE,
    AVP_VBCOUNT,
    DX_ACTIVE_SEED,
    DX_EE_FLAGS_ADDR,
    DX_EE_MAGIC_ADDR,
    DX_EE_MAGIC_VAL,
    DX_HUD_MSG_STRUCT,
    DX_MENU_DIRTY,
    DX_MENU_IDX,
    DX_MENU_OPEN,
    DX_SEED_STR_BUF,
    DX_STOCK_VBCOUNT,
    FN_AMP_UPDATE,
    FN_PLAYER_LOGIC,
    FN_POLL_JOY,
    FN_WRITE_EE,
    SLOT_MENU_STRINGS,
)
from phase2b_cave import DX_FLAGS_HI, SLOT_OPTIONS_V2
from phase2c_cave import (
    ALL_DRAM_HOOKS_V2C,
    GPU_WALL_END_COL,
    GPU_WALL_START_COL,
    GPU_ZBUF_START,
    REG_JAG_BG,
)

# Phase 3 / v1.1 Cave Slots
SLOT_PAUSE_LATCH_POLL = 0x00C01A00    # 0x401A00..0x401A5F (96 B)
SLOT_PAUSE_LATCH_CONSUME = 0x00C01A60 # 0x401A60..0x401AFF (160 B)
SLOT_MM_STRINGS = 0x00C04000          # 0x404000..0x40427F (640 B: 5-item main menu + 8 option rows)
SLOT_MM_DOWN_LIM = 0x00C04280         # 0x404280..0x4042BF (64 B)
SLOT_MM_DISPATCH = 0x00C042C0         # 0x4042C0..0x40433F (128 B)
SLOT_MM_OPTIONS = 0x00C04340          # 0x404340..0x404FFF (3,264 B)

# v1.1 Custom DRAM ($0004F01A..$0004F01B, zeroed at boot by dx_boot_init_v3)
DX_PAUSE_LATCH = 0x0004F01A           # u8: 1 when fresh Pause press latched during FlipScreen VBlank
DX_PAUSE_PREV = 0x0004F01B            # u8: previous Pause pressed state (1=held, 0=released)

# v1.1 Retail DRAM & Hardware addresses
AVP_JOY_EDGE = 0x0002EE60             # u32: active-LOW newly pressed P1 buttons
AVP_JOY_HELD_B0 = 0x0002EE68          # u8: top byte of AVP_JOY_HELD (bit 4 = u32 bit 28 = PAUSE)
AVP_AMMO_TABLE = 0x0002F214           # 4 x 16-byte weapon ammo structs: 0(a0)=cur, 2(a0)=max
AVP_FLIP_WAIT = 0x0002F53F            # u8: cleared by gameplay VBlank when AVP_VBCOUNT elapsed
REG_JOYSTICK = 0x00F14000             # u16 write: joypad matrix row select (#$81FE = Pause row)
REG_JOYBUTS = 0x00F14002              # u16 read: bit 0 = Pause (active-LOW)

# Retail Main Menu DRAM variables & routines
MM_OVERLAY_FB = 0x0004BE18          # u32: 320x280 overlay framebuffer ptr
MM_TEXT_PTR = 0x0004BE70            # u32: pointer to double-null-terminated string list for $1D462
MM_LINE_STEP = 0x0004BEA8           # u32: Y line spacing in pixels
MM_TEXT_X = 0x0004BEB0              # u32: X cursor
MM_TEXT_Y = 0x0004BEB4              # u32: Y cursor
MM_TEXT_COL = 0x0004BEC4            # u32: color/palette mode (0 = default)
MM_SEL_IDX = 0x0004BF54             # u32: selected Main Menu index (0..4)
MM_SUBMENU_FLAG = 0x0004BF5C        # u32: 0 = Main Menu, 1 = Restore Game submenu
MM_IDLE_TIMER = 0x0004BF60          # u32: idle frames (0 on button press, >=$320 on attract)
MM_CURSOR_STR = 0x0002B7CD          # "a*\0\0"

FN_MM_POLL_JOY = 0x0001C370         # returns active-HIGH P1 joypad in d7.l
FN_MM_CLEAR_FB = 0x0001C47E         # clears (a0) for d6 lines with d7
FN_MM_DRAW_TEXT = 0x0001D462        # draws $4BE70 onto $4BE18 at ($4BEB0, $4BEB4)
FN_MM_WAIT_VBL = 0x0001E15A         # waits 1 VBlank
FN_MM_REDRAW = 0x0001FD76           # redraws Main Menu & resets $4BF54 = 0
FN_MM_WAIT_REL = 0x0001FDFC         # waits for A/B/C release

PHASE3_DRAM_HOOKS: tuple[DramHookSpec, ...] = (
    DramHookSpec(
        label="hook_dram_mm_line_spacing",
        dram_addr=0x0001FA50,
        expected=bytes.fromhex("23FC000000190004BEA8"),
        replacement=bytes.fromhex("23FC000000140004BEA8"),
    ),
    DramHookSpec(
        label="hook_dram_mm_string_list",
        dram_addr=0x0001FDB2,
        expected=bytes.fromhex("23FC0002B7600004BE70"),
        replacement=bytes.fromhex("23FC00C040000004BE70"),
    ),
    DramHookSpec(
        label="hook_dram_mm_down_limit",
        dram_addr=0x0001F4C8,
        expected=bytes.fromhex("0CB9000000030004BF54"),
        replacement=bytes.fromhex("4EB900C042804E714E71"),
    ),
    DramHookSpec(
        label="hook_dram_mm_dispatch",
        dram_addr=0x0001F19C,
        expected=bytes.fromhex("0CB9000000040004BF54"),
        replacement=bytes.fromhex("4EB900C042C04E714E71"),
    ),
    DramHookSpec(
        label="hook_dram_pause_latch_poll",
        dram_addr=0x0000D400,
        expected=bytes.fromhex("4A390002F53F"),
        replacement=bytes.fromhex("4EB900C01A00"),
    ),
    DramHookSpec(
        label="hook_dram_pause_latch_consume",
        dram_addr=0x0000CA42,
        expected=bytes.fromhex("2A390002EE60"),
        replacement=bytes.fromhex("4EB900C01A60"),
    ),
)

ALL_DRAM_HOOKS_V3: tuple[DramHookSpec, ...] = ALL_DRAM_HOOKS_V2C + PHASE3_DRAM_HOOKS


def build_patch_table_v3() -> bytes:
    """Build DRAM patch table at $00C01B00 for all 23 DRAM hooks (512 B slot)."""
    table = bytearray()
    for hook in ALL_DRAM_HOOKS_V3:
        assert (len(hook.replacement) & 1) == 0
        words = len(hook.replacement) // 2
        table.extend(struct.pack(">IH", hook.dram_addr, words - 1))
        table.extend(hook.replacement)
    table.extend(struct.pack(">I", 0))
    if len(table) > 512:
        raise ValueError(f"Patch table ({len(table)} B) exceeds 512 B slot")
    return bytes(table)


def build_main_menu_strings_v3() -> tuple[bytes, dict[str, int]]:
    """Build Main Menu 5-item list ($C04000) + Main-Menu DX Options row strings (640 B slot)."""
    buf = bytearray()
    addrs: dict[str, int] = {}

    # 1. 5-item Main Menu list MUST sit at exact $00C04000 (double-null terminated)
    main_items = [
        b"a  SELECT CHARACTER\x00",
        b"a  RESTORE GAME\x00",
        b"a  HIGH SCORES\x00",
        b"a  CREDITS\x00",
        b"a  DX OPTIONS\x00",
        b"\x00",
    ]
    addrs["main_list"] = SLOT_MM_STRINGS
    for item in main_items:
        buf.extend(item)

    # 2. Individual double-null-terminated strings for 7-row Main-Menu DX Options (19-px spacing, no scrolling!)
    rows = {
        "rand_on": "a  RANDOMIZER  ON",
        "rand_off": "a  RANDOMIZER  OFF",
        "perm_on": "a  PERMADEATH  ON",
        "perm_off": "a  PERMADEATH  OFF",
        "inf_on": "a  INF AMMO    ON",
        "inf_off": "a  INF AMMO    OFF",
        "map_fix": "a  MAP MODE    FIX",
        "map_rot": "a  MAP MODE    ROT",
        "flr_on": "a  FLOOR CLR   ON",
        "flr_off": "a  FLOOR CLR   OFF",
        "cap_stock": "a  FRAME CAP   STOCK",
        "cap_10": "a  FRAME CAP   10 FPS",
        "cap_15": "a  FRAME CAP   15 FPS",
        "cap_uncap": "a  FRAME CAP   UNCAP",
        "exit": "a  SAVE AND EXIT",
    }
    for key, text in rows.items():
        if len(buf) & 1:
            buf.append(0)
        addrs[key] = SLOT_MM_STRINGS + len(buf)
        buf.extend(text.encode("ascii") + b"\x00\x00")

    if len(buf) > 640:
        raise ValueError(f"Main menu strings ({len(buf)} B) exceed 640 B slot")
    return bytes(buf), addrs


def assemble_dx_pause_latch_poll() -> bytes:
    """$00C01A00: Hook 24 ($0000D400) — 60 Hz race-free Pause edge latch inside FlipScreen."""
    a = M68kAsm(SLOT_PAUSE_LATCH_POLL)
    a.move_w_dn_to_sp(0)
    a.move_w_imm_abs_l(0x81FE, REG_JOYSTICK)    # select Pause/A/D-pad row
    a.move_w_abs_l_dn(REG_JOYBUTS, 0)           # bit 0 = Pause (active-LOW)
    a.btst_imm_dn(0, 0)
    a.bne_s("pause_rel")
    a.tst_b_abs_l(DX_PAUSE_PREV)
    a.bne_s("done")                             # already held -> don't re-latch
    a.move_b_imm_abs_l(1, DX_PAUSE_PREV)
    a.move_b_imm_abs_l(1, DX_PAUSE_LATCH)
    a.bra_s("done")
    a.label("pause_rel")
    a.clr_b_abs_l(DX_PAUSE_PREV)
    a.label("done")
    a.move_w_sp_to_dn(0)
    a.tst_b_abs_l(AVP_FLIP_WAIT)                # displaced $0000D400 (sets CCR Z for bne $D3FC)
    a.rts()
    return a.finish(96)


def assemble_dx_pause_latch_consume() -> bytes:
    """$00C01A60: Hook 25 ($0000CA42) — Feed latched 60 Hz Pause edge into PauseCheck safely."""
    a = M68kAsm(SLOT_PAUSE_LATCH_CONSUME)
    a.move_l_abs_l_dn(AVP_JOY_EDGE, 5)          # displaced $0000CA42
    a.tst_b_abs_l(DX_PAUSE_LATCH)
    a.beq_s("chk_entering")
    a.clr_b_abs_l(DX_PAUSE_LATCH)
    a.bclr_imm_dn(28, 5)                        # inject active-LOW Pause newly-pressed edge
    a.bclr_imm_abs_l(4, AVP_JOY_HELD_B0)        # mark Pause held in $2EE68 so Pause loop doesn't immediately unpause
    a.label("chk_entering")
    a.btst_imm_dn(28, 5)
    a.bne_s("done")
    # Entering Pause (via latch or retail $2EE60): set DX_PAUSE_PREV=1 so holding Pause across unpause won't re-pause
    a.move_b_imm_abs_l(1, DX_PAUSE_PREV)
    a.clr_b_abs_l(DX_PAUSE_LATCH)
    a.label("done")
    a.rts()
    return a.finish(160)


def assemble_dx_main_menu_down_lim() -> bytes:
    """$00C04280: Hook 20 ($01F4C8) — Allow index 4 on Main Menu ($4BF5C==0), 3 on Restore Game."""
    a = M68kAsm(SLOT_MM_DOWN_LIM)
    a.tst_l_abs_l(MM_SUBMENU_FLAG)
    a.bne_s("restore_sub")
    a.cmpi_l_abs_l(4, MM_SEL_IDX)               # Main Menu: 0..4 (DX OPTIONS = 4)
    a.rts()
    a.label("restore_sub")
    a.cmpi_l_abs_l(3, MM_SEL_IDX)               # Restore Game: 0..3
    a.rts()
    return a.finish(64)


def assemble_dx_main_menu_dispatch() -> bytes:
    """$00C042C0: Hook 21 ($01F19C) — Launch dx_main_menu_options when $4BF54==4 && $4BF60==0."""
    a = M68kAsm(SLOT_MM_DISPATCH)
    a.cmpi_l_abs_l(4, MM_SEL_IDX)
    a.bne_s("ret_ccr")
    a.tst_l_abs_l(MM_IDLE_TIMER)                # 0 = button press on DX OPTIONS; !=0 = attract timeout
    a.bne_s("ret_attract")
    a.jsr_abs_l(SLOT_MM_OPTIONS)
    a.move_l_imm_abs_l(0x14, MM_LINE_STEP)      # restore 20-px Main Menu spacing
    a.jsr_abs_l(FN_MM_REDRAW)                   # redraw 5-item Main Menu & reset $4BF54 = 0
    a.jsr_abs_l(FN_MM_WAIT_REL)                 # wait for button release
    a.label("ret_ccr")
    a.cmpi_l_abs_l(4, MM_SEL_IDX)               # Z=0 -> $01F1A6 bne.w $1f1ae (return to Main Menu loop)
    a.rts()
    a.label("ret_attract")
    a.cmpi_l_abs_l(4, MM_SEL_IDX)               # Z=1 -> fall through to $01F1AA attract mode
    a.rts()
    return a.finish(128)


def assemble_dx_main_menu_options(mm_addrs: dict[str, int]) -> bytes:
    """$00C04340: Clean 7-row native Main-Menu DX Options screen (Y=98..228, 19-px spacing, zero scrolling!).

    COMPACT VW lives in the in-game (*) DX Options menu only (OFF by default).
    Rows (0..6):
      0: RANDOMIZER (bit 9)
      1: PERMADEATH (bit 10)
      2: INF AMMO (bit 0)
      3: MAP MODE (bit 2)
      4: FLOOR CLR (bit 3)
      5: FRAME CAP (bits 11-12: STOCK / 10 FPS / 15 FPS / UNCAP)
      6: SAVE AND EXIT
    """
    NUM_ROWS = 7
    START_Y = 98
    STEP_Y = 19
    TEXT_X = 36

    a = M68kAsm(SLOT_MM_OPTIONS)
    a.movem_l_to_sp([0, 1, 2, 3, 4, 5, 6, 7], [0, 1, 2])
    a.moveq(0, 4)                               # d4.w = cursor index (0..6)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.jsr_abs_l(FN_MM_WAIT_REL)                 # wait for A/B/C release before entering

    # --- Redraw all 7 rows cleanly inside Y=98..228 on $4BE18 ---
    a.label("redraw")
    a.movea_l_abs_l_an(MM_OVERLAY_FB, 0)
    a.move_l_imm_dn(0x118, 6)
    a.moveq(0, 7)
    a.jsr_abs_l(FN_MM_CLEAR_FB)                 # clear overlay framebuffer
    a.move_l_imm_abs_l(0, MM_TEXT_COL)
    a.move_l_imm_abs_l(STEP_Y, MM_LINE_STEP)
    a.move_l_imm_abs_l(TEXT_X, MM_TEXT_X)
    a.move_l_imm_abs_l(START_Y, MM_TEXT_Y)

    def _draw_bool(bit: int, baddr: int, on_k: str, off_k: str, lbl: str) -> None:
        a.move_l_imm_abs_l(mm_addrs[off_k], MM_TEXT_PTR)
        a.btst_imm_abs_l(bit, baddr)
        a.beq_s(lbl)
        a.move_l_imm_abs_l(mm_addrs[on_k], MM_TEXT_PTR)
        a.label(lbl)
        a.move_w_dn_to_sp(4)
        a.jsr_abs_l(FN_MM_DRAW_TEXT)
        a.move_w_sp_to_dn(4)
        a.addi_l_abs_l(STEP_Y, MM_TEXT_Y)

    _draw_bool(1, DX_FLAGS_HI, "rand_on", "rand_off", "d0")
    _draw_bool(2, DX_FLAGS_HI, "perm_on", "perm_off", "d1")
    _draw_bool(0, DX_FLAGS_LO, "inf_on", "inf_off", "d2")
    _draw_bool(2, DX_FLAGS_LO, "map_fix", "map_rot", "d3")
    _draw_bool(3, DX_FLAGS_LO, "flr_on", "flr_off", "d4")

    # Row 5: FRAME CAP (bits 11-12)
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.move_l_imm_abs_l(mm_addrs["cap_stock"], MM_TEXT_PTR)
    a.tst_w_dn(0)
    a.beq_s("d5_go")
    a.move_l_imm_abs_l(mm_addrs["cap_10"], MM_TEXT_PTR)
    a.cmpi_w_dn(1, 0)
    a.beq_s("d5_go")
    a.move_l_imm_abs_l(mm_addrs["cap_15"], MM_TEXT_PTR)
    a.cmpi_w_dn(2, 0)
    a.beq_s("d5_go")
    a.move_l_imm_abs_l(mm_addrs["cap_uncap"], MM_TEXT_PTR)
    a.label("d5_go")
    a.move_w_dn_to_sp(4)
    a.jsr_abs_l(FN_MM_DRAW_TEXT)
    a.move_w_sp_to_dn(4)
    a.addi_l_abs_l(STEP_Y, MM_TEXT_Y)

    # Row 6: SAVE AND EXIT
    a.move_l_imm_abs_l(mm_addrs["exit"], MM_TEXT_PTR)
    a.move_w_dn_to_sp(4)
    a.jsr_abs_l(FN_MM_DRAW_TEXT)
    a.move_w_sp_to_dn(4)

    # Draw cursor "a*" at (TEXT_X, START_Y + d4 * STEP_Y)
    a.moveq(0, 0)
    a.move_w_dn_dn(4, 0)
    a.mulu_w_imm_dn(STEP_Y, 0)
    a.addi_l_dn(START_Y, 0)
    a.move_l_dn_abs_l(0, MM_TEXT_Y)
    a.move_l_imm_abs_l(TEXT_X, MM_TEXT_X)
    a.move_l_imm_abs_l(MM_CURSOR_STR, MM_TEXT_PTR)
    a.move_w_dn_to_sp(4)
    a.jsr_abs_l(FN_MM_DRAW_TEXT)
    a.move_w_sp_to_dn(4)

    # --- Wait for any button release before accepting next input ---
    a.label("wait_rel")
    a.jsr_abs_l(FN_MM_WAIT_VBL)
    a.jsr_abs_l(FN_MM_POLL_JOY)
    a.tst_l_dn(7)
    a.bne_s("wait_rel")

    # --- Poll for input (d7.l = active-HIGH bits) ---
    a.label("input_loop")
    a.jsr_abs_l(FN_MM_WAIT_VBL)
    a.jsr_abs_l(FN_MM_POLL_JOY)
    a.tst_l_dn(7)
    a.beq_s("input_loop")

    # Quick exit on '*' (bit 16) or Option (bit 9)
    a.btst_imm_dn(16, 7)
    a.bne_w("exit_menu")
    a.btst_imm_dn(9, 7)
    a.bne_w("exit_menu")

    # Up (bit 20)
    a.btst_imm_dn(20, 7)
    a.beq_s("chk_dn")
    a.subq_w_dn(1, 4)
    a.bpl_w("redraw")
    a.moveq(NUM_ROWS - 1, 4)
    a.bra_w("redraw")

    # Down (bit 21)
    a.label("chk_dn")
    a.btst_imm_dn(21, 7)
    a.beq_s("chk_act")
    a.addq_w_dn(1, 4)
    a.cmpi_w_dn(NUM_ROWS, 4)
    a.blt_w("redraw")
    a.moveq(0, 4)
    a.bra_w("redraw")

    # Left (22), Right (23), A (29), B (25), C (13) -> toggle or exit
    a.label("chk_act")
    a.move_l_dn_dn(7, 6)
    a.andi_l_dn(0x22C02000, 6)                  # bits 29, 25, 23, 22, 13
    a.beq_s("input_loop")

    # Row 6 = SAVE AND EXIT
    a.cmpi_w_dn(6, 4)
    a.beq_w("exit_menu")

    toggles = (
        (0, 1, DX_FLAGS_HI, "mt1"),             # RANDOMIZER
        (1, 2, DX_FLAGS_HI, "mt2"),             # PERMADEATH
        (2, 0, DX_FLAGS_LO, "mt3"),             # INF AMMO (bit 0)
        (3, 2, DX_FLAGS_LO, "mt4"),             # MAP MODE
        (4, 3, DX_FLAGS_LO, "mt5"),             # FLOOR CLR
    )
    for ridx, bit, baddr, nxt in toggles:
        if ridx == 0:
            a.tst_w_dn(4)
        else:
            a.cmpi_w_dn(ridx, 4)
        a.bne_s(nxt)
        a.bchg_imm_abs_l(bit, baddr)
        a.bra_w("set_dirty")
        a.label(nxt)

    # Row 5: FRAME CAP (bits 11-12)
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.move_w_dn_dn(0, 1)
    a.lsr_w_imm_dn(8, 1)
    a.lsr_w_imm_dn(3, 1)
    a.addq_w_dn(1, 1)
    a.andi_w_dn(3, 1)
    a.lsl_w_imm_dn(8, 1)
    a.lsl_w_imm_dn(3, 1)
    a.andi_w_dn(0xE7FF, 0)
    a.or_w_dn_dn(1, 0)
    a.move_w_dn_abs_l(0, DX_FLAGS_ADDR)

    a.label("set_dirty")
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)
    a.bra_w("redraw")

    # --- Save EEPROM if dirty & return to Main Menu ---
    a.label("exit_menu")
    a.tst_b_abs_l(DX_MENU_DIRTY)
    a.beq_s("no_ee")
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.move_w_imm_abs_l(DX_EE_MAGIC_VAL, DX_EE_MAGIC_ADDR)
    a.move_w_abs_l_abs_l(DX_FLAGS_ADDR, DX_EE_FLAGS_ADDR)
    a.jsr_abs_l(FN_WRITE_EE)
    a.label("no_ee")
    a.movem_l_from_sp([0, 1, 2, 3, 4, 5, 6, 7], [0, 1, 2])
    a.rts()
    return a.finish(3264)


def build_ingame_strings_v3() -> tuple[bytes, dict[str, int]]:
    """Build ultra-lean 4-row in-game DX Options strings at $00C00900 (512 B slot)."""
    entries = {
        "title": "DX OPTIONS",
        "help": "UD SEL LR TOG",
        "map_fix": "MAP MODE: FIX",
        "map_rot": "MAP MODE: ROT",
        "cap_stock": "CAP: STOCK",
        "cap_10": "CAP: 10 FPS",
        "cap_15": "CAP: 15 FPS",
        "cap_uncap": "CAP: UNCAP",
        "cmp_on": "COMPACT VW: ON",
        "cmp_off": "COMPACT VW:OFF",
        "hex_digits": "0123456789ABCDEF",
    }
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:# ")
    buf = bytearray()
    addrs: dict[str, int] = {}
    for key, text in entries.items():
        if key != "hex_digits":
            assert len(text) <= 14, f"HUD string too long ({len(text)}): {text}"
        assert set(text) <= allowed, f"Unsupported HUD font char in: {text!r}"
        if len(buf) & 1:
            buf.append(0)
        addrs[key] = SLOT_MENU_STRINGS + len(buf)
        if key == "hex_digits":
            buf.extend(text.encode("ascii"))
        else:
            buf.append(len(text))
            buf.extend(text.encode("ascii"))
    if len(buf) > 512:
        raise ValueError(f"Menu strings ({len(buf)} B) exceed 512 B slot")
    return bytes(buf), addrs


def assemble_dx_options_menu_v3(str_addrs: dict[str, int]) -> bytes:
    """$00C01E00: Ultra-lean 4-row in-game DX Options Menu (*) + live PERF_FRAME_CAP / COMPACT_VIEW.

    Core QoL (1BTN CYCLE, ACID NERF, DX HONOR, ALIEN MAP) are always enabled ($01E0).
    In-game rows (0..3, identical across Marine/Alien/Predator):
      0: MAP MODE: FIX/ROT
      1: CAP
      2: COMPACT VW
      3: SEED (read-only)
    """
    NUM_ROWS = 4
    a = M68kAsm(SLOT_OPTIONS_V2)
    a.movem_l_to_sp([0, 1, 2, 3, 4], [0, 1, 2])

    # 1. Live PERF_FRAME_CAP (bits 11-12 -> AVP_VBCOUNT $0002EEA0: 60Hz/N NTSC, 50Hz/N PAL)
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.bne_s("cap_not_stock")
    a.move_w_abs_l_abs_l(DX_STOCK_VBCOUNT, AVP_VBCOUNT)
    a.bra_s("perf_gpu")
    a.label("cap_not_stock")
    a.cmpi_w_dn(1, 0)
    a.bne_s("cap_not_10")
    a.move_w_imm_abs_l(6, AVP_VBCOUNT)          # 10 FPS NTSC / 8.3 FPS PAL
    a.bra_s("perf_gpu")
    a.label("cap_not_10")
    a.cmpi_w_dn(2, 0)
    a.bne_s("cap_uncap")
    a.move_w_imm_abs_l(4, AVP_VBCOUNT)          # 15 FPS NTSC / 12.5 FPS PAL
    a.bra_s("perf_gpu")
    a.label("cap_uncap")
    a.move_w_imm_abs_l(2, AVP_VBCOUNT)          # 30 FPS NTSC / 25 FPS PAL (uncapped)

    # 2. Live 3D GPU performance patch: PERF_COMPACT_VIEW (bit 14 -> $4F000 bit 6)
    a.label("perf_gpu")
    a.btst_imm_abs_l(6, DX_FLAGS_HI)
    a.beq_s("vw_full")
    a.move_w_imm_abs_l(0x40FC, GPU_ZBUF_START)
    a.move_w_imm_abs_l(0x8FEE, GPU_WALL_START_COL)
    a.move_w_imm_abs_l(0x0121, GPU_WALL_END_COL)
    a.move_w_imm_abs_l(0x8800, REG_JAG_BG)
    a.bra_s("chk_inf_ammo")
    a.label("vw_full")
    a.move_w_imm_abs_l(0x4004, GPU_ZBUF_START)
    a.move_w_imm_abs_l(0x8C0E, GPU_WALL_START_COL)
    a.move_w_imm_abs_l(0x0140, GPU_WALL_END_COL)
    a.move_w_imm_abs_l(0, REG_JAG_BG)           # write-only BG=$0000 without 68k clr.w dummy read

    # 2b. Live INF AMMO (bit 0 -> DX_FLAGS_LO bit 0): all 4 weapons + infinite ammo (Marine & Predator)
    a.label("chk_inf_ammo")
    a.btst_imm_abs_l(0, DX_FLAGS_LO)
    a.beq_s("cap_done")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)          # skip Alien (4)
    a.beq_s("cap_done")
    a.ori_b_imm_abs_l(0x1E, AVP_NEW_WEAPS)      # unlock weapons 1..4 while preserving Predator bits 5..6
    a.tst_w_abs_l(AVP_CUR_WEAPNO)
    a.bne_s("refill_ammo")
    a.tst_w_abs_l(AVP_NEW_WEAPNO)
    a.bne_s("refill_ammo")
    a.move_w_imm_abs_l(1, AVP_NEW_WEAPNO)       # auto-equip Shotgun on frame 1 if Marine starts unarmed
    a.label("refill_ammo")
    a.lea_abs_l(AVP_AMMO_TABLE, 0)              # 4 x 16-byte weapon ammo structs ($2F214..$2F253)
    a.moveq(3, 1)
    a.label("ammo_loop")
    a.move_w_disp_an_dn(2, 0, 2)                # d2.w = max ammo
    a.move_w_dn_an(2, 0)                        # current ammo = max ammo
    a.adda_w_imm_an(16, 0)
    a.dbra(1, "ammo_loop")

    # 3. Check menu state; poll joypad while menu is open
    a.label("cap_done")
    a.tst_b_abs_l(DX_MENU_OPEN)
    a.beq_s("chk_star_open")
    a.jsr_abs_l(FN_POLL_JOY)

    a.label("chk_star_open")
    a.btst_imm_abs_l(0, AVP_JOY_EDGE_B1)        # '*' newly pressed
    a.bne_s("no_star")
    a.btst_imm_abs_l(0, AVP_JOY_HELD_B3)        # '#' held? -> let soft-reset pass through
    a.beq_s("no_star")
    a.bset_imm_abs_l(0, AVP_JOY_EDGE_B1)

    a.tst_b_abs_l(DX_MENU_OPEN)
    a.bne_s("close_menu")
    a.move_b_imm_abs_l(1, DX_MENU_OPEN)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    # Remember last DX_MENU_IDX; clamp to 0 only if >= NUM_ROWS
    a.cmpi_b_abs_l(NUM_ROWS, DX_MENU_IDX)
    a.bcs_s("keep_idx")
    a.clr_b_abs_l(DX_MENU_IDX)
    a.label("keep_idx")
    a.bra_w("render_menu")

    a.label("close_menu")
    a.clr_b_abs_l(DX_MENU_OPEN)
    a.clr_l_abs_l(AVP_NEW_MESSAGE)
    a.clr_l_abs_l(AVP_MSG_INFO)
    a.tst_b_abs_l(DX_MENU_DIRTY)
    a.beq_s("close_no_ee")
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.move_w_imm_abs_l(DX_EE_MAGIC_VAL, DX_EE_MAGIC_ADDR)
    a.move_w_abs_l_abs_l(DX_FLAGS_ADDR, DX_EE_FLAGS_ADDR)
    a.jsr_abs_l(FN_WRITE_EE)
    a.label("close_no_ee")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.rts()

    a.label("no_star")
    a.tst_b_abs_l(DX_MENU_OPEN)
    a.bne_s("menu_nav")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.jsr_abs_l(FN_PLAYER_LOGIC)
    a.jsr_abs_l(FN_AMP_UPDATE)
    a.rts()

    # 4. Menu navigation (0..3)
    a.label("menu_nav")
    a.moveq(0, 4)
    a.move_b_abs_l_dn(DX_MENU_IDX, 4)

    a.btst_imm_abs_l(4, AVP_JOY_EDGE_B1)        # Up
    a.bne_s("chk_down")
    a.subq_w_dn(1, 4)
    a.bpl_s("up_ok")
    a.moveq(NUM_ROWS - 1, 4)
    a.label("up_ok")
    a.move_b_dn_abs_l(4, DX_MENU_IDX)
    a.bra_w("render_menu")

    a.label("chk_down")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B1)        # Down
    a.bne_s("chk_toggle")
    a.addq_w_dn(1, 4)
    a.cmpi_w_dn(NUM_ROWS, 4)
    a.blt_s("dn_ok")
    a.moveq(0, 4)
    a.label("dn_ok")
    a.move_b_dn_abs_l(4, DX_MENU_IDX)
    a.bra_w("render_menu")

    a.label("chk_toggle")
    a.btst_imm_abs_l(1, AVP_JOY_EDGE_B0)        # B
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B2)        # C
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(6, AVP_JOY_EDGE_B1)        # Left
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(7, AVP_JOY_EDGE_B1)        # Right
    a.bne_w("render_menu")

    a.label("do_toggle")
    # Row 0: MAP MODE (bit 2 -> $4F001 bit 2)
    a.tst_w_dn(4)
    a.bne_s("t1")
    a.bchg_imm_abs_l(2, DX_FLAGS_LO)
    a.bra_s("mark_dirty")

    # Row 1: CAP (bits 11-12)
    a.label("t1")
    a.cmpi_w_dn(1, 4)
    a.bne_s("t2")
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.move_w_dn_dn(0, 1)
    a.lsr_w_imm_dn(8, 1)
    a.lsr_w_imm_dn(3, 1)
    a.addq_w_dn(1, 1)
    a.andi_w_dn(3, 1)
    a.lsl_w_imm_dn(8, 1)
    a.lsl_w_imm_dn(3, 1)
    a.andi_w_dn(0xE7FF, 0)
    a.or_w_dn_dn(1, 0)
    a.move_w_dn_abs_l(0, DX_FLAGS_ADDR)
    a.bra_s("mark_dirty")

    # Row 2: COMPACT VW (bit 14 -> $4F000 bit 6)
    a.label("t2")
    a.cmpi_w_dn(2, 4)
    a.bne_s("render_menu")                      # Row 3 (SEED) read-only
    a.bchg_imm_abs_l(6, DX_FLAGS_HI)

    a.label("mark_dirty")
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)

    # 5. Render selected row
    a.label("render_menu")
    a.moveq(0, 4)
    a.move_b_abs_l_dn(DX_MENU_IDX, 4)

    def _emit_bool_row(row_idx: int, bit: int, byte_addr: int, on_key: str, off_key: str, next_lbl: str) -> None:
        a.cmpi_w_dn(row_idx, 4)
        a.bne_s(next_lbl)
        a.move_l_imm_dn(str_addrs[off_key], 2)
        a.btst_imm_abs_l(bit, byte_addr)
        a.beq_w("write_msg")
        a.move_l_imm_dn(str_addrs[on_key], 2)
        a.bra_w("write_msg")
        a.label(next_lbl)

    _emit_bool_row(0, 2, DX_FLAGS_LO, "map_fix", "map_rot", "r1")

    # Row 1: CAP
    a.cmpi_w_dn(1, 4)
    a.bne_s("r2")
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.move_l_imm_dn(str_addrs["cap_stock"], 2)
    a.tst_w_dn(0)
    a.beq_w("write_msg")
    a.move_l_imm_dn(str_addrs["cap_10"], 2)
    a.cmpi_w_dn(1, 0)
    a.beq_w("write_msg")
    a.move_l_imm_dn(str_addrs["cap_15"], 2)
    a.cmpi_w_dn(2, 0)
    a.beq_w("write_msg")
    a.move_l_imm_dn(str_addrs["cap_uncap"], 2)
    a.bra_w("write_msg")

    a.label("r2")
    _emit_bool_row(2, 6, DX_FLAGS_HI, "cmp_on", "cmp_off", "r3")

    # Row 3: SEED: XXXX
    a.lea_abs_l(DX_SEED_STR_BUF, 0)
    a.move_b_imm_an_post(10, 0)
    for ch in b"SEED: ":
        a.move_b_imm_an_post(ch, 0)
    a.move_w_abs_l_dn(DX_ACTIVE_SEED, 1)
    a.lea_abs_l(str_addrs["hex_digits"], 1)
    a.moveq(3, 3)
    a.label("hex_loop")
    a.rol_w_imm_dn(4, 1)
    a.move_w_dn_dn(1, 2)
    a.andi_w_dn(0x0F, 2)
    a.move_b_an_idx_dn(1, 2, 2)
    a.move_b_dn_an_post(2, 0)
    a.dbra(3, "hex_loop")
    a.move_l_imm_dn(DX_SEED_STR_BUF, 2)

    a.label("write_msg")
    a.lea_abs_l(DX_HUD_MSG_STRUCT, 0)
    a.move_l_imm_an_post(0x00FF00FF, 0)
    a.move_l_imm_an_post(str_addrs["title"], 0)
    a.move_l_dn_an_post(2, 0)
    a.move_l_imm_an_post(str_addrs["help"], 0)
    a.move_l_imm_an_post(0x00FF0005, 0)
    a.move_l_imm_an_post(0x00000000, 0)
    a.move_l_imm_abs_l(DX_HUD_MSG_STRUCT, AVP_NEW_MESSAGE)

    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.rts()
    return a.finish(2560)
