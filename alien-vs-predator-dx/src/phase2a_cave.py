"""Phase 2 Milestone 2A 68000 expansion routines ($00C00300..$00C00AFF).

Implements the exact routines specified in `specs/phase2a-eeprom-and-options.md`:
  - Hook 5 ($0085F2 -> $00C00300): dx_init_ee (128-byte EEPROM load + auto-migrate)
  - Hook 6 ($00D204 -> $00C00380): dx_save_slot_seed (per-slot 16-bit rng_seed save)
  - Hook 7 ($00F68C -> $00C003E0): dx_init_active_seed (slot/new-game seed + stock vbcount)
  - Hook 8 ($0153FA -> $00C00480): dx_seed_level_rng (deterministic per-level RAND_SET)
  - Hook 9 ($00C576 -> $00C00500): dx_options_menu_hook (in-game DX Options Menu + Frame Cap)
  - Strings ($00C00900..$00C00AFF): Pascal-length-prefixed HUD banner strings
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
    DramHookSpec,
)

# Phase 2A Cave Slots (must match specs/phase2a-eeprom-and-options.md §5)
SLOT_INIT_EE = 0x00C00300         # 0x400300..0x40037F (128 B)
SLOT_SAVE_SEED = 0x00C00380       # 0x400380..0x4003DF (96 B)
SLOT_INIT_SEED = 0x00C003E0       # 0x4003E0..0x40047F (160 B)
SLOT_SEED_LEVEL = 0x00C00480      # 0x400480..0x4004DF (96 B)
SLOT_OPTIONS_MENU = 0x00C00500    # 0x400500..0x4008FF (1,024 B)
SLOT_MENU_STRINGS = 0x00C00900    # 0x400900..0x400AFF (512 B)
SLOT_SAFE_SPAWN = 0x00C00B00      # 0x400B00..0x400B5F (96 B)

# Custom DRAM ($0004F000..$0004F07F)
DX_MENU_OPEN = 0x0004F002         # u8: 0 = closed, 1 = open
DX_MENU_IDX = 0x0004F003          # u8: 0..4 selected row
DX_MENU_DIRTY = 0x0004F004        # u8: 0 = clean, 1 = needs Write_EE on close
DX_STOCK_VBCOUNT = 0x0004F006     # u16: saved retail AVP_VBCOUNT (5 NTSC / 4 PAL)
DX_ACTIVE_SEED = 0x0004F008       # u16: active run's non-zero 16-bit seed
DX_RNG_STATE = 0x0004F00A         # u16: Xorshift16 state
DX_HUD_MSG_STRUCT = 0x0004F020    # 24 B HUD message struct
DX_SEED_STR_BUF = 0x0004F040      # 16 B dynamic Pascal string ("\x0ASEED: XXXX")

# Retail DRAM & EEPROM mirror addresses
AVP_JOY_EDGE_B0 = 0x0002EE60      # bit 5=A, bit 1=B
AVP_JOY_EDGE_B1 = 0x0002EE61      # bit 7=Right, 6=Left, 5=Down, 4=Up, 0=*
AVP_JOY_EDGE_B2 = 0x0002EE62      # bit 5=C
AVP_JOY_HELD_B3 = 0x0002EE6B      # bit 0=#
AVP_VBL_LOW16 = 0x0002EE86        # low 16 bits of $0002EE84.l VBlank counter
AVP_VBCOUNT = 0x0002EEA0          # u16 frame-pacing divisor
AVP_X_POS_TILE = 0x0002F1CE       # high u16 of AVP_X_POS (player tile X, 0..63)
AVP_Y_POS_TILE = 0x0002F1D2       # high u16 of AVP_Y_POS (player tile Y, 0..63)
AVP_PLAYER_TYPE = 0x0002F1DA      # u16
AVP_CUR_LEVEL = 0x0002F5AA        # u16
AVP_PRNG_A = 0x00030AA4           # u16 native PRNG word 0
AVP_PRNG_B = 0x00030AA6           # u16 native PRNG word 1
AVP_NEW_MESSAGE = 0x00039834      # u32 HUD message ptr
AVP_MSG_INFO = 0x00039838         # u32 HUD message active info word
AVP_AMP_PROXFLAG = 0x00042AE0     # u16 spawn-tile occupied/invalid flag
AVP_SAVEGAME_PTR = 0x0004BF70     # u32 loaded slot ptr ($4BF88/$4BF9C/$4BFB0 or 0)
AVP_CARTCOPY_SLOT0 = 0x0004BF88
AVP_CARTCOPY_SLOT1 = 0x0004BF9C
AVP_CARTCOPY_SLOT2 = 0x0004BFB0
DX_EE_MAGIC_ADDR = 0x0004BFEC     # u16: $A5D1
DX_EE_FLAGS_ADDR = 0x0004BFEE     # u16: persisted dx_flags
DX_EE_SEED0_ADDR = 0x0004BFF0     # u16: Slot 0 rng_seed
DX_EE_SEED1_ADDR = 0x0004BFF2     # u16: Slot 1 rng_seed
DX_EE_SEED2_ADDR = 0x0004BFF4     # u16: Slot 2 rng_seed
DX_EE_MAGIC_VAL = 0xA5D1

# Retail 68000 subroutines
FN_POLL_JOY = 0x00008DF0
FN_MAKE_SAVE = 0x0000D0CE
FN_PLAYER_LOGIC = 0x0000F7AE
FN_AMP_UPDATE = 0x00015478
FN_INIT_EE = 0x00020198
FN_WRITE_EE = 0x00020212

# Jaguar hardware counters
REG_HC = 0x00F00004
REG_VC = 0x00F00006

PHASE2A_DRAM_HOOKS: tuple[DramHookSpec, ...] = (
    DramHookSpec(
        label="hook_dram_init_ee",
        dram_addr=0x000085F2,
        expected=bytes.fromhex("4EB900020198"),
        replacement=bytes.fromhex("4EB900C00300"),
    ),
    DramHookSpec(
        label="hook_dram_save_seed",
        dram_addr=0x0000D204,
        expected=bytes.fromhex("6100FEC84EB900020212"),
        replacement=bytes.fromhex("4EB900C003804E714E71"),
    ),
    DramHookSpec(
        label="hook_dram_init_seed",
        dram_addr=0x0000F68C,
        expected=bytes.fromhex("33F900F0000400030AA4"),
        replacement=bytes.fromhex("4EB900C003E04E714E71"),
    ),
    DramHookSpec(
        label="hook_dram_rand_set",
        dram_addr=0x000153FA,
        expected=bytes.fromhex("3A390002F1DA"),
        replacement=bytes.fromhex("4EB900C00480"),
    ),
    DramHookSpec(
        label="hook_dram_dx_options_menu",
        dram_addr=0x0000C576,
        expected=bytes.fromhex("4EB90000F7AE4EB900015478"),
        replacement=bytes.fromhex("4EB900C005004E714E714E71"),
    ),
    DramHookSpec(
        label="hook_dram_safe_spawn",
        dram_addr=0x00015450,
        expected=bytes.fromhex("4A7900042AE0"),
        replacement=bytes.fromhex("4EB900C00B00"),
    ),
)

ALL_DRAM_HOOKS: tuple[DramHookSpec, ...] = PHASE1_DRAM_HOOKS + PHASE2A_DRAM_HOOKS


def build_menu_strings() -> tuple[bytes, dict[str, int]]:
    """Build Pascal-length-prefixed HUD strings at $00C00900 (strictly A-Z, 0-9, :, space, <=14 B)."""
    entries = {
        "title": "DX OPTIONS",
        "help": "UD SEL  B TOG",
        "acid_on": "ACID NERF: ON",
        "acid_off": "ACID NERF: OFF",
        "honor_on": "DX HONOR: ON",
        "honor_off": "DX HONOR: OFF",
        "cyc_on": "1BTN CYC: ON",
        "cyc_off": "1BTN CYC: OFF",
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
        # Even-align each string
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


def assemble_dx_boot_init_v2() -> tuple[bytes, bytes]:
    """$00C00000: Compact table-driven DRAM patcher for Hooks 1-9 + DX RAM init.

    Returns (code_bytes, patch_table_bytes) packed into the 256-byte $C00000..$C000FF slot.
    """
    a = M68kAsm(SLOT_BOOT_INIT)
    # Clear DX runtime RAM ($0004F000..$0004F01F, 16 words)
    a.lea_abs_l(DX_FLAGS_ADDR, 0)
    a.moveq(15, 0)
    a.label("clr_ram")
    a.clr_w_an_post(0)
    a.dbra(0, "clr_ram")
    a.move_w_imm_abs_l(PHASE1_DEFAULT_FLAGS, DX_FLAGS_ADDR)

    # Walk patch table: { u32 dram_addr, u16 word_count_minus_1, u16 words[...] } ..., u32 0
    a.lea_label("patch_table", 0)
    a.label("next_hook")
    a.move_l_an_post_an(0, 1)  # a1 = dram_addr
    a.tst_l_an(1)
    a.beq_s("boot_game")
    a.move_w_an_post_dn(0, 0)  # d0 = word_count - 1
    a.label("copy_words")
    a.move_w_an_post_an_post(0, 1)  # (a1)+ = (a0)+
    a.dbra(0, "copy_words")
    a.bra_s("next_hook")

    a.label("boot_game")
    a.jmp_abs_l(0x00008000)

    # Append patch table right after code (even-aligned)
    a.label("patch_table")
    code_only_len = len(a.buf)
    table = bytearray()
    for hook in ALL_DRAM_HOOKS:
        assert (len(hook.replacement) & 1) == 0
        words = len(hook.replacement) // 2
        table.extend(struct.pack(">IH", hook.dram_addr, words - 1))
        table.extend(hook.replacement)
    table.extend(struct.pack(">I", 0))  # terminator
    a.raw(bytes(table))

    full = a.finish(256)
    return full[:code_only_len], full[code_only_len:]


def assemble_dx_init_ee() -> bytes:
    """$00C00300: Hook 5 — Load 128-byte EEPROM, auto-migrate DX tail, clear menu state."""
    a = M68kAsm(SLOT_INIT_EE)
    a.movem_l_to_sp([0, 1, 2, 3, 4], [0])
    a.clr_b_abs_l(DX_MENU_OPEN)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.clr_w_abs_l(0x0004F00E)          # DX_MAP_LEVEL = 0 on soft reset
    a.jsr_abs_l(FN_INIT_EE)
    a.cmpi_w_abs_l(DX_EE_MAGIC_VAL, DX_EE_MAGIC_ADDR)
    a.bne_s("migrate")
    a.move_w_abs_l_dn(DX_EE_FLAGS_ADDR, 0)
    a.ori_w_dn(PHASE1_DEFAULT_FLAGS, 0)        # enforce always-on bits 5..8 ($01E0)
    a.move_w_dn_abs_l(0, DX_FLAGS_ADDR)
    a.bra_s("done")

    a.label("migrate")
    a.lea_abs_l(DX_EE_MAGIC_ADDR, 0)
    a.move_w_imm_an_post(DX_EE_MAGIC_VAL, 0)
    a.move_w_imm_an_post(PHASE1_DEFAULT_FLAGS, 0)
    a.move_w_imm_an_post(0xACE1, 0)
    a.move_w_imm_an_post(0xB33F, 0)
    a.move_w_imm_an_post(0xCAFE, 0)
    a.moveq(6, 0)  # clear 7 remaining words ($4BFF6..$4C003 = 14 B)
    a.label("clr_tail")
    a.clr_w_an_post(0)
    a.dbra(0, "clr_tail")
    a.move_w_imm_abs_l(PHASE1_DEFAULT_FLAGS, DX_FLAGS_ADDR)
    a.jsr_abs_l(FN_WRITE_EE)

    a.label("done")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0])
    a.rts()
    return a.finish(128)


def assemble_dx_save_slot_seed() -> bytes:
    """$00C00380: Hook 6 — Store active 16-bit seed into cartcopy slot before Write_EE."""
    a = M68kAsm(SLOT_SAVE_SEED)
    a.move_l_dn_to_sp(0)       # save slot d0.l across MakeSave
    a.jsr_abs_l(FN_MAKE_SAVE)
    a.move_l_sp_to_dn(0)       # restore slot d0.l
    a.cmpi_l_dn(2, 0)
    a.bhi_s("sync_flags")      # ignore non-slot saves (SaveCont)
    a.add_w_dn_dn(0, 0)        # d0 = slot * 2
    a.lea_abs_l(DX_EE_SEED0_ADDR, 0)
    a.move_w_abs_l_an_idx(DX_ACTIVE_SEED, 0, 0)  # (0, a0, d0.w) = dx_active_seed
    # Also record active slot ptr in DX_ACTIVE_SLOT_PTR ($4F014) for OPT_ROGUELIKE wipe
    a.mulu_w_imm_dn(10, 0)     # (slot * 2) * 10 = slot * 20
    a.lea_abs_l(AVP_CARTCOPY_SLOT0, 0)
    a.adda_w_dn_an(0, 0)
    a.move_l_an_abs_l(0, 0x0004F014)
    a.label("sync_flags")
    a.move_w_imm_abs_l(DX_EE_MAGIC_VAL, DX_EE_MAGIC_ADDR)
    a.move_w_abs_l_abs_l(DX_FLAGS_ADDR, DX_EE_FLAGS_ADDR)
    a.jsr_abs_l(FN_WRITE_EE)
    a.rts()
    return a.finish(96)


def assemble_dx_init_active_seed() -> bytes:
    """$00C003E0: Hook 7 — Load slot seed or roll fresh New Game seed + capture stock vbcount."""
    a = M68kAsm(SLOT_INIT_SEED)
    a.movem_l_to_sp([0, 1], [0])
    a.clr_b_abs_l(DX_MENU_OPEN)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.clr_w_abs_l(0x0004F00E)          # DX_MAP_LEVEL = 0 on New Game / Load Game

    a.tst_w_abs_l(DX_STOCK_VBCOUNT)
    a.bne_s("have_vb")
    a.move_w_abs_l_abs_l(AVP_VBCOUNT, DX_STOCK_VBCOUNT)
    a.label("have_vb")

    a.move_l_abs_l_dn(AVP_SAVEGAME_PTR, 1)
    a.move_l_dn_abs_l(1, 0x0004F014)   # DX_ACTIVE_SLOT_PTR (survives retail $C404 clr.l $4BF70!)
    a.cmpi_l_dn(AVP_CARTCOPY_SLOT0, 1)
    a.bne_s("chk1")
    a.move_w_abs_l_dn(DX_EE_SEED0_ADDR, 0)
    a.bra_s("got_seed")

    a.label("chk1")
    a.cmpi_l_dn(AVP_CARTCOPY_SLOT1, 1)
    a.bne_s("chk2")
    a.move_w_abs_l_dn(DX_EE_SEED1_ADDR, 0)
    a.bra_s("got_seed")

    a.label("chk2")
    a.cmpi_l_dn(AVP_CARTCOPY_SLOT2, 1)
    a.bne_s("new_game")
    a.move_w_abs_l_dn(DX_EE_SEED2_ADDR, 0)
    a.bra_s("got_seed")

    a.label("new_game")
    a.move_w_abs_l_dn(REG_HC, 0)
    a.move_w_abs_l_dn(REG_VC, 1)
    a.eor_w_dn_dn(1, 0)
    a.move_w_abs_l_dn(AVP_VBL_LOW16, 1)
    a.eor_w_dn_dn(1, 0)

    a.label("got_seed")
    a.tst_w_dn(0)
    a.bne_s("nonzero")
    a.move_w_imm_dn(0xACE1, 0)
    a.label("nonzero")
    a.move_w_dn_abs_l(0, DX_ACTIVE_SEED)
    a.move_w_dn_abs_l(0, DX_RNG_STATE)
    a.move_w_dn_abs_l(0, AVP_PRNG_A)
    a.movem_l_from_sp([0, 1], [0])
    a.rts()
    return a.finish(160)


def assemble_dx_seed_level_rng() -> bytes:
    """$00C00480: Hook 8 — Deterministically seed native PRNG per sublevel in RAND_SET."""
    a = M68kAsm(SLOT_SEED_LEVEL)
    a.movem_l_to_sp([0, 1])
    a.move_w_abs_l_dn(DX_ACTIVE_SEED, 0)
    a.bne_s("s_ok")
    a.move_w_imm_dn(0xACE1, 0)
    a.label("s_ok")
    a.move_w_abs_l_dn(AVP_CUR_LEVEL, 1)
    a.mulu_w_imm_dn(0x1021, 1)
    a.eor_w_dn_dn(1, 0)
    a.bne_s("a_ok")
    a.move_w_imm_dn(0xACE1, 0)
    a.label("a_ok")
    a.move_w_dn_abs_l(0, AVP_PRNG_A)
    a.eori_w_dn(0xACE1, 0)
    a.add_w_abs_l_dn(AVP_CUR_LEVEL, 0)
    a.bne_s("b_ok")
    a.move_w_imm_dn(0xACE1, 0)
    a.label("b_ok")
    a.move_w_dn_abs_l(0, AVP_PRNG_B)
    a.clr_w_abs_l(0x0004F00C)              # DX_SPAWN_TRIES = 0 for fresh RAND_SET
    a.jsr_abs_l(0x00C01800)                # dx_randomizer_floor (no-op if OPT_RANDOMIZER OFF)
    a.movem_l_from_sp([0, 1])
    a.move_w_abs_l_dn(AVP_PLAYER_TYPE, 5)  # displaced instruction from $0153FA
    a.rts()
    return a.finish(96)


def assemble_dx_options_menu(str_addrs: dict[str, int]) -> bytes:
    """$00C00500: Hook 9 — In-game DX Options Menu (*) + live PERF_FRAME_CAP."""
    a = M68kAsm(SLOT_OPTIONS_MENU)
    a.movem_l_to_sp([0, 1, 2, 3, 4], [0, 1, 2])

    # 1. Ensure dx_stock_vbcount is captured, then apply PERF_FRAME_CAP (bits 11-12 of dx_flags)
    a.tst_w_abs_l(DX_STOCK_VBCOUNT)
    a.bne_s("cap_apply")
    a.move_w_abs_l_abs_l(AVP_VBCOUNT, DX_STOCK_VBCOUNT)

    a.label("cap_apply")
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)           # d0 = 0..3
    a.bne_s("cap_chk1")
    a.move_w_abs_l_abs_l(DX_STOCK_VBCOUNT, AVP_VBCOUNT)
    a.bra_s("cap_done")
    a.label("cap_chk1")
    a.cmpi_w_dn(1, 0)
    a.bne_s("cap_chk2")
    a.move_w_imm_abs_l(5, AVP_VBCOUNT)   # 15 FPS NTSC
    a.bra_s("cap_done")
    a.label("cap_chk2")
    a.cmpi_w_dn(2, 0)
    a.bne_s("cap_uncap")
    a.move_w_imm_abs_l(4, AVP_VBCOUNT)   # 20 FPS NTSC
    a.bra_s("cap_done")
    a.label("cap_uncap")
    a.move_w_imm_abs_l(2, AVP_VBCOUNT)   # Uncapped (60 Hz)
    a.label("cap_done")

    # 2. Check if DX Options Menu is currently open
    a.tst_b_abs_l(DX_MENU_OPEN)
    a.bne_w("menu_is_open")

    # Menu closed: check Keypad * newly pressed ($2EE61 bit 0 == 0) AND # not held ($2EE6B bit 0 != 0)
    a.btst_imm_abs_l(0, AVP_JOY_EDGE_B1)
    a.bne_s("run_normal")
    a.btst_imm_abs_l(0, AVP_JOY_HELD_B3)
    a.beq_s("run_normal")

    # Open DX Options Menu!
    a.move_b_imm_abs_l(1, DX_MENU_OPEN)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.bset_imm_abs_l(0, AVP_JOY_EDGE_B1)  # consume * edge
    # Ensure dx_menu_idx lands on a row valid for the current character (step forward if hidden)
    a.move_b_abs_l_dn(DX_MENU_IDX, 0)
    a.andi_w_dn(0xFF, 0)
    a.bra_w("open_validate")

    a.label("run_normal")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.jsr_abs_l(FN_PLAYER_LOGIC)
    a.jsr_abs_l(FN_AMP_UPDATE)
    a.rts()

    # 3. Menu is open: poll joypad first so edges & *+# soft reset stay live!
    a.label("menu_is_open")
    a.jsr_abs_l(FN_POLL_JOY)

    # Check close: (* edge AND # not held) OR C edge ($2EE62 bit 5 == 0)
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B2)
    a.beq_s("close_menu")
    a.btst_imm_abs_l(0, AVP_JOY_EDGE_B1)
    a.bne_s("chk_up")
    a.btst_imm_abs_l(0, AVP_JOY_HELD_B3)
    a.beq_s("chk_up")  # *+# held -> let soft reset happen

    a.label("close_menu")
    a.clr_b_abs_l(DX_MENU_OPEN)
    a.bset_imm_abs_l(0, AVP_JOY_EDGE_B1)  # consume * edge so next frame won't re-open
    a.clr_l_abs_l(AVP_NEW_MESSAGE)
    a.clr_l_abs_l(AVP_MSG_INFO)
    a.tst_b_abs_l(DX_MENU_DIRTY)
    a.beq_s("menu_exit")
    a.clr_b_abs_l(DX_MENU_DIRTY)
    a.move_w_imm_abs_l(DX_EE_MAGIC_VAL, DX_EE_MAGIC_ADDR)
    a.move_w_abs_l_abs_l(DX_FLAGS_ADDR, DX_EE_FLAGS_ADDR)
    a.jsr_abs_l(FN_WRITE_EE)
    a.label("menu_exit")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.rts()

    # Up ($2EE61 bit 4 == 0): decrement dx_menu_idx (wrap 0 -> 4), skipping character-hidden rows
    a.label("chk_up")
    a.btst_imm_abs_l(4, AVP_JOY_EDGE_B1)
    a.bne_s("chk_down")
    a.move_b_abs_l_dn(DX_MENU_IDX, 0)
    a.andi_w_dn(0xFF, 0)
    a.label("up_step")
    a.tst_w_dn(0)
    a.bne_s("up_dec")
    a.moveq(5, 0)
    a.label("up_dec")
    a.subq_w_dn(1, 0)
    # Skip Row 1 (DX HONOR) if not Predator ($2F1DA != 8)
    a.cmpi_w_dn(1, 0)
    a.bne_s("up_chk2")
    a.cmpi_w_abs_l(8, AVP_PLAYER_TYPE)
    a.bne_s("up_step")
    a.label("up_chk2")
    # Skip Row 2 (1BTN CYC) if Alien ($2F1DA == 4)
    a.cmpi_w_dn(2, 0)
    a.bne_s("up_store")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.beq_s("up_step")
    a.label("up_store")
    a.move_b_dn_abs_l(0, DX_MENU_IDX)
    a.bra_w("draw_banner")

    # Down ($2EE61 bit 5 == 0): increment dx_menu_idx (wrap 4 -> 0), skipping character-hidden rows
    a.label("chk_down")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B1)
    a.bne_s("chk_toggle")
    a.move_b_abs_l_dn(DX_MENU_IDX, 0)
    a.andi_w_dn(0xFF, 0)
    a.label("dn_step")
    a.addq_w_dn(1, 0)
    a.cmpi_w_dn(5, 0)
    a.bne_s("open_validate")
    a.moveq(0, 0)
    a.label("open_validate")
    # Skip Row 1 (DX HONOR) if not Predator ($2F1DA != 8)
    a.cmpi_w_dn(1, 0)
    a.bne_s("dn_chk2")
    a.cmpi_w_abs_l(8, AVP_PLAYER_TYPE)
    a.bne_s("dn_step")
    a.label("dn_chk2")
    # Skip Row 2 (1BTN CYC) if Alien ($2F1DA == 4)
    a.cmpi_w_dn(2, 0)
    a.bne_s("dn_store")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.beq_s("dn_step")
    a.label("dn_store")
    a.move_b_dn_abs_l(0, DX_MENU_IDX)
    a.bra_w("draw_banner")

    # Toggle: Left ($2EE61 b6) | Right ($2EE61 b7) | A ($2EE60 b5) | B ($2EE60 b1)
    a.label("chk_toggle")
    a.btst_imm_abs_l(6, AVP_JOY_EDGE_B1)
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(7, AVP_JOY_EDGE_B1)
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B0)
    a.beq_s("do_toggle")
    a.btst_imm_abs_l(1, AVP_JOY_EDGE_B0)
    a.bne_w("draw_banner")

    a.label("do_toggle")
    a.move_b_abs_l_dn(DX_MENU_IDX, 0)
    a.andi_w_dn(0xFF, 0)
    a.bne_s("tog_1")
    a.bchg_imm_abs_l(6, DX_FLAGS_LO)      # Row 0: OPT_ACID_NERF
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)
    a.bra_s("draw_banner")

    a.label("tog_1")
    a.cmpi_w_dn(1, 0)
    a.bne_s("tog_2")
    a.bchg_imm_abs_l(7, DX_FLAGS_LO)      # Row 1: OPT_DX_HONOR
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)
    a.bra_s("draw_banner")

    a.label("tog_2")
    a.cmpi_w_dn(2, 0)
    a.bne_s("tog_3")
    a.bchg_imm_abs_l(5, DX_FLAGS_LO)      # Row 2: OPT_CYCLE_BTN
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)
    a.bra_s("draw_banner")

    a.label("tog_3")
    a.cmpi_w_dn(3, 0)
    a.bne_s("draw_banner")                # Row 4 (SEED) is read-only
    # Cycle bits 11-12 (PERF_FRAME_CAP): extract, +1, &3, shift back
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 1)
    a.lsr_w_imm_dn(8, 1)
    a.lsr_w_imm_dn(3, 1)
    a.addq_w_dn(1, 1)
    a.andi_w_dn(3, 1)
    a.lsl_w_imm_dn(8, 1)
    a.lsl_w_imm_dn(3, 1)
    a.andi_w_abs_l(0xE7FF, DX_FLAGS_ADDR)
    a.or_w_dn_abs_l(1, DX_FLAGS_ADDR)
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)

    # 4. Build 24-byte HUD message struct at $0004F020 and queue it to $00039834
    a.label("draw_banner")
    a.move_b_abs_l_dn(DX_MENU_IDX, 0)
    a.andi_w_dn(0xFF, 0)
    a.bne_s("str_1")
    a.move_l_imm_dn(str_addrs["acid_on"], 2)
    a.btst_imm_abs_l(6, DX_FLAGS_LO)
    a.bne_w("write_msg")
    a.move_l_imm_dn(str_addrs["acid_off"], 2)
    a.bra_w("write_msg")

    a.label("str_1")
    a.cmpi_w_dn(1, 0)
    a.bne_s("str_2")
    a.move_l_imm_dn(str_addrs["honor_on"], 2)
    a.btst_imm_abs_l(7, DX_FLAGS_LO)
    a.bne_w("write_msg")
    a.move_l_imm_dn(str_addrs["honor_off"], 2)
    a.bra_w("write_msg")

    a.label("str_2")
    a.cmpi_w_dn(2, 0)
    a.bne_s("str_3")
    a.move_l_imm_dn(str_addrs["cyc_on"], 2)
    a.btst_imm_abs_l(5, DX_FLAGS_LO)
    a.bne_w("write_msg")
    a.move_l_imm_dn(str_addrs["cyc_off"], 2)
    a.bra_w("write_msg")

    a.label("str_3")
    a.cmpi_w_dn(3, 0)
    a.bne_s("str_4")
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 1)
    a.lsr_w_imm_dn(8, 1)
    a.lsr_w_imm_dn(3, 1)
    a.andi_w_dn(3, 1)
    a.move_l_imm_dn(str_addrs["cap_stock"], 2)
    a.tst_w_dn(1)
    a.beq_s("write_msg")
    a.move_l_imm_dn(str_addrs["cap_15"], 2)
    a.cmpi_w_dn(1, 1)
    a.beq_s("write_msg")
    a.move_l_imm_dn(str_addrs["cap_20"], 2)
    a.cmpi_w_dn(2, 1)
    a.beq_s("write_msg")
    a.move_l_imm_dn(str_addrs["cap_uncap"], 2)
    a.bra_s("write_msg")

    # Row 4: format "\x0ASEED: XXXX" into $0004F040
    a.label("str_4")
    a.lea_abs_l(DX_SEED_STR_BUF, 0)
    a.move_b_imm_an_post(10, 0)          # Pascal length = 10
    a.move_b_imm_an_post(ord("S"), 0)
    a.move_b_imm_an_post(ord("E"), 0)
    a.move_b_imm_an_post(ord("E"), 0)
    a.move_b_imm_an_post(ord("D"), 0)
    a.move_b_imm_an_post(ord(":"), 0)
    a.move_b_imm_an_post(ord(" "), 0)
    a.move_w_abs_l_dn(DX_ACTIVE_SEED, 1)
    a.lea_abs_l(str_addrs["hex_digits"], 1)
    a.moveq(3, 3)                        # 4 hex nibbles
    a.label("hex_loop")
    a.rol_w_imm_dn(4, 1)
    a.move_w_dn_dn(1, 2)
    a.andi_w_dn(0x0F, 2)
    a.move_b_an_idx_dn(1, 2, 2)          # d2.b = hex_digits[d2.w]
    a.move_b_dn_an_post(2, 0)
    a.dbra(3, "hex_loop")
    a.move_l_imm_dn(DX_SEED_STR_BUF, 2)

    a.label("write_msg")
    a.lea_abs_l(DX_HUD_MSG_STRUCT, 0)
    a.move_l_imm_an_post(0x00FF00FF, 0)  # step 0 info
    a.move_l_imm_an_post(str_addrs["title"], 0)
    a.move_l_dn_an_post(2, 0)            # line 2 = selected option string
    a.move_l_imm_an_post(str_addrs["help"], 0)
    a.move_l_imm_an_post(0x00FF0005, 0)  # step 1 hold
    a.move_l_imm_an_post(0x00000000, 0)  # terminator
    a.move_l_imm_abs_l(DX_HUD_MSG_STRUCT, AVP_NEW_MESSAGE)

    a.movem_l_from_sp([0, 1, 2, 3, 4], [0, 1, 2])
    a.rts()
    return a.finish(1024)


def assemble_dx_safe_spawn() -> bytes:
    """$00C00B00: Hook 10 — Always-on 15-tile safe spawn bubble around player in RAND_SET.

    Inputs at $015450: d2.w = candidate tile_x (0..63), d1.w = candidate tile_y (0..63).
    Output: CCR Z=1 if tile is valid & outside safe bubble; Z=0 to reject & retry.
    Fallback via dx_spawn_tries ($0004F00C.w): <64 tries -> 15-tile radius,
    64..127 -> 5-tile radius, >=128 -> accept any valid tile (hang-proof on tiny maps).
    Preserves all registers.
    """
    DX_SPAWN_TRIES = 0x0004F00C
    a = M68kAsm(SLOT_SAFE_SPAWN)
    a.tst_w_abs_l(AVP_AMP_PROXFLAG)
    a.bne_s("reject_already")         # retail tile check already rejected (Z=0)
    a.movem_l_to_sp([0, 3])

    # Determine active safe radius in d3.w based on retry count
    a.move_w_abs_l_dn(DX_SPAWN_TRIES, 0)
    a.cmpi_w_dn(128, 0)
    a.bge_s("accept")                 # >= 128 tries: accept any valid tile (hang-proof)
    a.moveq(15, 3)                    # default: 15-tile safe radius (31x31 box)
    a.cmpi_w_dn(64, 0)
    a.blt_s("chk_dist")
    a.moveq(5, 3)                     # fallback: 5-tile safe radius on small maps

    a.label("chk_dist")
    # |d2.w - player_tile_x| > d3.w -> safe!
    a.move_w_dn_dn(2, 0)
    a.sub_w_abs_l_dn(AVP_X_POS_TILE, 0)
    a.bpl_s("dx_pos")
    a.neg_w_dn(0)
    a.label("dx_pos")
    a.cmp_w_dn_dn(3, 0)               # d0 - d3 > 0?
    a.bgt_s("accept")
    # |d1.w - player_tile_y| > d3.w -> safe!
    a.move_w_dn_dn(1, 0)
    a.sub_w_abs_l_dn(AVP_Y_POS_TILE, 0)
    a.bpl_s("dy_pos")
    a.neg_w_dn(0)
    a.label("dy_pos")
    a.cmp_w_dn_dn(3, 0)               # d0 - d3 > 0?
    a.bgt_s("accept")

    # Too close: increment retry counter and reject!
    a.addq_w_abs_l(1, DX_SPAWN_TRIES)
    a.move_w_imm_abs_l(1, AVP_AMP_PROXFLAG)
    a.bra_s("done")

    a.label("accept")
    a.clr_w_abs_l(DX_SPAWN_TRIES)
    a.label("done")
    a.movem_l_from_sp([0, 3])
    a.tst_w_abs_l(AVP_AMP_PROXFLAG)   # sets Z=1 (accept) or Z=0 (reject)
    a.label("reject_already")
    a.rts()
    return a.finish(128)
