"""Phase 2 Milestone 2B (Revised) 68000 expansion routines.

Implements `specs/phase2b-navigation.md`:
  - Relocated DRAM patch table at $00C00B80 (15 DRAM hooks)
  - Hook 11 ($0134F8 -> $00C00C80): dx_alien_keep_map (same-sublevel cocoon respawn)
  - Hook 12A/12B/12C ($00F262/$00F286/$00F2EE -> $00C00CE0..$00C00DDF): 3D floor CRY tinting
  - Hook 13 ($013536 -> $00C00DE0): dx_automap_hook (built-in automap Fixed North-Up + floor CRY wall color)
  - Relocated 8-row contextual DX Options Menu ($00C01E00..$00C027FF)
"""

from __future__ import annotations

import struct

from m68k_asm import M68kAsm
from phase1_cave import (
    DX_FLAGS_ADDR,
    DX_FLAGS_LO,
    PHASE1_DEFAULT_FLAGS,
    PHASE1_DRAM_HOOKS,
    SLOT_BOOT_INIT,
    SLOT_CRY_LUTS,
    DramHookSpec,
)
from phase2a_cave import (
    AVP_CUR_LEVEL,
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
    PHASE2A_DRAM_HOOKS,
    SLOT_MENU_STRINGS,
)

# Phase 2B Cave Slots (patch table relocated to $00C01B00 for 512 B capacity)
SLOT_PATCH_TABLE = 0x00C01B00       # 0x401B00..0x401CFF (512 B)
SLOT_ALIEN_KEEP_MAP = 0x00C00C80    # 0x400C80..0x400CDF (96 B)
SLOT_FLOOR_TINT_12A = 0x00C00CE0    # 0x400CE0..0x400D1F (64 B)
SLOT_FLOOR_TINT_12B = 0x00C00D20    # 0x400D20..0x400D3F (32 B)
SLOT_FLOOR_TINT_12C = 0x00C00D40    # 0x400D40..0x400D5F (32 B)
SLOT_FLOOR_TINT_FN = 0x00C00D60     # 0x400D60..0x400DDF (128 B)
SLOT_AUTOMAP_HOOK = 0x00C00DE0      # 0x400DE0..0x400EDF (256 B)
SLOT_TITLE_LOGO = 0x00C00EE0        # 0x400EE0..0x400F7F (160 B)
SLOT_OPTIONS_V2 = 0x00C01E00        # 0x401E00..0x4027FF (2,560 B)
SLOT_TITLE_LOGO_DATA = 0x00C02800   # 0x402800..0x403CFF (5,376 B = 48x56 Jaguar R5B5G6)

TITLE_LOGO_W = 48
TITLE_LOGO_H = 56
TITLE_LOGO_X = 244
TITLE_LOGO_Y = 52

# Phase 2B Custom DRAM ($0004F00C..$0004F010)
DX_FLAGS_HI = 0x0004F000            # high byte of u16 dx_flags (bit 0 = bit 8 OPT_ALIEN_KEEP_MAP)
DX_SPAWN_TRIES = 0x0004F00C         # u16: safe-spawn retry counter (cleared in RAND_SET)
DX_MAP_LEVEL = 0x0004F00E           # u16: sublevel ID of retained Alien automap
DX_PANELS_TINTED = 0x0004F010       # u8: 1 once wall panels are tinted (forces cache bypass on reload)

# Retail DRAM addresses
AVP_VIEW_FB = 0x0002F1A8            # u32: current framebuffer ptr for GPU automap
AVP_VIEW_SIN = 0x0002F1AC           # s32: sin(AVP_CENTER_ANGLE) (1.15 fixed point)
AVP_VIEW_COS = 0x0002F1B0           # s32: cos(AVP_CENTER_ANGLE) (1.15 fixed point)
AVP_MAP_PTR = 0x0002F550            # u32: automap buffer ptr for GPU automap
AVP_COCOON_RESPAWN = 0x000310CC     # u16: non-zero ($FFFF) during Alien cocoon respawn
AVP_AUTOMAP_COLOR = 0x000310D6      # u32: retail automap wall color (CRY pair)

# Retail functions
FN_DECOMPRESS = 0x0000BD44

# Sublevel CRY wall colors (matching SUBLEVEL_DELTAS in build_patch.py)
CRY_WALL_SUBLEVELS: tuple[int, ...] = (
    0x88B0,  # Sublevel 1: Steel Gray (Vanilla)
    0x4AC0,  # Sublevel 2: Cold Industrial Blue
    0x56C0,  # Sublevel 3: Bio-Lab Green
    0xB6C0,  # Sublevel 4: Reactor Amber / Rust
    0xD9C0,  # Sublevel 5: Deep Hive Crimson
    0x38C0,  # Airducts:   Damp Teal / Cyan
)

PHASE2B_DRAM_HOOKS: tuple[DramHookSpec, ...] = (
    DramHookSpec(
        label="hook_dram_alien_keep_map",
        dram_addr=0x000134F8,
        expected=bytes.fromhex("227C000310E0"),
        replacement=bytes.fromhex("4EF900C00C80"),
    ),
    DramHookSpec(
        label="hook_dram_floor_tint_12a",
        dram_addr=0x0000F262,
        expected=bytes.fromhex("B03C00806704B0116722"),
        replacement=bytes.fromhex("4EF900C00CE04E714E71"),
    ),
    DramHookSpec(
        label="hook_dram_floor_tint_12b",
        dram_addr=0x0000F286,
        expected=bytes.fromhex("3F006100CABA301F"),
        replacement=bytes.fromhex("4EB900C00D204E71"),
    ),
    DramHookSpec(
        label="hook_dram_floor_tint_12c",
        dram_addr=0x0000F2EE,
        expected=bytes.fromhex("2F086100CA52205F"),
        replacement=bytes.fromhex("4EB900C00D404E71"),
    ),
    DramHookSpec(
        label="hook_dram_automap_fixed",
        dram_addr=0x00013536,
        expected=bytes.fromhex("21F90002F1AC7F84"),
        replacement=bytes.fromhex("4EB900C00DE06008"),
    ),
    DramHookSpec(
        label="hook_dram_title_dx_logo",
        dram_addr=0x0001FBF0,
        expected=bytes.fromhex("4EB90001FD0A"),
        replacement=bytes.fromhex("4EB900C00EE0"),
    ),
)

# Replace Hook 9 target ($C00500 -> $C01E00) when assembling the full 15-hook table
ALL_DRAM_HOOKS_V2B: tuple[DramHookSpec, ...] = (
    PHASE1_DRAM_HOOKS
    + tuple(
        (
            DramHookSpec(
                label=h.label,
                dram_addr=h.dram_addr,
                expected=h.expected,
                replacement=bytes.fromhex("4EB900C01E004E714E714E71"),
            )
            if h.label == "hook_dram_dx_options_menu"
            else h
        )
        for h in PHASE2A_DRAM_HOOKS
    )
    + PHASE2B_DRAM_HOOKS
)


def build_patch_table_v2b() -> bytes:
    """Build DRAM patch table at $00C00B80 for all 15 DRAM hooks."""
    table = bytearray()
    for hook in ALL_DRAM_HOOKS_V2B:
        assert (len(hook.replacement) & 1) == 0
        words = len(hook.replacement) // 2
        table.extend(struct.pack(">IH", hook.dram_addr, words - 1))
        table.extend(hook.replacement)
    table.extend(struct.pack(">I", 0))
    if len(table) > 256:
        raise ValueError(f"Patch table ({len(table)} B) exceeds 256 B slot")
    return bytes(table)


def assemble_dx_boot_init_v3() -> bytes:
    """$00C00000: Clear DX RAM ($04F000..$04F01F), apply patch table at $C00B80, jump to $8000."""
    a = M68kAsm(SLOT_BOOT_INIT)
    a.lea_abs_l(DX_FLAGS_ADDR, 0)
    a.moveq(15, 0)
    a.label("clr_ram")
    a.clr_w_an_post(0)
    a.dbra(0, "clr_ram")
    a.move_w_imm_abs_l(PHASE1_DEFAULT_FLAGS, DX_FLAGS_ADDR)

    a.lea_abs_l(SLOT_PATCH_TABLE, 0)
    a.label("next_hook")
    a.move_l_an_post_an(0, 1)
    a.tst_l_an(1)
    a.beq_s("boot_game")
    a.move_w_an_post_dn(0, 0)
    a.label("copy_words")
    a.move_w_an_post_an_post(0, 1)
    a.dbra(0, "copy_words")
    a.bra_s("next_hook")

    a.label("boot_game")
    a.jmp_abs_l(0x00008000)
    return a.finish(256)


def assemble_dx_alien_keep_map() -> bytes:
    """$00C00C80: Hook 11 — Retain Alien automap on same-sublevel cocoon respawn.

    Note: Retail $00C184 clears $000310CC right before calling $00C470 -> ResetMap,
    so we detect same-sublevel cocoon respawn via (AVP_CUR_LEVEL != 0 && == DX_MAP_LEVEL)
    while DX_MAP_LEVEL is cleared on New Game / Load Game / soft reset.
    """
    a = M68kAsm(SLOT_ALIEN_KEEP_MAP)
    a.btst_imm_abs_l(0, DX_FLAGS_HI)            # bit 8 = OPT_ALIEN_KEEP_MAP
    a.beq_s("do_reset")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)          # Alien?
    a.bne_s("do_reset")
    a.move_w_dn_to_sp(0)
    a.move_w_abs_l_dn(AVP_CUR_LEVEL, 0)
    a.beq_s("pop_and_reset")                    # level 0 -> always reset
    a.cmp_w_abs_l_dn(DX_MAP_LEVEL, 0)           # same sublevel as current explored map?
    a.bne_s("pop_and_reset")                    # branch BEFORE pop (move.w sets CCR!)
    a.move_w_sp_to_dn(0)
    a.rts()                                     # same sublevel cocoon respawn -> skip ResetMap!

    a.label("pop_and_reset")
    a.move_w_sp_to_dn(0)
    a.label("do_reset")
    a.move_w_abs_l_abs_l(AVP_CUR_LEVEL, DX_MAP_LEVEL)
    a.movea_l_imm_an(0x000310E0, 1)             # displaced instruction
    a.jmp_abs_l(0x000134FE)
    return a.finish(96)


def assemble_dx_floor_tint_12a() -> bytes:
    """$00C00CE0: Hook 12A — Bypass wall panel cache when OPT_FLOOR_COLORS ON or previously tinted."""
    a = M68kAsm(SLOT_FLOOR_TINT_12A)
    a.btst_imm_abs_l(3, DX_FLAGS_LO)            # OPT_FLOOR_COLORS?
    a.beq_s("chk_was_tinted")
    a.move_b_imm_abs_l(1, DX_PANELS_TINTED)
    a.jmp_abs_l(0x0000F26C)                     # force fresh panel reload + tint

    a.label("chk_was_tinted")
    a.tst_b_abs_l(DX_PANELS_TINTED)
    a.beq_s("vanilla_cache")
    a.jmp_abs_l(0x0000F26C)                     # force clean reload from ROM

    a.label("vanilla_cache")
    a.cmpi_b_dn(0x80, 0)
    a.beq_s("do_load")
    a.cmp_b_an_dn(1, 0)
    a.beq_s("skip_load")
    a.label("do_load")
    a.jmp_abs_l(0x0000F26C)
    a.label("skip_load")
    a.jmp_abs_l(0x0000F28E)
    return a.finish(64)


def assemble_dx_floor_tint_12b() -> bytes:
    """$00C00D20: Hook 12B — Decompress plain wall panel into (a1), then CRY-tint."""
    a = M68kAsm(SLOT_FLOOR_TINT_12B)
    a.move_w_dn_to_sp(0)
    a.move_l_an_to_sp(1)
    a.jsr_abs_l(FN_DECOMPRESS)
    a.move_l_sp_to_an(1)
    a.jsr_abs_l(SLOT_FLOOR_TINT_FN)
    a.move_w_sp_to_dn(0)
    a.rts()
    return a.finish(32)


def assemble_dx_floor_tint_12c() -> bytes:
    """$00C00D40: Hook 12C — Decompress composite wall panel into (a1), then CRY-tint."""
    a = M68kAsm(SLOT_FLOOR_TINT_12C)
    a.move_l_an_to_sp(0)
    a.move_l_an_to_sp(1)
    a.jsr_abs_l(FN_DECOMPRESS)
    a.move_l_sp_to_an(1)
    a.jsr_abs_l(SLOT_FLOOR_TINT_FN)
    a.move_l_sp_to_an(0)
    a.rts()
    return a.finish(32)


def assemble_dx_tint_wall_panel() -> bytes:
    """$00C00D60: Remap high CR byte of 16,384 non-zero CRY pixels in (a1) via sublevel LUT."""
    a = M68kAsm(SLOT_FLOOR_TINT_FN)
    a.movem_l_to_sp([0, 1, 2], [0, 2])
    a.btst_imm_abs_l(3, DX_FLAGS_LO)            # OPT_FLOOR_COLORS?
    a.beq_s("done")
    a.move_w_abs_l_dn(AVP_CUR_LEVEL, 0)
    a.beq_s("done")                             # guard level 0
    a.subq_w_dn(1, 0)
    a.andi_l_dn(0xFFFF, 0)                      # unsigned dividend for divu.w
    a.divu_w_imm_dn(6, 0)                       # remainder in high word
    a.swap_dn(0)                                # d0.w = (level - 1) % 6 (0..5)
    a.tst_w_dn(0)                               # swap does NOT update Z for low word reliably
    a.beq_s("done")                             # Sublevel 1 (index 0) is identity LUT
    a.lsl_w_imm_dn(8, 0)                        # LUT offset = idx * 256
    a.lea_abs_l(SLOT_CRY_LUTS, 2)
    a.adda_w_dn_an(0, 2)                        # a2 = &dx_cry_luts[idx][0]
    a.movea_l_an_an(1, 0)                       # a0 = panel pixel base
    a.move_w_imm_dn(16383, 2)                   # 128 * 128 - 1 pixels

    a.label("px_loop")
    a.move_w_an_dn(0, 0)                        # d0.w = 16-bit CRY pixel
    a.beq_s("px_next")                          # preserve $0000 black/transparent
    a.lsr_w_imm_dn(8, 0)                        # d0.w = old_CR (0..255)
    a.move_b_an_idx_to_an(2, 0, 0)              # *(u8*)a0 = lut[old_CR] (low Y untouched!)
    a.label("px_next")
    a.addq_l_an(2, 0)
    a.dbra(2, "px_loop")

    a.label("done")
    a.movem_l_from_sp([0, 1, 2], [0, 2])
    a.rts()
    return a.finish(128)


def assemble_dx_automap_hook() -> bytes:
    """$00C00DE0: Hook 13 — Built-in automap Fixed North-Up ($7F84=sin, $7F88=cos).

    Leaves $013546..$01355D ($7F8C framebuffer, $7F90 map ptr, $7F94 rect ptr $310D6)
    100% untouched. Zero registers clobbered.
    """
    a = M68kAsm(SLOT_AUTOMAP_HOOK)
    a.btst_imm_abs_l(2, DX_FLAGS_LO)            # OPT_MAP_FIXED (bit 2)?
    a.beq_s("rot_map")
    a.clr_l_abs_w(0x7F84)                       # sin(0) = $00000000
    a.move_l_imm_abs_w(0x00007FFF, 0x7F88)      # cos(0) = $00007FFF
    a.rts()

    a.label("rot_map")
    a.move_l_abs_l_abs_w(AVP_VIEW_SIN, 0x7F84)
    a.move_l_abs_l_abs_w(AVP_VIEW_COS, 0x7F88)
    a.rts()
    return a.finish(64)


def assemble_dx_title_logo_hook() -> bytes:
    """$00C00EE0: Hook 14 — Composite 48x56 Jaguar RGB16 (R5B5G6) DX logo onto ($4BF38) when credits appear."""
    start_off = TITLE_LOGO_Y * 640 + TITLE_LOGO_X * 2
    row_stride = (320 - TITLE_LOGO_W) * 2
    assert 0 <= row_stride <= 0x7FFF

    a = M68kAsm(SLOT_TITLE_LOGO)
    a.jsr_abs_l(0x0001FD0A)                     # blit title credits onto ($4BF38)
    a.jsr_abs_l(0x0001F53A)                     # wait for Blitter idle before CPU write
    a.movem_l_to_sp([0, 1, 2], [0, 1])
    a.movea_l_abs_l_an(0x0004BF38, 1)           # a1 = base of 320x280 16-bit RGB16 title bg
    a.adda_l_imm_an(start_off, 1)               # + (Y=78 * 640 + X=256 * 2) = $0000C500 (unsigned 32-bit!)
    a.lea_abs_l(SLOT_TITLE_LOGO_DATA, 0)        # a0 = 48x56 Jaguar R5B5G6 DX logo in ROM
    a.moveq(TITLE_LOGO_H - 1, 2)                # 56 rows

    a.label("row_loop")
    a.moveq(TITLE_LOGO_W - 1, 1)                # 48 pixels/row
    a.label("col_loop")
    a.move_w_an_post_dn(0, 0)                   # d0.w = (a0)+
    a.beq_s("skip_px")                          # $0000 = transparent
    a.move_w_dn_an(0, 1)                        # *(u16*)a1 = d0.w
    a.label("skip_px")
    a.addq_l_an(2, 1)
    a.dbra(1, "col_loop")
    a.adda_w_imm_an(row_stride, 1)              # + (320 - 48) * 2 = $0220
    a.dbra(2, "row_loop")

    a.movem_l_from_sp([0, 1, 2], [0, 1])
    a.rts()
    return a.finish(160)


def build_menu_strings_v2() -> tuple[bytes, dict[str, int]]:
    """Build Pascal-length-prefixed HUD strings at $00C00900 for all 8 DX Options rows."""
    entries = {
        "title": "DX OPTIONS",
        "help": "UD SEL  B TOG",
        "acid_on": "ACID NERF: ON",
        "acid_off": "ACID NERF: OFF",
        "honor_on": "DX HONOR: ON",
        "honor_off": "DX HONOR: OFF",
        "cyc_on": "1BTN CYC: ON",
        "cyc_off": "1BTN CYC: OFF",
        "map_fix": "MAP MODE: FIX",
        "map_rot": "MAP MODE: ROT",
        "flr_on": "FLOOR CLR: ON",
        "flr_off": "FLOOR CLR: OFF",
        "amap_on": "ALIEN MAP: ON",
        "amap_off": "ALIEN MAP: OFF",
        "cap_stock": "CAP: STOCK",
        "cap_15": "CAP: 15 FPS",
        "cap_20": "CAP: 20 FPS",
        "cap_uncap": "CAP: UNCAP",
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


def assemble_dx_options_menu_v2(str_addrs: dict[str, int]) -> bytes:
    """$00C01E00: Relocated 8-row contextual DX Options Menu (*) + live PERF_FRAME_CAP.

    Rows (0..7):
      0: ACID NERF (all)
      1: DX HONOR (Predator only)
      2: 1BTN CYC (Marine & Predator only)
      3: MAP MODE: FIX/ROT (all, controls built-in automap)
      4: FLOOR CLR (all, 3D walls + built-in automap)
      5: ALIEN MAP (Alien only)
      6: CAP (all)
      7: SEED (all, read-only)
    """
    NUM_ROWS = 8
    a = M68kAsm(SLOT_OPTIONS_V2)
    a.movem_l_to_sp([0, 1, 2, 3, 4], [0, 1, 2])

    # 1. Apply PERF_FRAME_CAP (dx_flags bits 11-12) to AVP_VBCOUNT ($0002EEA0)
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.bne_s("cap_not_stock")
    a.move_w_abs_l_abs_l(DX_STOCK_VBCOUNT, AVP_VBCOUNT)
    a.bra_s("cap_done")
    a.label("cap_not_stock")
    a.cmpi_w_dn(1, 0)
    a.bne_s("cap_not_15")
    a.move_w_imm_abs_l(5, AVP_VBCOUNT)
    a.bra_s("cap_done")
    a.label("cap_not_15")
    a.cmpi_w_dn(2, 0)
    a.bne_s("cap_uncap")
    a.move_w_imm_abs_l(4, AVP_VBCOUNT)
    a.bra_s("cap_done")
    a.label("cap_uncap")
    a.move_w_imm_abs_l(2, AVP_VBCOUNT)

    # 2. Check menu state; poll joypad while menu is open
    a.label("cap_done")
    a.tst_b_abs_l(DX_MENU_OPEN)
    a.beq_s("chk_star_open")
    a.jsr_abs_l(FN_POLL_JOY)

    a.label("chk_star_open")
    a.btst_imm_abs_l(0, AVP_JOY_EDGE_B1)        # bit 16 = '*' newly pressed (active-LOW)
    a.bne_s("no_star")
    a.btst_imm_abs_l(0, AVP_JOY_HELD_B3)        # '#' held? -> let soft-reset pass through
    a.beq_s("no_star")
    a.bset_imm_abs_l(0, AVP_JOY_EDGE_B1)        # consume '*' edge

    a.tst_b_abs_l(DX_MENU_OPEN)
    a.bne_s("close_menu")
    # Open menu
    a.move_b_imm_abs_l(1, DX_MENU_OPEN)
    a.clr_b_abs_l(DX_MENU_IDX)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.bra_w("render_menu")

    # Close menu + flush EEPROM if dirty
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

    # Normal gameplay when menu is closed
    a.label("no_star")
    a.tst_b_abs_l(DX_MENU_OPEN)
    a.bne_s("menu_nav")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.jsr_abs_l(FN_PLAYER_LOGIC)
    a.jsr_abs_l(FN_AMP_UPDATE)
    a.rts()

    # 3. Menu navigation: Up (bit 20), Down (bit 21), B (bit 25)
    a.label("menu_nav")
    a.moveq(0, 4)
    a.move_b_abs_l_dn(DX_MENU_IDX, 4)

    # Up (edge byte 1 bit 4)
    a.btst_imm_abs_l(4, AVP_JOY_EDGE_B1)
    a.bne_s("chk_down")
    a.label("up_step")
    a.subq_w_dn(1, 4)
    a.bpl_s("up_chk")
    a.moveq(NUM_ROWS - 1, 4)
    a.label("up_chk")
    # Row 1 (DX HONOR): Predator (8) only
    a.cmpi_w_dn(1, 4)
    a.bne_s("up_c2")
    a.cmpi_w_abs_l(8, AVP_PLAYER_TYPE)
    a.bne_s("up_step")
    a.label("up_c2")
    # Row 2 (1BTN CYC): Marine (0) & Predator (8), skip for Alien (4)
    a.cmpi_w_dn(2, 4)
    a.bne_s("up_c5")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.beq_s("up_step")
    a.label("up_c5")
    # Row 5 (ALIEN MAP): Alien (4) only
    a.cmpi_w_dn(5, 4)
    a.bne_s("up_ok")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.bne_s("up_step")
    a.label("up_ok")
    a.move_b_dn_abs_l(4, DX_MENU_IDX)
    a.bra_w("render_menu")

    # Down (edge byte 1 bit 5)
    a.label("chk_down")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B1)
    a.bne_s("chk_toggle")
    a.label("dn_step")
    a.addq_w_dn(1, 4)
    a.cmpi_w_dn(NUM_ROWS, 4)
    a.blt_s("dn_chk")
    a.moveq(0, 4)
    a.label("dn_chk")
    a.cmpi_w_dn(1, 4)
    a.bne_s("dn_c2")
    a.cmpi_w_abs_l(8, AVP_PLAYER_TYPE)
    a.bne_s("dn_step")
    a.label("dn_c2")
    a.cmpi_w_dn(2, 4)
    a.bne_s("dn_c5")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.beq_s("dn_step")
    a.label("dn_c5")
    a.cmpi_w_dn(5, 4)
    a.bne_s("dn_ok")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.bne_s("dn_step")
    a.label("dn_ok")
    a.move_b_dn_abs_l(4, DX_MENU_IDX)
    a.bra_w("render_menu")

    # Toggle with B (bit 25), C (bit 13), Left (bit 22), or Right (bit 23)
    a.label("chk_toggle")
    a.btst_imm_abs_l(1, AVP_JOY_EDGE_B0)
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B2)
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(6, AVP_JOY_EDGE_B1)        # D-pad Left
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(7, AVP_JOY_EDGE_B1)        # D-pad Right
    a.bne_w("render_menu")

    a.label("do_toggle")
    # Row 0: OPT_ACID_NERF (bit 6 -> $4F001 bit 6)
    a.tst_w_dn(4)
    a.bne_s("t1")
    a.bchg_imm_abs_l(6, DX_FLAGS_LO)
    a.bra_s("mark_dirty")
    # Row 1: OPT_DX_HONOR (bit 7 -> $4F001 bit 7)
    a.label("t1")
    a.cmpi_w_dn(1, 4)
    a.bne_s("t2")
    a.bchg_imm_abs_l(7, DX_FLAGS_LO)
    a.bra_s("mark_dirty")
    # Row 2: OPT_CYCLE_BTN (bit 5 -> $4F001 bit 5)
    a.label("t2")
    a.cmpi_w_dn(2, 4)
    a.bne_s("t3")
    a.bchg_imm_abs_l(5, DX_FLAGS_LO)
    a.bra_s("mark_dirty")
    # Row 3: OPT_MAP_FIXED (bit 2 -> $4F001 bit 2)
    a.label("t3")
    a.cmpi_w_dn(3, 4)
    a.bne_s("t4")
    a.bchg_imm_abs_l(2, DX_FLAGS_LO)
    a.bra_s("mark_dirty")
    # Row 4: OPT_FLOOR_COLORS (bit 3 -> $4F001 bit 3)
    a.label("t4")
    a.cmpi_w_dn(4, 4)
    a.bne_s("t5")
    a.bchg_imm_abs_l(3, DX_FLAGS_LO)
    a.bra_s("mark_dirty")
    # Row 5: OPT_ALIEN_KEEP_MAP (bit 8 -> $4F000 bit 0)
    a.label("t5")
    a.cmpi_w_dn(5, 4)
    a.bne_s("t6")
    a.bchg_imm_abs_l(0, DX_FLAGS_HI)
    a.bra_s("mark_dirty")
    # Row 6: PERF_FRAME_CAP (bits 11-12)
    a.label("t6")
    a.cmpi_w_dn(6, 4)
    a.bne_s("render_menu")                      # Row 7 (SEED) is read-only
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

    a.label("mark_dirty")
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)

    # 4. Render selected row into 3-line HUD message struct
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

    _emit_bool_row(0, 6, DX_FLAGS_LO, "acid_on", "acid_off", "r1")
    _emit_bool_row(1, 7, DX_FLAGS_LO, "honor_on", "honor_off", "r2")
    _emit_bool_row(2, 5, DX_FLAGS_LO, "cyc_on", "cyc_off", "r3")
    _emit_bool_row(3, 2, DX_FLAGS_LO, "map_fix", "map_rot", "r4")
    _emit_bool_row(4, 3, DX_FLAGS_LO, "flr_on", "flr_off", "r5")
    _emit_bool_row(5, 0, DX_FLAGS_HI, "amap_on", "amap_off", "r6")

    # Row 6: CAP
    a.cmpi_w_dn(6, 4)
    a.bne_s("r7")
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.move_l_imm_dn(str_addrs["cap_stock"], 2)
    a.tst_w_dn(0)
    a.beq_s("write_msg")
    a.move_l_imm_dn(str_addrs["cap_15"], 2)
    a.cmpi_w_dn(1, 0)
    a.beq_s("write_msg")
    a.move_l_imm_dn(str_addrs["cap_20"], 2)
    a.cmpi_w_dn(2, 0)
    a.beq_s("write_msg")
    a.move_l_imm_dn(str_addrs["cap_uncap"], 2)
    a.bra_s("write_msg")

    # Row 7: SEED: XXXX
    a.label("r7")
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
