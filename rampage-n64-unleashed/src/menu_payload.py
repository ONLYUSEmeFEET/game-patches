"""Spec 2 + Spec 3 MIPS R4300i assembly payloads:
7-item Main Menu, 7-row Unleashed Submenu, and 134-City Select.
"""

from __future__ import annotations

import struct
from .mips_asm import MipsAsm, split_hi_lo
from . import symbols as S


def _make_text_obj(
    x: int,
    y: int,
    color: int,
    cb: int,
    obj_id: int,
    text: str,
    font: int = S.FONT_MENU_STD,
    flags: int = 2,
) -> bytes:
    """Build a 4-byte-aligned RWT TextObj (24-byte header + ASCII + non-ptr sentinel).

    NOTE: FUN_80000fe4 reads `*(u32*)((str + strlen(str) + 4) & ~3)` and treats
    any word satisfying `(w & 0x80000000) == (w & 0xFF000000)` as a printf arg
    pointer — which falsely matches `0x00000000` (alignment padding) and causes
    a NULL dereference hang! Appending `0x01000000` safely disables arg deref.
    """
    hdr = struct.pack(">IIHHIII", font, flags, x, y, color, cb, obj_id)
    raw = text.encode("ascii") + b"\x00"
    pad = (-len(raw)) & 3
    return hdr + raw + (b"\x00" * pad) + b"\x01\x00\x00\x00"


def _make_cstr(text: str) -> bytes:
    """Build a 4-byte-aligned NUL-terminated ASCII string."""
    raw = text.encode("ascii") + b"\x00"
    pad = (-len(raw)) & 3
    return raw + (b"\x00" * pad)


def _emit_halve_idle_timer(a: MipsAsm) -> None:
    """Halve *(s16*)RAM_IDLE_TIMER (0x800D661C) matching vanilla menu input handlers."""
    hi, lo = split_hi_lo(S.RAM_IDLE_TIMER)
    a.lui("$t0", hi)
    a.lh("$t1", lo, "$t0")
    a.srl("$t1", "$t1", 1)  # unsigned shift (idle timer is 0..0x708, always non-negative)
    a.sh("$t1", lo, "$t0")


def emit_menu_and_city_routines(a: MipsAsm, clean_rom: bytes | bytearray) -> None:
    """Emit all Spec 2 + Spec 3 menu routines and data tables into `a`."""

    # =========================================================================
    # Hook 1 target: Cave_DrawMainItems
    #   Entered via `j` from Menu_DrawMainMenu @ 0x80012CC8 (after $s0..$s3, $ra saved).
    #   Input: $a0 = selected cursor (0..6). Returns via `j 0x80012D00; nop`.
    # =========================================================================
    a.align(16)
    a.label("Cave_DrawMainItems")
    a.la("$s0", "g_main_menu_7")
    a.sll("$t6", "$a0", 4)
    a.addu("$s3", "$s0", "$t6")
    a.addiu("$s1", "$s0", 7 * 16)
    a.label("draw_main_loop")
    a.bne("$s3", "$s0", "draw_main_unsel")
    a.nop()
    a.lw("$a0", 0, "$s0")
    a.b("draw_main_call")
    a.nop()
    a.label("draw_main_unsel")
    a.lw("$a0", 4, "$s0")
    a.label("draw_main_call")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.nop()
    a.addiu("$s0", "$s0", 16)
    a.bne("$s0", "$s1", "draw_main_loop")
    a.nop()
    a.j(0x80012D00)
    a.nop()

    # =========================================================================
    # Hook 2 target: Cave_CleanupMainItems
    #   Entered via `j` from Menu_CleanupMainMenu @ 0x80012EB0 (after $s0, $s1, $ra saved).
    #   Returns via `j 0x80012ED4; nop`.
    # =========================================================================
    a.align(16)
    a.label("Cave_CleanupMainItems")
    a.la("$s0", "g_main_menu_7")
    a.addiu("$s1", "$s0", 7 * 16)
    a.label("clean_main_loop")
    a.lhu("$a0", 0x0E, "$s0")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.nop()
    a.lhu("$a0", 0x0C, "$s0")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.nop()
    a.addiu("$s0", "$s0", 16)
    a.bne("$s0", "$s1", "clean_main_loop")
    a.nop()
    a.j(0x80012ED4)
    a.nop()

    # =========================================================================
    # Spec 5 Hook S5-H1 target: Cave_TitleDrawUnleashed
    #   Entered via `j` from FUN_80011b80 @ 0x80011BF8 ($ra already saved at 0x14($sp)).
    #   Draws non-blinking solid yellow "UNLEASHED" centered below "RAMPAGE / World Tour"
    #   with obj_id = 0x0000 (torn down automatically on Title Screen exit).
    # =========================================================================
    a.align(16)
    a.label("Cave_TitleDrawUnleashed")
    a.la("$a0", "txt_title_unleashed")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.nop()
    a.addiu("$t7", "$zero", 1)
    a.lui("$at", 0x800C)
    a.j(0x80011C00)
    a.nop()

    # =========================================================================
    # Spec 6 Hook S6-H1 target: Cave_CtrlConfigExitAutoSave
    #   Called via `jal` from FUN_800143e8 @ 0x800144AC ($a0 = 0 set in delay slot).
    #   Calls displaced FN_MENU_SET_BANNER(0), then auto-saves options/controls if enabled.
    # =========================================================================
    a.align(16)
    a.label("Cave_CtrlConfigExitAutoSave")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")
    a.jal(S.FN_MENU_SET_BANNER)
    a.nop()
    a.jal("Cave_AutoSaveOptionsIfEnabled")
    a.nop()
    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Hook 3 target: Cave_MenuStateDispatch
    #   Entered via `j` from Menu_StateDispatch @ 0x80014B78.
    #   CRITICAL: FUN_80014A6C saves ZERO $s* regs and keeps $a0 live for State 5!
    #   Dispatch uses ONLY $t4 and $at before falling through to 0x80014B80.
    # =========================================================================
    a.align(16)
    a.label("Cave_MenuStateDispatch")
    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t4", hi_st)
    a.lhu("$t4", lo_st, "$t4")

    a.beqz("$t4", "disp_state_0")
    a.nop()

    a.addiu("$at", "$zero", 1)
    a.beq("$t4", "$at", "disp_state_1")
    a.nop()

    a.sltiu("$at", "$t4", 10)
    a.bnez("$at", "disp_vanilla")
    a.nop()

    a.addiu("$at", "$zero", S.STATE_UNLEASHED_ENTER)
    a.beq("$t4", "$at", "disp_state_10")
    a.nop()

    a.addiu("$at", "$zero", S.STATE_UNLEASHED_LOOP)
    a.beq("$t4", "$at", "disp_state_11")
    a.nop()

    a.addiu("$at", "$zero", S.STATE_UNLEASHED_EXIT)
    a.beq("$t4", "$at", "disp_state_12")
    a.nop()

    a.addiu("$at", "$zero", S.STATE_HS_ENTER)
    a.beq("$t4", "$at", "disp_state_13")
    a.nop()

    a.addiu("$at", "$zero", S.STATE_HS_LOOP)
    a.beq("$t4", "$at", "disp_state_14")
    a.nop()

    a.addiu("$at", "$zero", S.STATE_HS_EXIT)
    a.beq("$t4", "$at", "disp_state_15")
    a.nop()

    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_0")
    a.jal("Cave_MainMenuState0")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_1")
    a.jal("Cave_ApplyCitySelect")
    a.nop()
    a.addiu("$t4", "$zero", 1)
    a.label("disp_vanilla")
    a.j(0x80014B80)
    a.nop()

    a.label("disp_state_10")
    a.jal("Cave_UnleashedEnter")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_11")
    a.jal("Cave_UnleashedLoop")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_12")
    a.jal("Cave_UnleashedExit")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_13")
    a.jal("Cave_HighScoresEnter")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_14")
    a.jal("Cave_HighScoresLoop")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    a.label("disp_state_15")
    a.jal("Cave_HighScoresExit")
    a.nop()
    a.j(S.FN_MENU_TICK_EPILOGUE)
    a.nop()

    # =========================================================================
    # Cave_MainMenuState0() — 7-item Main Menu navigation & item handler dispatch
    # =========================================================================
    a.align(16)
    a.label("Cave_MainMenuState0")
    a.addiu("$sp", "$sp", -0x28)
    a.sw("$ra", 0x20, "$sp")
    a.sw("$s0", 0x14, "$sp")  # &g_main_menu_7
    a.sw("$s1", 0x18, "$sp")  # pad_held
    a.la("$s0", "g_main_menu_7")

    hi_sf, lo_sf = split_hi_lo(S.RAM_MENU_SUBFLAG)
    a.lui("$t0", hi_sf)
    a.sh("$zero", lo_sf, "$t0")

    hi_p, lo_p = split_hi_lo(S.RAM_PAD_HELD)
    a.lui("$t0", hi_p)
    a.lw("$s1", lo_p, "$t0")

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.lh("$t1", lo_cd, "$t0")
    a.bnez("$t1", "m0_dispatch_handler")
    a.nop()

    a.li32("$at", S.PAD_UP)
    a.and_("$t2", "$s1", "$at")
    a.bnez("$t2", "m0_move_up")
    a.nop()

    a.li32("$at", S.PAD_DOWN)
    a.and_("$t2", "$s1", "$at")
    a.beqz("$t2", "m0_dispatch_handler")
    a.nop()

    a.addiu("$a0", "$zero", 1)
    a.b("m0_do_move")
    a.nop()

    a.label("m0_move_up")
    a.addiu("$a0", "$zero", -1)

    a.label("m0_do_move")
    a.sw("$a0", 0x1C, "$sp")

    hi_c, lo_c = split_hi_lo(S.RAM_MENU_CURSOR)
    a.lui("$t0", hi_c)
    a.lh("$t1", lo_c, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s0", "$t2")
    a.lhu("$a0", 0x0C, "$t2")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.nop()

    a.lui("$t0", hi_c)
    a.lh("$t1", lo_c, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s0", "$t2")
    a.lw("$a0", 0x04, "$t2")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.nop()

    a.lui("$t0", hi_c)
    a.lh("$t1", lo_c, "$t0")
    a.lw("$t3", 0x1C, "$sp")
    a.addu("$t1", "$t1", "$t3")
    a.bltz("$t1", "m0_wrap_6")
    a.nop()
    a.slti("$at", "$t1", 7)
    a.bnez("$at", "m0_store_cur")
    a.nop()
    a.b("m0_store_cur")
    a.move("$t1", "$zero")
    a.label("m0_wrap_6")
    a.addiu("$t1", "$zero", 6)
    a.label("m0_store_cur")
    a.sh("$t1", lo_c, "$t0")

    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s0", "$t2")
    a.lhu("$a0", 0x0E, "$t2")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.nop()

    a.lui("$t0", hi_c)
    a.lh("$t1", lo_c, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s0", "$t2")
    a.lw("$a0", 0x00, "$t2")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.nop()

    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CURSOR)

    a.label("m0_dispatch_handler")
    hi_c, lo_c = split_hi_lo(S.RAM_MENU_CURSOR)
    a.lui("$t0", hi_c)
    a.lh("$t1", lo_c, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s0", "$t2")
    a.lw("$t9", 0x08, "$t2")
    a.jalr("$t9")
    a.nop()

    a.lw("$s0", 0x14, "$sp")
    a.lw("$s1", 0x18, "$sp")
    a.lw("$ra", 0x20, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x28)

    # =========================================================================
    # Menu_Unleashed() — Handler for 7th Main Menu item
    # =========================================================================
    a.align(16)
    a.label("Menu_Unleashed")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    a.jal(S.FN_GET_PAD_PRESSED)
    a.nop()
    a.li32("$at", S.PAD_CONFIRM)
    a.and_("$t0", "$v0", "$at")
    a.beqz("$t0", "mu_done")
    a.nop()

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.lh("$t1", lo_cd, "$t0")
    a.bnez("$t1", "mu_done")
    a.nop()

    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t2", hi_st)
    a.addiu("$t3", "$zero", S.STATE_UNLEASHED_ENTER)
    a.sh("$t3", lo_st, "$t2")

    a.addiu("$t3", "$zero", 0x0B)
    a.sh("$t3", lo_cd, "$t0")
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CONFIRM)

    a.label("mu_done")
    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Cave_GetCityNameByIndex(u32 idx) -> char* (walks 15-group table 0x80085244)
    # =========================================================================
    a.align(16)
    a.label("Cave_GetCityNameByIndex")
    a.sltiu("$at", "$a0", S.NUM_CITIES)
    a.bnez("$at", "gcn_ok")
    a.nop()
    a.move("$a0", "$zero")
    a.label("gcn_ok")
    a.la("$t0", S.TBL_CITY_GROUPS)
    a.label("gcn_loop")
    a.lw("$t1", 0, "$t0")
    a.lw("$t2", 0, "$t1")
    a.sltu("$at", "$a0", "$t2")
    a.bnez("$at", "gcn_found")
    a.nop()
    a.subu("$a0", "$a0", "$t2")
    a.b("gcn_loop")
    a.addiu("$t0", "$t0", 4)
    a.label("gcn_found")
    a.sll("$t3", "$a0", 2)
    a.addu("$t1", "$t1", "$t3")
    a.lw("$v0", 4, "$t1")
    a.jr("$ra")
    a.nop()

    # =========================================================================
    # Cave_GetRowValueStr(u32 row) -> char* (for rows 0..5)
    # =========================================================================
    a.align(16)
    a.label("Cave_GetRowValueStr")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.bnez("$a0", "grvs_r1")
    a.nop()
    # Row 0: CITY
    a.lhu("$a0", S.OPT_OFF_CITY, "$t0")
    a.j("Cave_GetCityNameByIndex")
    a.nop()

    a.label("grvs_r1")
    a.addiu("$at", "$zero", 1)
    a.bne("$a0", "$at", "grvs_r2")
    a.nop()
    # Row 1: DAMAGE FRIENDS (0=OFF default, 1=ON)
    a.lbu("$t1", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.la("$t2", "tbl_str_off_on")
    a.b("grvs_lookup")
    a.andi("$t1", "$t1", 1)

    a.label("grvs_r2")
    a.addiu("$at", "$zero", 2)
    a.bne("$a0", "$at", "grvs_r4")
    a.nop()
    # Row 2: DMG SCALING (0=VANILLA, 1=PER CITY, 2=MILD, 3=OFF)
    a.lbu("$t1", S.OPT_OFF_DAMAGE_MOD, "$t0")
    a.la("$t2", "tbl_str_dmg_scale")
    a.b("grvs_lookup")
    a.andi("$t1", "$t1", 3)

    a.label("grvs_r4")
    # Row 4: ERASE HIGH SCORES (0="", 1="CONFIRM?", 2="ERASED!")
    a.la("$t0", S.RAM_ERASE_HS_STATE)
    a.lhu("$t1", 0, "$t0")
    a.sltiu("$at", "$t1", 3)
    a.bnez("$at", "grvs_r4_ok")
    a.nop()
    a.move("$t1", "$zero")
    a.label("grvs_r4_ok")
    a.la("$t2", "tbl_str_erase_hs")

    a.label("grvs_lookup")
    a.sll("$t1", "$t1", 2)
    a.addu("$t2", "$t2", "$t1")
    a.lw("$v0", 0, "$t2")
    a.jr("$ra")
    a.nop()

    # =========================================================================
    # Cave_DrawRowValue(u32 row) — Kills and redraws dynamic value if row has one
    # =========================================================================
    a.align(16)
    a.label("Cave_DrawRowValue")
    a.sltiu("$at", "$a0", S.UNLEASHED_NUM_ROWS)
    a.beqz("$at", "drv_ret")
    a.nop()
    a.la("$t0", "g_unleashed_rows")
    a.sll("$t1", "$a0", 4)
    a.addu("$t0", "$t0", "$t1")
    a.lw("$t2", 0x08, "$t0")
    a.bnez("$t2", "drv_go")
    a.nop()
    a.label("drv_ret")
    a.jr("$ra")
    a.nop()

    a.label("drv_go")
    a.addiu("$sp", "$sp", -0x20)
    a.sw("$ra", 0x18, "$sp")
    a.sw("$s0", 0x14, "$sp")
    a.move("$s0", "$a0")

    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.addiu("$a0", "$s0", S.OBJ_SUB_VAL_BASE)

    a.la("$t0", "g_unleashed_rows")
    a.sll("$t1", "$s0", 4)
    a.addu("$t0", "$t0", "$t1")
    a.jal(S.FN_PARSE_TEXT_OBJ)
    a.lw("$a0", 0x08, "$t0")

    a.jal("Cave_GetRowValueStr")
    a.move("$a0", "$s0")

    hi_sp, lo_sp = split_hi_lo(S.RAM_TEXT_STR_PTR)
    a.lui("$t0", hi_sp)
    a.sw("$v0", lo_sp, "$t0")

    a.jal(S.FN_DRAW_PARSED_TEXT)
    a.nop()

    a.lw("$s0", 0x14, "$sp")
    a.lw("$ra", 0x18, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x20)

    # =========================================================================
    # Cave_DrawUnleashedMenu() — Draws all 7 row labels + 6 dynamic value texts
    # =========================================================================
    a.align(16)
    a.label("Cave_DrawUnleashedMenu")
    a.addiu("$sp", "$sp", -0x28)
    a.sw("$ra", 0x20, "$sp")
    a.sw("$s0", 0x14, "$sp")  # row index 0..6
    a.sw("$s1", 0x18, "$sp")  # active cursor
    a.sw("$s2", 0x1C, "$sp")  # &g_unleashed_rows[row]

    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$s1", 0, "$t0")
    a.la("$s2", "g_unleashed_rows")
    a.move("$s0", "$zero")

    a.label("dum_loop")
    a.beq("$s0", "$s1", "dum_sel")
    a.nop()
    a.lw("$a0", 0x04, "$s2")  # unsel TextObj*
    a.b("dum_draw_lbl")
    a.nop()
    a.label("dum_sel")
    a.lw("$a0", 0x00, "$s2")  # sel TextObj*
    a.label("dum_draw_lbl")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.nop()

    # Draw value for rows 0..5
    a.jal("Cave_DrawRowValue")
    a.move("$a0", "$s0")

    a.addiu("$s0", "$s0", 1)
    a.addiu("$s2", "$s2", 16)
    a.sltiu("$at", "$s0", S.UNLEASHED_NUM_ROWS)
    a.bnez("$at", "dum_loop")
    a.nop()

    a.lw("$s0", 0x14, "$sp")
    a.lw("$s1", 0x18, "$sp")
    a.lw("$s2", 0x1C, "$sp")
    a.lw("$ra", 0x20, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x28)

    # =========================================================================
    # Cave_UnleashedEnter() — State 10 (mirrors Controller Pak State 7)
    # =========================================================================
    a.align(16)
    a.label("Cave_UnleashedEnter")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    a.jal(S.FN_MENU_CLEANUP_MAIN)
    a.nop()

    hi_sf, lo_sf = split_hi_lo(S.RAM_MENU_SUBFLAG)
    a.lui("$t0", hi_sf)
    a.sh("$zero", lo_sf, "$t0")

    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.addiu("$t1", "$zero", S.STATE_UNLEASHED_LOOP)
    a.sh("$t1", lo_st, "$t0")

    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.sh("$zero", 0, "$t0")
    a.la("$t0", S.RAM_ERASE_HS_STATE)
    a.sh("$zero", 0, "$t0")

    a.jal("Cave_DrawUnleashedMenu")
    a.nop()

    a.jal(S.FN_MENU_SET_BANNER)
    a.addiu("$a0", "$zero", 3)

    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Cave_StepUnleashedRow(u32 row, s32 dir) — dir: -1 (L), +1 (R), +10 (A on city)
    #   Updates g_unleashed_opts, redraws row value, sets cooldown/idle/SFX.
    # =========================================================================
    a.align(16)
    a.label("Cave_StepUnleashedRow")
    a.addiu("$sp", "$sp", -0x20)
    a.sw("$ra", 0x18, "$sp")
    a.sw("$s0", 0x14, "$sp")
    a.move("$s0", "$a0")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)

    a.bnez("$s0", "sur_r1")
    a.nop()
    # Row 0: CITY (u16, 0..133, wrap by $a1)
    a.lh("$t1", S.OPT_OFF_CITY, "$t0")
    a.addu("$t1", "$t1", "$a1")
    a.bgez("$t1", "sur_c_hi")
    a.nop()
    a.addiu("$t1", "$t1", S.NUM_CITIES)
    a.label("sur_c_hi")
    a.slti("$at", "$t1", S.NUM_CITIES)
    a.bnez("$at", "sur_c_st")
    a.nop()
    a.addiu("$t1", "$t1", -S.NUM_CITIES)
    a.label("sur_c_st")
    a.sh("$t1", S.OPT_OFF_CITY, "$t0")
    a.b("sur_finish")
    a.addiu("$t4", "$zero", 0x08)  # faster repeat for 134-city scroll

    a.label("sur_r1")
    a.addiu("$at", "$zero", 1)
    a.bne("$s0", "$at", "sur_r2")
    a.nop()
    # Row 1: DAMAGE FRIENDS (toggle 0 <-> 1)
    a.lbu("$t1", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.xori("$t1", "$t1", 1)
    a.sb("$t1", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.b("sur_finish")
    a.addiu("$t4", "$zero", 0x0B)

    a.label("sur_r2")
    # Row 2: DMG SCALING (0=VANILLA, 1=PER CITY, 2=MILD, 3=OFF; 0..3 wrap)
    a.lbu("$t1", S.OPT_OFF_DAMAGE_MOD, "$t0")
    a.addu("$t1", "$t1", "$a1")
    a.andi("$t1", "$t1", 3)
    a.sb("$t1", S.OPT_OFF_DAMAGE_MOD, "$t0")
    a.addiu("$t4", "$zero", 0x0B)

    a.label("sur_finish")
    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.sh("$t4", lo_cd, "$t0")

    a.jal("Cave_DrawRowValue")
    a.move("$a0", "$s0")

    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CURSOR)

    a.lw("$s0", 0x14, "$sp")
    a.lw("$ra", 0x18, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x20)

    # =========================================================================
    # Cave_UnleashedLoop() — State 11 (7-row Unleashed Submenu input loop)
    # =========================================================================
    a.align(16)
    a.label("Cave_UnleashedLoop")
    a.addiu("$sp", "$sp", -0x28)
    a.sw("$ra", 0x20, "$sp")
    a.sw("$s0", 0x14, "$sp")  # pad_held
    a.sw("$s1", 0x18, "$sp")  # pad_pressed
    a.sw("$s2", 0x1C, "$sp")  # &g_unleashed_rows

    hi_sf, lo_sf = split_hi_lo(S.RAM_MENU_SUBFLAG)
    a.lui("$t0", hi_sf)
    a.sh("$zero", lo_sf, "$t0")

    hi_p, lo_p = split_hi_lo(S.RAM_PAD_HELD)
    a.lui("$t0", hi_p)
    a.lw("$s0", lo_p, "$t0")

    a.jal(S.FN_GET_PAD_PRESSED)
    a.nop()
    a.move("$s1", "$v0")
    a.la("$s2", "g_unleashed_rows")

    # 1. Back / B button -> exit from any row
    a.li32("$at", S.PAD_BACK)
    a.and_("$t0", "$s1", "$at")
    a.bnez("$t0", "ul_exit_menu")
    a.nop()

    # Check cooldown for directional inputs
    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.lh("$t1", lo_cd, "$t0")
    a.bnez("$t1", "ul_check_confirm")
    a.nop()

    # 2. UP / DOWN navigation (wrap 0..6, redraw only old & new row labels)
    a.li32("$at", S.PAD_UP)
    a.and_("$t0", "$s0", "$at")
    a.bnez("$t0", "ul_move_up")
    a.nop()

    a.li32("$at", S.PAD_DOWN)
    a.and_("$t0", "$s0", "$at")
    a.beqz("$t0", "ul_check_lr")
    a.nop()

    a.addiu("$a0", "$zero", 1)
    a.b("ul_do_move")
    a.nop()

    a.label("ul_move_up")
    a.addiu("$a0", "$zero", -1)

    a.label("ul_do_move")
    a.sw("$a0", 0x10, "$sp")

    # Kill old selected, draw old unselected
    a.la("$t0", S.RAM_ERASE_HS_STATE)
    a.lh("$t1", 0, "$t0")
    a.beqz("$t1", "ul_move_erase_ok")
    a.nop()
    a.sh("$zero", 0, "$t0")
    a.jal("Cave_DrawRowValue")
    a.addiu("$a0", "$zero", 4)
    a.label("ul_move_erase_ok")

    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$t1", 0, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s2", "$t2")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.lhu("$a0", 0x0C, "$t2")

    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$t1", 0, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s2", "$t2")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.lw("$a0", 0x04, "$t2")

    # Update cursor 0..6 with wrap
    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$t1", 0, "$t0")
    a.lw("$t3", 0x10, "$sp")
    a.addu("$t1", "$t1", "$t3")
    a.bltz("$t1", "ul_wrap_max")
    a.nop()
    a.slti("$at", "$t1", S.UNLEASHED_NUM_ROWS)
    a.bnez("$at", "ul_store_cur")
    a.nop()
    a.b("ul_store_cur")
    a.move("$t1", "$zero")
    a.label("ul_wrap_max")
    a.addiu("$t1", "$zero", S.UNLEASHED_NUM_ROWS - 1)
    a.label("ul_store_cur")
    a.sh("$t1", 0, "$t0")

    # Kill new unselected, draw new selected
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s2", "$t2")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.lhu("$a0", 0x0E, "$t2")

    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$t1", 0, "$t0")
    a.sll("$t2", "$t1", 4)
    a.addu("$t2", "$s2", "$t2")
    a.jal(S.FN_DRAW_TEXT_OBJ)
    a.lw("$a0", 0x00, "$t2")

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CURSOR)
    a.b("ul_done")
    a.nop()

    # 3. LEFT / RIGHT on rows 0..2 (option rows) or row 4 (cancel armed erase)
    a.label("ul_check_lr")
    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$t1", 0, "$t0")
    a.sltiu("$at", "$t1", 3)
    a.bnez("$at", "ul_lr_opt")
    a.nop()

    # Row 4: Left/Right cancels armed ERASE HIGH SCORES state if non-zero
    a.addiu("$at", "$zero", 4)
    a.bne("$t1", "$at", "ul_check_confirm")
    a.nop()
    a.li32("$at", S.PAD_LEFT | S.PAD_RIGHT)
    a.and_("$t0", "$s0", "$at")
    a.beqz("$t0", "ul_check_confirm")
    a.nop()
    a.la("$t0", S.RAM_ERASE_HS_STATE)
    a.lh("$t2", 0, "$t0")
    a.beqz("$t2", "ul_check_confirm")
    a.nop()
    a.sh("$zero", 0, "$t0")
    a.jal("Cave_DrawRowValue")
    a.addiu("$a0", "$zero", 4)
    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CURSOR)
    a.b("ul_done")
    a.nop()

    a.label("ul_lr_opt")
    a.li32("$at", S.PAD_LEFT)
    a.and_("$t0", "$s0", "$at")
    a.bnez("$t0", "ul_lr_left")
    a.nop()

    a.li32("$at", S.PAD_RIGHT)
    a.and_("$t0", "$s0", "$at")
    a.beqz("$t0", "ul_check_confirm")
    a.nop()

    a.move("$a0", "$t1")
    a.jal("Cave_StepUnleashedRow")
    a.addiu("$a1", "$zero", 1)
    a.b("ul_done")
    a.nop()

    a.label("ul_lr_left")
    a.move("$a0", "$t1")
    a.jal("Cave_StepUnleashedRow")
    a.addiu("$a1", "$zero", -1)
    a.b("ul_done")
    a.nop()

    # 4. CONFIRM / A / START (edge-triggered)
    a.label("ul_check_confirm")
    a.li32("$at", S.PAD_CONFIRM)
    a.and_("$t0", "$s1", "$at")
    a.beqz("$t0", "ul_done")
    a.nop()

    a.la("$t0", S.RAM_UNLEASHED_CURSOR)
    a.lh("$t1", 0, "$t0")
    a.addiu("$at", "$zero", S.UNLEASHED_NUM_ROWS - 1)
    a.beq("$t1", "$at", "ul_exit_menu")
    a.nop()

    # Row 3: VIEW HIGH SCORES -> enter State 13
    a.addiu("$at", "$zero", 3)
    a.beq("$t1", "$at", "ul_enter_hs")
    a.nop()

    # Row 4: ERASE HIGH SCORES (2-press confirmation)
    a.addiu("$at", "$zero", 4)
    a.beq("$t1", "$at", "ul_erase_hs")
    a.nop()

    # Row 0 confirm -> +10 fast scroll; Rows 1..2 confirm -> +1 step/toggle
    a.move("$a0", "$t1")
    a.bnez("$t1", "ul_conf_step1")
    a.nop()
    a.jal("Cave_StepUnleashedRow")
    a.addiu("$a1", "$zero", 10)
    a.b("ul_done")
    a.nop()

    a.label("ul_conf_step1")
    a.jal("Cave_StepUnleashedRow")
    a.addiu("$a1", "$zero", 1)
    a.b("ul_done")
    a.nop()

    # Enter High Scores Viewer -> State 13
    a.label("ul_enter_hs")
    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.addiu("$t1", "$zero", S.STATE_HS_ENTER)
    a.sh("$t1", lo_st, "$t0")
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CONFIRM)
    a.b("ul_done")
    a.nop()

    # Erase High Scores 2-press flow (0/2 -> 1 "CONFIRM?", 1 -> erase + 2 "ERASED!")
    a.label("ul_erase_hs")
    a.la("$t0", S.RAM_ERASE_HS_STATE)
    a.lh("$t2", 0, "$t0")
    a.addiu("$at", "$zero", 1)
    a.beq("$t2", "$at", "ul_erase_do")
    a.nop()
    a.sh("$at", 0, "$t0")
    a.jal("Cave_DrawRowValue")
    a.addiu("$a0", "$zero", 4)
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CURSOR)
    a.b("ul_done")
    a.nop()

    a.label("ul_erase_do")
    a.jal("Cave_EraseHighScores")
    a.nop()
    a.la("$t0", S.RAM_ERASE_HS_STATE)
    a.addiu("$t2", "$zero", 2)
    a.sh("$t2", 0, "$t0")
    a.jal("Cave_DrawRowValue")
    a.addiu("$a0", "$zero", 4)
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CONFIRM)
    a.b("ul_done")
    a.nop()

    # Exit Unleashed Submenu -> State 12
    a.label("ul_exit_menu")
    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.addiu("$t1", "$zero", S.STATE_UNLEASHED_EXIT)
    a.sh("$t1", lo_st, "$t0")
    _emit_halve_idle_timer(a)
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CONFIRM)

    a.label("ul_done")
    a.lw("$s0", 0x14, "$sp")
    a.lw("$s1", 0x18, "$sp")
    a.lw("$s2", 0x1C, "$sp")
    a.lw("$ra", 0x20, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x28)

    # =========================================================================
    # Cave_UnleashedExit() — State 12 (kills 0x0420..0x0435 + CleanupBanner)
    # =========================================================================
    a.align(16)
    a.label("Cave_UnleashedExit")
    a.addiu("$sp", "$sp", -0x20)
    a.sw("$ra", 0x18, "$sp")
    a.sw("$s0", 0x14, "$sp")

    # Kill obj_id 0x0420..0x0435
    a.addiu("$s0", "$zero", S.OBJ_SUB_BASE)
    a.label("ue_kill_loop")
    a.jal(S.FN_KILL_OBJ_BY_ID)
    a.move("$a0", "$s0")
    a.addiu("$s0", "$s0", 1)
    a.slti("$at", "$s0", S.OBJ_SUB_END_EXCL)
    a.bnez("$at", "ue_kill_loop")
    a.nop()

    a.jal(S.FN_MENU_CLEANUP_BANNER)
    a.nop()

    # Auto-save options + Unleashed settings + High Scores if Auto-Save is enabled
    a.jal("Cave_AutoSaveOptionsIfEnabled")
    a.nop()

    hi_sf, lo_sf = split_hi_lo(S.RAM_MENU_SUBFLAG)
    a.lui("$t0", hi_sf)
    a.sh("$zero", lo_sf, "$t0")

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")

    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.sh("$zero", lo_st, "$t0")

    hi_c, lo_c = split_hi_lo(S.RAM_MENU_CURSOR)
    a.lui("$t0", hi_c)
    a.jal(S.FN_MENU_DRAW_MAIN)
    a.lh("$a0", lo_c, "$t0")

    a.jal(S.FN_MENU_SET_BANNER)
    a.move("$a0", "$zero")

    a.lw("$s0", 0x14, "$sp")
    a.lw("$ra", 0x18, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x20)

    # =========================================================================
    # Spec 6: Cave_EraseHighScores() — Restores vanilla Midway default High Scores & saves SRAM
    # =========================================================================
    a.align(16)
    a.label("Cave_EraseHighScores")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    a.la("$a0", S.RAM_HIGH_SCORES)
    a.la("$a1", "g_default_high_scores")
    a.jal(S.FN_MEMCPY)
    a.addiu("$a2", "$zero", 0xB4)

    # Always persist explicit reset to SRAM (preserves any saved game & Unleashed opts)
    a.move("$a0", "$zero")
    a.jal("Sram_Save")
    a.move("$a1", "$zero")

    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Spec 6: Cave_HighScoresEnter() — State 13 (launches George Top Five screen)
    # =========================================================================
    a.align(16)
    a.label("Cave_HighScoresEnter")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    a.jal(S.FN_CLEAR_SCREEN)
    a.nop()

    a.la("$t0", S.RAM_HS_MONSTER)
    a.sh("$zero", 0, "$t0")

    hi_hs, lo_hs = split_hi_lo(S.RAM_HS_SCREEN_IDX)
    a.lui("$t0", hi_hs)
    a.sh("$zero", lo_hs, "$t0")

    hi_si, lo_si = split_hi_lo(S.RAM_SUBSTATE_INIT)
    a.lui("$t0", hi_si)
    a.sh("$zero", lo_si, "$t0")

    a.jal(S.FN_DRAW_HIGH_SCORES)
    a.nop()

    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.addiu("$t1", "$zero", S.STATE_HS_LOOP)
    a.sh("$t1", lo_st, "$t0")

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")

    hi_it, lo_it = split_hi_lo(S.RAM_IDLE_TIMER)
    a.lui("$t0", hi_it)
    a.sh("$zero", lo_it, "$t0")

    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Spec 6: Cave_HighScoresLoop() — State 14 (Left/Right/A cycle, B exits)
    # =========================================================================
    a.align(16)
    a.label("Cave_HighScoresLoop")
    a.addiu("$sp", "$sp", -0x20)
    a.sw("$ra", 0x18, "$sp")
    a.sw("$s0", 0x14, "$sp")  # pad_held

    hi_it, lo_it = split_hi_lo(S.RAM_IDLE_TIMER)
    a.lui("$t0", hi_it)
    a.sh("$zero", lo_it, "$t0")

    hi_sf, lo_sf = split_hi_lo(S.RAM_MENU_SUBFLAG)
    a.lui("$t0", hi_sf)
    a.sh("$zero", lo_sf, "$t0")

    hi_p, lo_p = split_hi_lo(S.RAM_PAD_HELD)
    a.lui("$t0", hi_p)
    a.lw("$s0", lo_p, "$t0")

    a.jal(S.FN_GET_PAD_PRESSED)
    a.nop()

    # B button -> exit to State 15
    a.li32("$at", S.PAD_BACK)
    a.and_("$t0", "$v0", "$at")
    a.beqz("$t0", "hsl_chk_cd")
    a.nop()

    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.addiu("$t1", "$zero", S.STATE_HS_EXIT)
    a.sh("$t1", lo_st, "$t0")
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CONFIRM)
    a.b("hsl_done")
    a.nop()

    a.label("hsl_chk_cd")
    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.lh("$t1", lo_cd, "$t0")
    a.bnez("$t1", "hsl_done")
    a.nop()

    # Left -> -1, Right or Confirm (A/Start) -> +1
    a.li32("$at", S.PAD_LEFT)
    a.and_("$t0", "$s0", "$at")
    a.bnez("$t0", "hsl_prev")
    a.nop()

    a.li32("$at", S.PAD_RIGHT)
    a.and_("$t0", "$s0", "$at")
    a.bnez("$t0", "hsl_next")
    a.nop()

    a.li32("$at", S.PAD_CONFIRM)
    a.and_("$t0", "$v0", "$at")
    a.beqz("$t0", "hsl_done")
    a.nop()

    a.label("hsl_next")
    a.addiu("$t2", "$zero", 1)
    a.b("hsl_switch")
    a.nop()

    a.label("hsl_prev")
    a.addiu("$t2", "$zero", -1)

    a.label("hsl_switch")
    a.la("$t0", S.RAM_HS_MONSTER)
    a.lh("$t1", 0, "$t0")
    a.addu("$t1", "$t1", "$t2")
    a.bgez("$t1", "hsl_hi")
    a.nop()
    a.addiu("$t1", "$zero", 2)
    a.label("hsl_hi")
    a.slti("$at", "$t1", 3)
    a.bnez("$at", "hsl_st")
    a.nop()
    a.move("$t1", "$zero")
    a.label("hsl_st")
    a.sh("$t1", 0, "$t0")

    a.jal(S.FN_CLEAR_SCREEN)
    a.nop()

    a.la("$t0", S.RAM_HS_MONSTER)
    a.lhu("$t1", 0, "$t0")
    hi_hs, lo_hs = split_hi_lo(S.RAM_HS_SCREEN_IDX)
    a.lui("$t0", hi_hs)
    a.sh("$t1", lo_hs, "$t0")

    hi_si, lo_si = split_hi_lo(S.RAM_SUBSTATE_INIT)
    a.lui("$t0", hi_si)
    a.sh("$zero", lo_si, "$t0")

    a.jal(S.FN_DRAW_HIGH_SCORES)
    a.nop()

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", S.SFX_CURSOR)

    a.label("hsl_done")
    a.lw("$s0", 0x14, "$sp")
    a.lw("$ra", 0x18, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x20)

    # =========================================================================
    # Spec 6: Cave_HighScoresExit() — State 15 (restores Unleashed Menu cleanly)
    # =========================================================================
    a.align(16)
    a.label("Cave_HighScoresExit")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    a.jal(S.FN_CLEAR_SCREEN)
    a.nop()
    a.jal(S.FN_MENU_RESET_OBJS)
    a.nop()
    a.jal(S.FN_MENU_INIT_BG)
    a.nop()

    hi_si, lo_si = split_hi_lo(S.RAM_SUBSTATE_INIT)
    a.lui("$t0", hi_si)
    a.addiu("$t1", "$zero", 1)
    a.sh("$t1", lo_si, "$t0")

    hi_st, lo_st = split_hi_lo(S.RAM_MENU_STATE)
    a.lui("$t0", hi_st)
    a.addiu("$t1", "$zero", S.STATE_UNLEASHED_LOOP)
    a.sh("$t1", lo_st, "$t0")

    hi_cd, lo_cd = split_hi_lo(S.RAM_MENU_COOLDOWN)
    a.lui("$t0", hi_cd)
    a.addiu("$t1", "$zero", 0x0B)
    a.sh("$t1", lo_cd, "$t0")

    a.jal("Cave_DrawUnleashedMenu")
    a.nop()

    a.jal(S.FN_MENU_SET_BANNER)
    a.addiu("$a0", "$zero", 3)

    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Cave_ApplyCitySelect() — Called on Menu State 1 (START GAME only!)
    #   Leaves RAM_DAY_CURRENT (0x800DB09E) = 0 on New Game so FUN_80038c50
    #   ALWAYS routes Day 1 through FUN_8005cd38() -> H9 Cave_ApplyStartLives!
    # =========================================================================
    a.align(16)
    a.label("Cave_ApplyCitySelect")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    # 1. Reset 0x800DB09E..0x800DB0B0 cleanly (RAM_DAY_CURRENT = 0)
    a.jal(S.FN_RESET_WORLD_TOUR)
    a.nop()

    # 2. Always clear secret-stage loop flag & secret stage index
    hi_wt, lo_b2 = split_hi_lo(S.RAM_SECRET_LOOP_FLG)
    _, lo_b4 = split_hi_lo(S.RAM_SECRET_STAGE_IDX)
    a.lui("$t0", hi_wt)
    a.sh("$zero", lo_b2, "$t0")
    a.sh("$zero", lo_b4, "$t0")

    # 3. Load city_idx (0..133); if 0 or >= 134, stay at PEORIA (already zeroed)
    a.la("$t1", S.RAM_UNLEASHED_OPTS)
    a.lhu("$t2", S.OPT_OFF_CITY, "$t1")
    a.beqz("$t2", "acs_done")
    a.nop()
    a.sltiu("$at", "$t2", S.NUM_CITIES)
    a.beqz("$at", "acs_done")
    a.nop()

    # 4. Map linear city_idx ($t2) -> (grp $t3, rem $t4, cnt $t5)
    a.la("$t6", S.TBL_CITY_GROUPS)
    a.move("$t3", "$zero")
    a.move("$t4", "$t2")
    a.label("acs_grp_loop")
    a.lw("$t7", 0, "$t6")
    a.lw("$t5", 0, "$t7")
    a.sltu("$at", "$t4", "$t5")
    a.bnez("$at", "acs_found")
    a.nop()
    a.subu("$t4", "$t4", "$t5")
    a.addiu("$t3", "$t3", 1)
    a.b("acs_grp_loop")
    a.addiu("$t6", "$t6", 4)

    a.label("acs_found")
    _, lo_aa = split_hi_lo(S.RAM_CITY_GROUP)
    _, lo_a8 = split_hi_lo(S.RAM_CITY_GRP_CNT)
    _, lo_a6 = split_hi_lo(S.RAM_CITY_SUB_IDX)
    _, lo_a4 = split_hi_lo(S.RAM_DAY_COPY)
    _, lo_a0 = split_hi_lo(S.RAM_CITY_USA_IDX)

    a.lui("$t0", hi_wt)
    a.sh("$t3", lo_aa, "$t0")
    a.sh("$t5", lo_a8, "$t0")

    a.bnez("$t3", "acs_non_usa")
    a.nop()

    # grp == 0 (USA 0..85): leave RAM_DAY_CURRENT = 0 for New Game spawn + H9
    a.sh("$t4", lo_a0, "$t0")
    a.sh("$t4", lo_a4, "$t0")
    a.b("acs_done")
    a.sh("$zero", lo_a6, "$t0")

    # grp == 1..14 (Foreign / Secret): leave RAM_DAY_CURRENT = 0 for New Game spawn + H9
    a.label("acs_non_usa")
    a.sh("$t4", lo_a6, "$t0")
    a.sh("$zero", lo_a0, "$t0")
    a.sh("$t4", lo_a4, "$t0")

    # If grp == 14 (secret stages), also set 0x800DB0B4 = rem!
    a.addiu("$at", "$zero", 14)
    a.bne("$t3", "$at", "acs_done")
    a.nop()
    a.sh("$t4", lo_b4, "$t0")

    a.label("acs_done")
    # Auto-save options (Volume, Mode, Controller Config, Unleashed, High Scores) on Start Game
    a.jal("Cave_AutoSaveOptionsIfEnabled")
    a.nop()
    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Data Tables: 7-entry Main Menu Table + 7-row Unleashed Submenu Tables
    # =========================================================================
    a.align(16)
    a.label("g_main_menu_7")
    orig_off = S.cpu_to_rom(S.TBL_MAIN_MENU_ORIG)
    # Entries 0..4 verbatim from vanilla; Entry 5 renamed CONTROLLER PAK -> SAVE / LOAD
    a.bytes_data(bytes(clean_rom[orig_off : orig_off + 5 * 16]))
    a.word("txt_main_saveload_sel")
    a.word("txt_main_saveload_unsel")
    a.word(S.FN_MENU_CTRL_PAK)
    a.word((0x0415 << 16) | 0x0414)
    # Entry 6: UNLEASHED
    a.word("txt_main_unleashed_sel")
    a.word("txt_main_unleashed_unsel")
    a.word("Menu_Unleashed")
    a.word((S.OBJ_UNLEASHED_MAIN_SEL << 16) | S.OBJ_UNLEASHED_MAIN_UNSEL)
    a.word(0)

    a.align(4)
    a.label("txt_main_saveload_unsel")
    a.bytes_data(_make_text_obj(60, 199, S.COLOR_UNSEL, S.FN_TEXT_CB_LEFT, 0x0414, "SAVE / LOAD"))
    a.align(4)
    a.label("txt_main_saveload_sel")
    a.bytes_data(_make_text_obj(60, 199, S.COLOR_SEL, S.FN_TEXT_CB_LEFT, 0x0415, "SAVE / LOAD"))
    a.align(4)
    a.label("txt_main_unleashed_unsel")
    a.bytes_data(_make_text_obj(60, 215, S.COLOR_UNSEL, S.FN_TEXT_CB_LEFT, S.OBJ_UNLEASHED_MAIN_UNSEL, "UNLEASHED"))
    a.align(4)
    a.label("txt_main_unleashed_sel")
    a.bytes_data(_make_text_obj(60, 215, S.COLOR_SEL, S.FN_TEXT_CB_LEFT, S.OBJ_UNLEASHED_MAIN_SEL, "UNLEASHED"))
    a.align(4)
    a.label("txt_title_unleashed")
    a.bytes_data(_make_text_obj(200, 92, S.COLOR_UNSEL, S.FN_TEXT_CB_CENTERED, 0x0000, "UNLEASHED"))

    # 6-row Unleashed Submenu descriptor table (16 B/entry: sel_ptr, unsel_ptr, val_ptr, sel_id|unsel_id)
    rows_spec = [
        ("city",    79,  "CITY",                True,  270),
        ("df",      99,  "DAMAGE FRIENDS",      True,  270),
        ("dscale",  119, "DMG SCALING",         True,  270),
        ("viewhs",  139, "VIEW HIGH SCORES",    False, 270),
        ("erasehs", 159, "RESET SCORES",        True,  290),
        ("ret",     179, "RETURN TO MAIN MENU", False, 270),
    ]

    a.align(16)
    a.label("g_unleashed_rows")
    for idx, (tag, _y, _lbl, has_val, _vx) in enumerate(rows_spec):
        unsel_id = S.OBJ_SUB_BASE + idx * 2
        sel_id = unsel_id + 1
        a.word(f"txt_sub_{tag}_sel")
        a.word(f"txt_sub_{tag}_unsel")
        a.word(f"txt_sub_{tag}_val" if has_val else 0)
        a.word((sel_id << 16) | unsel_id)

    for idx, (tag, y, lbl, has_val, vx) in enumerate(rows_spec):
        unsel_id = S.OBJ_SUB_BASE + idx * 2
        sel_id = unsel_id + 1
        a.align(4)
        a.label(f"txt_sub_{tag}_unsel")
        a.bytes_data(_make_text_obj(60, y, S.COLOR_UNSEL, S.FN_TEXT_CB_LEFT, unsel_id, lbl))
        a.align(4)
        a.label(f"txt_sub_{tag}_sel")
        a.bytes_data(_make_text_obj(60, y, S.COLOR_SEL, S.FN_TEXT_CB_LEFT, sel_id, lbl))
        if has_val:
            a.align(4)
            a.label(f"txt_sub_{tag}_val")
            a.bytes_data(_make_text_obj(vx, y, S.COLOR_UNSEL, S.FN_TEXT_CB_CENTERED, S.OBJ_SUB_VAL_BASE + idx, ""))

    # Value string tables
    a.align(4)
    a.label("tbl_str_off_on")
    a.word("str_off")
    a.word("str_on")

    a.label("tbl_str_dmg_scale")
    a.word("str_vanilla")
    a.word("str_per_city")
    a.word("str_mild")
    a.word("str_off")

    a.label("tbl_str_erase_hs")
    a.word("str_empty")
    a.word("str_confirm")
    a.word("str_erased")

    for s_lbl, s_txt in (
        ("str_on", "ON"),
        ("str_off", "OFF"),
        ("str_vanilla", "VANILLA"),
        ("str_per_city", "PER CITY"),
        ("str_mild", "MILD"),
        ("str_empty", ""),
        ("str_confirm", "CONFIRM?"),
        ("str_erased", "ERASED!"),
    ):
        a.align(4)
        a.label(s_lbl)
        a.bytes_data(_make_cstr(s_txt))

    # Vanilla Midway default High Scores table (180 B from clean ROM 0x07E260..0x07E313)
    a.align(4)
    a.label("g_default_high_scores")
    hs_rom_off = S.cpu_to_rom(S.RAM_HIGH_SCORES)
    a.bytes_data(bytes(clean_rom[hs_rom_off : hs_rom_off + 0xB4]))
