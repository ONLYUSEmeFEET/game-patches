"""Spec 1 MIPS R4300i assembly payloads: Boot DMA trampoline + 32 KB SRAM driver.

Updated in Spec 2–4 to persist `g_unleashed_opts` (16 bytes at `RAM_UNLEASHED_OPTS`) in the
SRAM block at +0x6BC..+0x6CB with field clamping on load.
"""

from __future__ import annotations

import struct
from .mips_asm import MipsAsm, split_hi_lo
from . import symbols as S


def assemble_boot_trampoline(sram_load_addr: int) -> bytes:
    """Assemble Hook 4 entry (CPak_Load -> Sram_Load) + Boot_LoadPayload @ 0x800162D0..0x8001634F."""
    a = MipsAsm(org=S.FN_CPAK_LOAD)

    # 0x800162D0: CPak_Load replacement jump -> Sram_Load
    a.j(sram_load_addr)
    a.nop()
    a.nop()
    a.nop()

    # 0x800162E0: Boot_LoadPayload (called from Hook 3 @ 0x8006177C)
    a.label("Boot_LoadPayload")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")

    # LoadCodeOverlay(ROM_CAVE_START, ROM_CAVE_END, RAM_CAVE_CODE, RAM_CAVE_END)
    a.la("$a0", S.ROM_CAVE_START)
    a.la("$a1", S.ROM_CAVE_END)
    a.la("$a2", S.RAM_CAVE_CODE)
    a.la("$a3", S.RAM_CAVE_END)
    a.jal(S.FN_LOAD_CODE_OVERLAY)
    a.nop()

    # osInvalICache(RAM_CAVE_CODE, ROM_CAVE_SIZE)
    a.la("$a0", S.RAM_CAVE_CODE)
    a.addiu("$a1", "$zero", S.ROM_CAVE_SIZE)
    a.jal(S.FN_OS_INVAL_ICACHE)
    a.nop()

    # Restore $ra/$sp and tail-call displaced 0x800603AC
    a.lw("$ra", 0x14, "$sp")
    a.addiu("$sp", "$sp", 0x18)
    a.j(S.FN_BOOT_AFTER_OVERLAY)
    a.nop()

    code, labels = a.assemble(verify_capstone=True)
    assert labels["Boot_LoadPayload"] == S.FN_BOOT_TRAMPOLINE, (
        f"Boot_LoadPayload misaligned: 0x{labels['Boot_LoadPayload']:08X}"
    )
    assert len(code) <= 0x80, f"Boot trampoline exceeds 0x80 bytes: {len(code)}"
    return code.ljust(0x80, b"\x00")


def _emit_set_cpak_done(a: MipsAsm) -> None:
    """Set *(s16*)RAM_CPAK_STATE = 1 and *(s16*)RAM_CPAK_ACTION = 0 using `sh`."""
    hi_s, lo_s = split_hi_lo(S.RAM_CPAK_STATE)
    hi_a, lo_a = split_hi_lo(S.RAM_CPAK_ACTION)
    a.lui("$t0", hi_s)
    a.addiu("$t1", "$zero", 1)
    a.sh("$t1", lo_s, "$t0")
    a.lui("$t0", hi_a)
    a.sh("$zero", lo_a, "$t0")


def _emit_show_msg_and_sfx(a: MipsAsm, msg_id: int, sfx_id: int) -> None:
    """Call CPak_ShowMsg(msg_id), set *(s16*)RAM_CPAK_MSG_TIMER = 0xB4, and PlaySfx(sfx_id)."""
    a.jal(S.FN_CPAK_SHOW_MSG)
    a.addiu("$a0", "$zero", msg_id)
    hi_t, lo_t = split_hi_lo(S.RAM_CPAK_MSG_TIMER)
    a.lui("$t0", hi_t)
    a.addiu("$t1", "$zero", S.MSG_TIMER_FRAMES)
    a.sh("$t1", lo_t, "$t0")
    a.jal(S.FN_PLAY_SFX)
    a.addiu("$a0", "$zero", sfx_id)


def emit_sram_routines(a: MipsAsm) -> None:
    """Emit Spec 1 SRAM routines + Spec 2 g_unleashed_opts persistence into `a`."""
    # =========================================================================
    # Sram_Load(s32 show_ui, s32 restore_game) @ 0x803F0000
    # =========================================================================
    a.label("Sram_Load")
    a.addiu("$sp", "$sp", -0x30)
    a.sw("$ra", 0x28, "$sp")
    a.sw("$s0", 0x14, "$sp")  # show_ui
    a.sw("$s1", 0x18, "$sp")  # restore_game
    a.sw("$s2", 0x1C, "$sp")  # RAM_SRAM_BUF
    a.move("$s0", "$a0")
    a.move("$s1", "$a1")
    a.la("$s2", S.RAM_SRAM_BUF)

    # Read 2 KB SRAM block into RAM_SRAM_BUF
    a.move("$a0", "$s2")
    a.move("$a1", "$zero")
    a.addiu("$a2", "$zero", S.SRAM_BLOCK_SIZE)
    a.jal("Sram_Dma")
    a.move("$a3", "$zero")  # OS_READ = 0

    # Validate header + checksum
    a.jal("Sram_Validate")
    a.move("$a0", "$s2")
    a.beqz("$v0", "load_invalid")
    a.nop()

    # Copy 0x6B4 bytes from RAM_SRAM_BUF+0x08 -> g_save_buf (0x800DBD68)
    a.la("$a0", S.RAM_SAVE_BUF)
    a.addiu("$a1", "$s2", S.SRAM_SAVE_BUF_OFF)
    a.jal(S.FN_MEMCPY)
    a.addiu("$a2", "$zero", S.SAVE_BUF_SIZE)

    # Copy 16-byte g_unleashed_opts from RAM_SRAM_BUF+0x6BC -> RAM_UNLEASHED_OPTS & clamp all fields
    a.la("$a0", S.RAM_UNLEASHED_OPTS)
    a.addiu("$a1", "$s2", S.SRAM_UNLEASHED_OFF)
    a.jal(S.FN_MEMCPY)
    a.addiu("$a2", "$zero", S.UNLEASHED_OPTS_SIZE)
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lhu("$t1", S.OPT_OFF_CITY, "$t0")
    a.sltiu("$at", "$t1", S.NUM_CITIES)
    a.bnez("$at", "load_city_ok")
    a.nop()
    a.sh("$zero", S.OPT_OFF_CITY, "$t0")
    a.label("load_city_ok")
    for off, limit, lbl in (
        (S.OPT_OFF_DMG_FRIENDS, 2, "load_df_ok"),
        (S.OPT_OFF_DAMAGE_MOD, 4, "load_dmg_ok"),
    ):
        a.lbu("$t1", off, "$t0")
        a.sltiu("$at", "$t1", limit)
        a.bnez("$at", lbl)
        a.nop()
        a.sb("$zero", off, "$t0")
        a.label(lbl)

    # Branch on restore_game ($s1)
    a.bnez("$s1", "load_restore_game")
    a.nop()

    # --- restore_game == 0 (options + high scores) ---
    # Always unpack options & high scores (even when show_ui == 0 on boot auto-load)
    a.jal(S.FN_CPAK_UNPACK_OPTIONS)
    a.move("$a0", "$zero")
    _emit_set_cpak_done(a)
    a.beqz("$s0", "load_ret_ok")
    a.nop()
    _emit_show_msg_and_sfx(a, S.MSG_DATA_LOADED, S.SFX_CONFIRM)
    a.b("load_ret_ok")
    a.nop()

    # --- restore_game == 1 (full saved game) ---
    a.label("load_restore_game")
    # Also restore 3 saved-game monster color bytes from SRAM +0x6CC..+0x6CE -> g_save_buf+0x6D8..+0x6DA
    a.la("$t0", S.RAM_SAVE_BUF)
    for k in range(3):
        a.lbu("$t1", S.SRAM_UNLEASHED_OFF + 0x10 + k, "$s2")
        a.sb("$t1", 0x6D8 + k, "$t0")
    a.move("$a0", "$zero")
    a.jal(S.FN_CPAK_UNPACK_SAVE_GAME)
    a.move("$a1", "$zero")  # skip_ctrl_chk = 0
    a.beqz("$v0", "load_no_game")
    a.nop()
    a.bltz("$v0", "load_ctrl_fail")
    a.nop()

    # Success (res > 0)
    # Spec 6: Reset every player's score (+0x24) to 0 and active players' health (+0x04) to max (100.0)
    a.la("$t0", S.RAM_PLAYERS)
    a.addiu("$t1", "$zero", 3)
    a.lui("$t3", 0x0064)
    a.label("load_reset_p_loop")
    a.sw("$zero", 0x24, "$t0")
    a.lh("$t2", 0x00, "$t0")
    a.beqz("$t2", "load_reset_p_next")
    a.nop()
    a.sw("$t3", 0x04, "$t0")
    a.label("load_reset_p_next")
    a.addiu("$t1", "$t1", -1)
    a.bnez("$t1", "load_reset_p_loop")
    a.addiu("$t0", "$t0", S.PLAYER_STRIDE)

    _emit_set_cpak_done(a)
    a.beqz("$s0", "load_ret_ok")
    a.nop()
    _emit_show_msg_and_sfx(a, S.MSG_DATA_LOADED, S.SFX_CONFIRM)
    a.b("load_ret_ok")
    a.nop()

    # Blank / corrupt SRAM
    a.label("load_invalid")
    _emit_set_cpak_done(a)
    a.beqz("$s0", "load_ret_err")
    a.nop()
    a.bnez("$s1", "load_show_no_game")
    a.nop()
    _emit_show_msg_and_sfx(a, S.MSG_LOAD_FAILED, S.SFX_ERROR)
    a.b("load_ret_err")
    a.nop()

    # Valid SRAM, but no saved game (res == 0)
    a.label("load_no_game")
    _emit_set_cpak_done(a)
    a.beqz("$s0", "load_ret_err")
    a.nop()
    a.label("load_show_no_game")
    _emit_show_msg_and_sfx(a, S.MSG_NO_SAVED_GAME, S.SFX_ERROR)
    a.b("load_ret_err")
    a.nop()

    # Insufficient controllers for 2P/3P saved game (res < 0)
    a.label("load_ctrl_fail")
    _emit_set_cpak_done(a)
    a.beqz("$s0", "load_ret_err")
    a.nop()
    _emit_show_msg_and_sfx(a, S.MSG_LOAD_FAILED, S.SFX_ERROR)

    a.label("load_ret_err")
    a.b("load_epilogue")
    a.addiu("$v0", "$zero", -1)

    a.label("load_ret_ok")
    a.move("$v0", "$zero")

    a.label("load_epilogue")
    a.lw("$s0", 0x14, "$sp")
    a.lw("$s1", 0x18, "$sp")
    a.lw("$s2", 0x1C, "$sp")
    a.lw("$ra", 0x28, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x30)

    # =========================================================================
    # Sram_Save(s32 show_ui, s32 save_game)
    # =========================================================================
    a.align(16)
    a.label("Sram_Save")
    a.addiu("$sp", "$sp", -0x30)
    a.sw("$ra", 0x28, "$sp")
    a.sw("$s0", 0x14, "$sp")  # show_ui
    a.sw("$s1", 0x18, "$sp")  # save_game
    a.sw("$s2", 0x1C, "$sp")  # RAM_SRAM_BUF
    a.move("$s0", "$a0")
    a.move("$s1", "$a1")
    a.la("$s2", S.RAM_SRAM_BUF)

    # If save_game == 0 (options only), preserve existing saved game from SRAM
    a.bnez("$s1", "save_pack_data")
    a.nop()

    a.move("$a0", "$s2")
    a.move("$a1", "$zero")
    a.addiu("$a2", "$zero", S.SRAM_BLOCK_SIZE)
    a.jal("Sram_Dma")
    a.move("$a3", "$zero")  # OS_READ = 0

    a.jal("Sram_Validate")
    a.move("$a0", "$s2")
    a.beqz("$v0", "save_zero_gbuf")
    a.nop()

    a.la("$a0", S.RAM_SAVE_BUF)
    a.addiu("$a1", "$s2", S.SRAM_SAVE_BUF_OFF)
    a.jal(S.FN_MEMCPY)
    a.addiu("$a2", "$zero", S.SAVE_BUF_SIZE)
    # Also preserve existing 3 monster-color bytes from SRAM +0x6CC..+0x6CE
    a.la("$t0", S.RAM_SAVE_BUF)
    for k in range(3):
        a.lbu("$t1", S.SRAM_UNLEASHED_OFF + 0x10 + k, "$s2")
        a.sb("$t1", 0x6D8 + k, "$t0")
    a.b("save_pack_data")
    a.nop()

    a.label("save_zero_gbuf")
    a.la("$t0", S.RAM_SAVE_BUF)
    a.addiu("$t1", "$t0", S.SAVE_BUF_SIZE)
    a.label("save_zero_gbuf_loop")
    a.sw("$zero", 0, "$t0")
    a.addiu("$t0", "$t0", 4)
    a.bne("$t0", "$t1", "save_zero_gbuf_loop")
    a.nop()

    a.label("save_pack_data")
    a.jal(S.FN_CPAK_PACK_OPTIONS)
    a.move("$a0", "$zero")

    a.beqz("$s1", "save_build_block")
    a.nop()
    a.jal(S.FN_CPAK_PACK_SAVE_GAME)
    a.move("$a0", "$zero")

    # Build 2 KB SRAM staging block at RAM_SRAM_BUF
    a.label("save_build_block")
    a.move("$t0", "$s2")
    a.addiu("$t1", "$s2", S.SRAM_BLOCK_SIZE)
    a.label("save_zero_blk_loop")
    a.sw("$zero", 0, "$t0")
    a.addiu("$t0", "$t0", 4)
    a.bne("$t0", "$t1", "save_zero_blk_loop")
    a.nop()

    a.li32("$t0", S.SRAM_MAGIC)
    a.sw("$t0", 0x00, "$s2")
    a.li32("$t0", S.SRAM_VERSION)
    a.sw("$t0", 0x04, "$s2")

    a.addiu("$a0", "$s2", S.SRAM_SAVE_BUF_OFF)
    a.la("$a1", S.RAM_SAVE_BUF)
    a.jal(S.FN_MEMCPY)
    a.addiu("$a2", "$zero", S.SAVE_BUF_SIZE)

    # Copy 16-byte g_unleashed_opts -> RAM_SRAM_BUF + 0x6BC
    a.addiu("$a0", "$s2", S.SRAM_UNLEASHED_OFF)
    a.la("$a1", S.RAM_UNLEASHED_OPTS)
    a.jal(S.FN_MEMCPY)
    a.addiu("$a2", "$zero", S.UNLEASHED_OPTS_SIZE)

    # Copy 3 saved-game monster color bytes from g_save_buf+0x6D8..+0x6DA -> RAM_SRAM_BUF + 0x6CC..+0x6CE
    a.la("$t0", S.RAM_SAVE_BUF)
    for k in range(3):
        a.lbu("$t1", 0x6D8 + k, "$t0")
        a.sb("$t1", S.SRAM_UNLEASHED_OFF + 0x10 + k, "$s2")

    a.jal("Sram_Checksum")
    a.move("$a0", "$s2")
    a.sw("$v0", S.SRAM_CHECKSUM_OFF, "$s2")

    a.move("$a0", "$s2")
    a.move("$a1", "$zero")
    a.addiu("$a2", "$zero", S.SRAM_BLOCK_SIZE)
    a.jal("Sram_Dma")
    a.addiu("$a3", "$zero", 1)  # OS_WRITE = 1

    _emit_set_cpak_done(a)

    a.beqz("$s0", "save_ret_ok")
    a.nop()
    a.bnez("$s1", "save_ret_ok")
    a.nop()
    _emit_show_msg_and_sfx(a, S.MSG_DATA_SAVED, S.SFX_CONFIRM)

    a.label("save_ret_ok")
    a.addiu("$v0", "$zero", S.CPAK_SAVE_SUCCESS)
    a.lw("$s0", 0x14, "$sp")
    a.lw("$s1", 0x18, "$sp")
    a.lw("$s2", 0x1C, "$sp")
    a.lw("$ra", 0x28, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x30)

    # =========================================================================
    # Sram_Checksum(void *buf) -> u32 checksum over 0x7FC bytes (0x1FF words)
    # =========================================================================
    a.align(16)
    a.label("Sram_Checksum")
    a.li32("$v0", S.SRAM_MAGIC)
    a.addiu("$t0", "$a0", S.SRAM_CHECKSUM_OFF)
    a.label("chk_loop")
    a.lw("$t1", 0, "$a0")
    a.addiu("$a0", "$a0", 4)
    a.addu("$v0", "$v0", "$t1")
    a.sll("$t2", "$v0", 1)
    a.srl("$t3", "$v0", 31)
    a.or_("$v0", "$t2", "$t3")
    a.bne("$a0", "$t0", "chk_loop")
    a.xor_("$v0", "$v0", "$t1")
    a.jr("$ra")
    a.nop()

    # =========================================================================
    # Sram_Validate(void *buf) -> 1 if valid magic+version+checksum, else 0
    # =========================================================================
    a.align(16)
    a.label("Sram_Validate")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")
    a.sw("$s0", 0x10, "$sp")
    a.move("$s0", "$a0")

    a.lw("$t0", 0x00, "$s0")
    a.li32("$t1", S.SRAM_MAGIC)
    a.bne("$t0", "$t1", "val_fail")
    a.nop()

    a.lw("$t0", 0x04, "$s0")
    a.li32("$t1", S.SRAM_VERSION)
    a.bne("$t0", "$t1", "val_fail")
    a.nop()

    a.jal("Sram_Checksum")
    a.move("$a0", "$s0")
    a.lw("$t0", S.SRAM_CHECKSUM_OFF, "$s0")
    a.bne("$v0", "$t0", "val_fail")
    a.nop()

    a.b("val_done")
    a.addiu("$v0", "$zero", 1)

    a.label("val_fail")
    a.move("$v0", "$zero")

    a.label("val_done")
    a.lw("$s0", 0x10, "$sp")
    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Sram_Dma(void *ram_addr, u32 sram_off, u32 len, s32 dir)
    # =========================================================================
    a.align(16)
    a.label("Sram_Dma")
    a.addiu("$sp", "$sp", -0x30)
    a.sw("$ra", 0x28, "$sp")
    a.sw("$s0", 0x14, "$sp")
    a.sw("$s1", 0x18, "$sp")
    a.sw("$s2", 0x1C, "$sp")
    a.sw("$s3", 0x20, "$sp")
    a.sw("$s4", 0x24, "$sp")
    a.move("$s0", "$a0")
    a.move("$s1", "$a1")
    a.move("$s2", "$a2")
    a.move("$s3", "$a3")

    a.bnez("$s3", "dma_wb")
    a.nop()
    a.move("$a0", "$s0")
    a.jal(S.FN_OS_INVAL_DCACHE)
    a.move("$a1", "$s2")
    a.b("dma_pi_retry")
    a.nop()

    a.label("dma_wb")
    a.move("$a0", "$s0")
    a.jal(S.FN_OS_WRITEBACK_DCACHE)
    a.move("$a1", "$s2")

    a.label("dma_pi_retry")
    a.jal(S.FN_OS_DISABLE_INT)
    a.nop()
    a.move("$s4", "$v0")

    a.lui("$t0", 0xA460)
    a.lw("$t1", 0x10, "$t0")
    a.andi("$t1", "$t1", 0x0B)
    a.beqz("$t1", "dma_start")
    a.nop()
    a.jal(S.FN_OS_RESTORE_INT)
    a.move("$a0", "$s4")
    a.b("dma_pi_retry")
    a.nop()

    a.label("dma_start")
    a.la("$a0", "g_sram_pi_handle")
    a.move("$a1", "$s3")
    a.move("$a2", "$s1")
    a.move("$a3", "$s0")
    a.jal(S.FN_OS_EPI_RAW_START_DMA)
    a.sw("$s2", 0x10, "$sp")

    a.lui("$t0", 0xA460)
    a.label("dma_wait")
    a.lw("$t1", 0x10, "$t0")
    a.andi("$t1", "$t1", 0x03)
    a.bnez("$t1", "dma_wait")
    a.nop()

    a.addiu("$t1", "$zero", 2)
    a.sw("$t1", 0x10, "$t0")

    a.jal(S.FN_OS_RESTORE_INT)
    a.move("$a0", "$s4")

    a.lw("$s0", 0x14, "$sp")
    a.lw("$s1", 0x18, "$sp")
    a.lw("$s2", 0x1C, "$sp")
    a.lw("$s3", 0x20, "$sp")
    a.lw("$s4", 0x24, "$sp")
    a.lw("$ra", 0x28, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x30)

    # =========================================================================
    # Cave_BootInitAndAutoLoad (hooked @ 0x80061888 in FUN_80061870)
    #   Calls FUN_800023b0 (sets defaults: max vol, Auto-Save ON), then silently
    #   loads saved options, Unleashed opts, and High Scores from SRAM if valid.
    # =========================================================================
    a.align(16)
    a.label("Cave_BootInitAndAutoLoad")
    a.addiu("$sp", "$sp", -0x18)
    a.sw("$ra", 0x14, "$sp")
    a.jal(0x800023B0)
    a.nop()
    # Guard against disconnected P1 controller (CPak_UnpackOptions loops until *(s16*)0x800BEAB8 == 1)
    hi_p1, lo_p1 = split_hi_lo(0x800BEAB8)
    a.lui("$t0", hi_p1)
    a.lh("$t0", lo_p1, "$t0")
    a.beqz("$t0", "boot_al_done")
    a.nop()
    a.move("$a0", "$zero")
    a.jal("Sram_Load")
    a.move("$a1", "$zero")
    a.label("boot_al_done")
    a.lw("$ra", 0x14, "$sp")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # Cave_AutoSaveOptionsIfEnabled()
    #   If AUTO SAVE (0x800BF7D4) != 0, silently saves options + Unleashed opts
    #   + High Scores to SRAM while preserving any existing saved game.
    # =========================================================================
    a.align(16)
    a.label("Cave_AutoSaveOptionsIfEnabled")
    hi_as, lo_as = split_hi_lo(S.RAM_AUTO_SAVE)
    a.lui("$t0", hi_as)
    a.lh("$t0", lo_as, "$t0")
    a.bnez("$t0", "asoe_go")
    a.nop()
    a.jr("$ra")
    a.nop()
    a.label("asoe_go")
    a.move("$a0", "$zero")
    a.j("Sram_Save")
    a.move("$a1", "$zero")

    # Static OSPiHandle for 256 Kbit SRAM (PI Domain 2, base 0xA8000000)
    a.align(16)
    a.label("g_sram_pi_handle")
    handle_bytes = bytearray(0x20)
    handle_bytes[0x04] = 0x03
    handle_bytes[0x05] = 0x05
    handle_bytes[0x06] = 0x0D
    handle_bytes[0x07] = 0x02
    handle_bytes[0x08] = 0x0C
    handle_bytes[0x09] = 0x01
    struct.pack_into(">I", handle_bytes, 0x0C, 0xA8000000)
    a.bytes_data(bytes(handle_bytes))
