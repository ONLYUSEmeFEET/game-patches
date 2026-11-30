"""Phase 2 Milestone 2C 68000 expansion routines (Randomizer, Permadeath & Live 3D Perf Modes).

Implements `specs/phase2c-modes-and-perf.md`:
  - Relocated DRAM patch table at $00C00B80 (all 18 DRAM hooks = 256 B exact)
  - Hook 15 ($0000C3D8 -> $00C00F80): dx_roguelike_death (wipe save slot in EEPROM on true death)
  - Hook 16 ($0000F846 -> $00C01600): dx_randomizer_corpses (softlock-proof seeded corpse/keycard shuffle)
  - $00C01800: dx_randomizer_floor (called from Hook 8 RAND_SET; seeded floor-pickup shuffle)
  - $00C01E00: 12-row contextual dx_options_menu_v2c (+ live PERF_COMPACT_VIEW & PERF_DRAW_DIST)
"""

from __future__ import annotations

import struct

from m68k_asm import M68kAsm
from phase1_cave import DX_FLAGS_ADDR, DX_FLAGS_LO, DramHookSpec
from phase2a_cave import (
    AVP_CARTCOPY_SLOT0,
    AVP_CARTCOPY_SLOT1,
    AVP_CARTCOPY_SLOT2,
    AVP_CUR_LEVEL,
    AVP_JOY_EDGE_B0,
    AVP_JOY_EDGE_B1,
    AVP_JOY_EDGE_B2,
    AVP_JOY_HELD_B3,
    AVP_MSG_INFO,
    AVP_NEW_MESSAGE,
    AVP_PLAYER_TYPE,
    AVP_SAVEGAME_PTR,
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
from phase2b_cave import (
    ALL_DRAM_HOOKS_V2B,
    DX_FLAGS_HI,
    SLOT_OPTIONS_V2,
)

# Phase 2C Cave Slots
SLOT_ROGUELIKE_DEATH = 0x00C00F80   # 0x400F80..0x400FFF (128 B)
SLOT_RAND_CORPSES = 0x00C01600      # 0x401600..0x4017FF (512 B)
SLOT_RAND_FLOOR = 0x00C01800        # 0x401800..0x4018FF (256 B)
SLOT_COMPACT_OP = 0x00C01900        # 0x401900..0x4019FF (256 B)

# Phase 2C Custom DRAM scratch ($0004F100..$0004F2FF)
DX_CORPSE_BUF = 0x0004F100          # 256 B: shuffled copy of active level's $30A30 corpse table
DX_FLOOR_LIST = 0x0004F200          # 256 B: up to 128 u16 floor-pickup object indices

# Retail DRAM addresses
AVP_DEAD_FLAG = 0x00030A60          # u16: $FFFF on player death, 0 on alive/victory/cocoon
AVP_CORPSE_PTR = 0x00030A30         # u32: pointer to active level's corpse drop table
AVP_OBJ_ARRAY_PTR = 0x0003E860      # u32: pointer to 48-byte level object array
AVP_OBJMAP = 0x00040AE0             # 64x64 u16 1-based object indices
AVP_ITEM_TABLE = 0x0002445E         # { u16 class, u16 param } indexed by obj->$2E
AVP_GAMEOVER_FLAG = 0x0002EF3C      # u32: cleared at $00C3D8

# Live GPU DRAM patch addresses (Tom GPU Mod1 — COMPACT VW)
GPU_ZBUF_START = 0x0001973C         # u16: $4004 (col 0) <-> $40FC (col 31 = $4004 + 31*8)
GPU_WALL_START_COL = 0x0001975A     # u16: $8C0E (moveq #0, r14) <-> $8FEE (moveq #31, r14)
GPU_WALL_END_COL = 0x000197BA       # u16: $0140 (320) <-> $0121 (289)
REG_JAG_BG = 0x00F00058             # u16: Jaguar BG color ($8800 = neutral CRY pure black)
DX_ACTIVE_SLOT_PTR = 0x0004F014     # u32: persistent active EEPROM slot ptr (survives $C404)

PHASE2C_DRAM_HOOKS: tuple[DramHookSpec, ...] = (
    DramHookSpec(
        label="hook_dram_roguelike_death",
        dram_addr=0x0000C3D8,
        expected=bytes.fromhex("42B90002EF3C"),
        replacement=bytes.fromhex("4EB900C00F80"),
    ),
    DramHookSpec(
        label="hook_dram_randomizer_corpses",
        dram_addr=0x0000F846,
        expected=bytes.fromhex("23C800030A30"),
        replacement=bytes.fromhex("4EB900C01600"),
    ),
    DramHookSpec(
        label="hook_dram_compact_op",
        dram_addr=0x0000D3E0,
        expected=bytes.fromhex("41F87D60C03CFFF8"),
        replacement=bytes.fromhex("4EB900C019004E71"),
    ),
)

ALL_DRAM_HOOKS_V2C: tuple[DramHookSpec, ...] = ALL_DRAM_HOOKS_V2B + PHASE2C_DRAM_HOOKS


def build_patch_table_v2c() -> bytes:
    """Build DRAM patch table at $00C01B00 for all 19 DRAM hooks (512 B slot)."""
    table = bytearray()
    for hook in ALL_DRAM_HOOKS_V2C:
        assert (len(hook.replacement) & 1) == 0
        words = len(hook.replacement) // 2
        table.extend(struct.pack(">IH", hook.dram_addr, words - 1))
        table.extend(hook.replacement)
    table.extend(struct.pack(">I", 0))
    if len(table) > 512:
        raise ValueError(f"Patch table ({len(table)} B) exceeds 512 B slot")
    return bytes(table)


def assemble_dx_roguelike_death() -> bytes:
    """$00C00F80: Hook 15 — Wipe active save slot in EEPROM on true death when OPT_ROGUELIKE ON."""
    a = M68kAsm(SLOT_ROGUELIKE_DEATH)
    a.movem_l_to_sp([0, 1, 2, 3, 4], [0])
    a.btst_imm_abs_l(2, DX_FLAGS_HI)            # bit 10 = OPT_ROGUELIKE
    a.beq_s("done")
    a.tst_w_abs_l(AVP_DEAD_FLAG)                # $30A60 != 0 -> true death (not victory/cocoon)
    a.beq_s("done")
    a.movea_l_abs_l_an(DX_ACTIVE_SLOT_PTR, 0)   # persistent slot ptr (survives retail $C404 clr.l $4BF70)
    a.cmpa_l_imm_an(AVP_CARTCOPY_SLOT0, 0)
    a.beq_s("wipe")
    a.cmpa_l_imm_an(AVP_CARTCOPY_SLOT1, 0)
    a.beq_s("wipe")
    a.cmpa_l_imm_an(AVP_CARTCOPY_SLOT2, 0)
    a.bne_s("done")

    a.label("wipe")
    a.moveq(4, 0)                               # 5 longs = 20 bytes
    a.label("wipe_loop")
    a.clr_l_an_post(0)
    a.dbra(0, "wipe_loop")
    a.clr_l_abs_l(DX_ACTIVE_SLOT_PTR)
    a.clr_l_abs_l(AVP_SAVEGAME_PTR)
    a.jsr_abs_l(FN_WRITE_EE)                    # flush wiped slot + checksum to 93C46 EEPROM

    a.label("done")
    a.movem_l_from_sp([0, 1, 2, 3, 4], [0])
    a.clr_w_abs_l(REG_JAG_BG)                   # restore BG=$0000 before RGB16 Game Over / Title
    a.clr_l_abs_l(AVP_GAMEOVER_FLAG)            # displaced instruction from $00C3D8
    a.rts()
    return a.finish(128)


def _emit_xorshift16(a: M68kAsm, state_dn: int, tmp_dn: int) -> None:
    """Emit in-place 16-bit Xorshift (shifts 7, 9, 8) on state_dn using tmp_dn."""
    # s ^= (s << 7)
    a.move_w_dn_dn(state_dn, tmp_dn)
    a.lsl_w_imm_dn(7, tmp_dn)
    a.eor_w_dn_dn(tmp_dn, state_dn)
    # s ^= (s >> 9) -> lsr #8; lsr #1
    a.move_w_dn_dn(state_dn, tmp_dn)
    a.lsr_w_imm_dn(8, tmp_dn)
    a.lsr_w_imm_dn(1, tmp_dn)
    a.eor_w_dn_dn(tmp_dn, state_dn)
    # s ^= (s << 8)
    a.move_w_dn_dn(state_dn, tmp_dn)
    a.lsl_w_imm_dn(8, tmp_dn)
    a.eor_w_dn_dn(tmp_dn, state_dn)


def assemble_dx_randomizer_corpses() -> bytes:
    """$00C01600: Hook 16 — Softlock-proof seeded corpse/keycard shuffle into $0004F100.

    When OPT_RANDOMIZER is ON:
      - Upgrades floor ammo IDs 12/15/16/25 in AVP_ITEM_TABLE ($2445E) to grant the
        actual Marine weapon + ammo (or ammo refill if already owned).
      - Upgrades ammo-only corpse drops (classes 12, 14, 17, 19) into seeded random
        Marine weapons + ammo (Shotgun/15, Pulse Rifle/60, Flamethrower/25, Smartgun/40).
      - Pins Level 3 entry[0] (Marine starting drop outside brig) to always be a seeded
        random Marine weapon + ammo.
    When OPT_RANDOMIZER is OFF:
      - Restores AVP_ITEM_TABLE ($2445E) to vanilla ammo-only classes.
    """
    a = M68kAsm(SLOT_RAND_CORPSES)
    a.btst_imm_abs_l(1, DX_FLAGS_HI)            # bit 9 = OPT_RANDOMIZER
    a.bne_s("do_rand")
    # Restore vanilla floor ammo classes in $2445E
    a.move_l_imm_abs_l(0x00130014, AVP_ITEM_TABLE + 12 * 4)   # id 12: Smartgun ammo (19, 20)
    a.move_w_imm_abs_l(0x0011, AVP_ITEM_TABLE + 15 * 4)       # id 15: Flame ammo (17)
    a.move_w_imm_abs_l(0x000E, AVP_ITEM_TABLE + 16 * 4)       # id 16: Pulse ammo (14)
    a.move_w_imm_abs_l(0x000C, AVP_ITEM_TABLE + 25 * 4)       # id 25: Shotgun ammo (12)
    a.move_l_an_abs_l(0, AVP_CORPSE_PTR)        # displaced instruction from $00F846
    a.rts()

    a.label("do_rand")
    # Upgrade floor ammo IDs 12/15/16/25 in $2445E to weapon + ammo (auto-refills if owned)
    a.move_l_imm_abs_l(0x00120028, AVP_ITEM_TABLE + 12 * 4)   # id 12: Smartgun (18, 40)
    a.move_w_imm_abs_l(0x0010, AVP_ITEM_TABLE + 15 * 4)       # id 15: Flamethrower (16, 25)
    a.move_w_imm_abs_l(0x000D, AVP_ITEM_TABLE + 16 * 4)       # id 16: Pulse Rifle (13, 60)
    a.move_w_imm_abs_l(0x000B, AVP_ITEM_TABLE + 25 * 4)       # id 25: Shotgun (11, 15)
    a.movem_l_to_sp([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3])
    # 1. Copy active level's table from (a0) to DX_CORPSE_BUF ($4F100), counting entries in d4 (max 31)
    a.lea_abs_l(DX_CORPSE_BUF, 1)
    a.moveq(0, 4)                               # d4 = count
    a.label("copy_loop")
    a.move_w_an_post_dn(0, 0)                   # tx (s16)
    a.bmi_s("copy_end")
    a.cmpi_w_dn(31, 4)
    a.bge_s("copy_end")
    a.move_w_dn_an_post(0, 1)                   # tx
    a.move_w_an_post_an_post(0, 1)              # ty
    a.move_w_an_post_an_post(0, 1)              # item_class
    a.move_w_an_post_an_post(0, 1)              # item_param
    a.addq_w_dn(1, 4)
    a.bra_s("copy_loop")

    a.label("copy_end")
    a.move_w_imm_an_post(0xFFFF, 1)             # -1 terminator
    a.move_l_imm_abs_l(DX_CORPSE_BUF, AVP_CORPSE_PTR)

    # Need >= 2 entries to shuffle
    a.cmpi_w_dn(2, 4)
    a.blt_w("done")

    # 2. Seed Xorshift16 in d5.w = (dx_active_seed ^ (level * $1021)) | 1
    a.move_w_abs_l_dn(DX_ACTIVE_SEED, 5)
    a.move_w_abs_l_dn(AVP_CUR_LEVEL, 0)
    a.mulu_w_imm_dn(0x1021, 0)
    a.eor_w_dn_dn(0, 5)
    a.bne_s("seed_ok")
    a.move_w_imm_dn(0xACE1, 5)
    a.label("seed_ok")

    # 2b. Convert ammo-only corpse drops (class 12/14/17/19) into seeded random Marine weapons + ammo
    a.lea_abs_l(DX_CORPSE_BUF, 2)
    a.move_w_dn_dn(4, 3)
    a.subq_w_dn(1, 3)                           # d3 = count - 1 for dbra
    a.label("upg_loop")
    a.move_w_disp_an_dn(4, 2, 0)                # d0 = entry.class
    a.cmpi_w_dn(12, 0)
    a.beq_s("upg_weap")
    a.cmpi_w_dn(14, 0)
    a.beq_s("upg_weap")
    a.cmpi_w_dn(17, 0)
    a.beq_s("upg_weap")
    a.cmpi_w_dn(19, 0)
    a.bne_s("upg_next")
    a.label("upg_weap")
    a.bsr_w("pick_weap")
    a.move_l_dn_disp_an(0, 4, 2)
    a.label("upg_next")
    a.addq_l_an(8, 2)
    a.dbra(3, "upg_loop")

    # 3. Fisher-Yates shuffle of (item_class, item_param) across non-keycard entries (class > 10)
    # Outer loop: i = count - 1 down to 1 (d4 = i)
    a.lea_abs_l(DX_CORPSE_BUF, 1)
    a.subq_w_dn(1, 4)
    a.label("fy_loop")
    a.tst_w_dn(4)
    a.ble_s("tier0_swap")
    # Check entry[i].class > 10
    a.move_w_dn_dn(4, 0)
    a.lsl_w_imm_dn(3, 0)                        # i * 8
    a.movea_l_an_an(1, 2)
    a.adda_w_dn_an(0, 2)                        # a2 = &buf[i]
    a.move_w_disp_an_dn(4, 2, 0)                # d0 = buf[i].class
    a.cmpi_w_dn(10, 0)
    a.bls_s("fy_next")                          # skip keycards (1..10)

    # Pick random j in 0..i using Xorshift16
    _emit_xorshift16(a, 5, 6)
    a.moveq(0, 0)
    a.move_w_dn_dn(5, 0)
    a.move_w_dn_dn(4, 3)
    a.addq_w_dn(1, 3)                           # divisor = i + 1
    a.divu_w_dn_dn(3, 0)
    a.swap_dn(0)                                # d0.w = j (0..i)
    # Pin Level 3 entry[0] (Marine starting weapon in front of brig) so it is never shuffled away
    a.tst_w_dn(0)
    a.bne_s("fy_j_ok")
    a.cmpi_w_abs_l(3, AVP_CUR_LEVEL)
    a.beq_s("fy_next")
    a.label("fy_j_ok")
    a.lsl_w_imm_dn(3, 0)                        # j * 8
    a.movea_l_an_an(1, 3)
    a.adda_w_dn_an(0, 3)                        # a3 = &buf[j]
    a.move_w_disp_an_dn(4, 3, 0)                # d0 = buf[j].class
    a.cmpi_w_dn(10, 0)
    a.bls_s("fy_next")                          # don't swap with a keycard!

    # Swap u32 (class, param) at 4(a2) <-> 4(a3)
    a.move_l_disp_an_dn(4, 2, 0)
    a.move_l_disp_an_dn(4, 3, 3)
    a.move_l_dn_disp_an(3, 4, 2)
    a.move_l_dn_disp_an(0, 4, 3)

    a.label("fy_next")
    a.subq_w_dn(1, 4)
    a.bra_s("fy_loop")

    # 4. Level-specific guarantees:
    #    Level 3 (Marine start): entry[0] at (36,9) is ALWAYS a seeded random Marine weapon
    #      (Shotgun/15, Pulse Rifle/60, Flamethrower/25, or Smartgun/40).
    #    Level 14: 50% safe Tier-0 swap entry[20] <-> entry[21].
    a.label("tier0_swap")
    a.cmpi_w_abs_l(3, AVP_CUR_LEVEL)
    a.bne_s("chk_lvl14")
    a.bsr_w("pick_weap")
    a.move_l_dn_disp_an(0, 4, 1)                # buf[0].(class, param) = random Marine weapon
    a.bra_s("done")

    a.label("chk_lvl14")
    _emit_xorshift16(a, 5, 6)
    a.btst_imm_dn(0, 5)
    a.beq_s("done")
    a.cmpi_w_abs_l(14, AVP_CUR_LEVEL)
    a.bne_s("done")
    # entry[20] = +160, entry[21] = +168 -> payloads at +164 and +172
    a.move_l_disp_an_dn(164, 1, 0)
    a.move_l_disp_an_dn(172, 1, 3)
    a.move_l_dn_disp_an(3, 164, 1)
    a.move_l_dn_disp_an(0, 172, 1)

    a.label("done")
    a.movem_l_from_sp([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3])
    a.rts()

    # Local helper: steps Xorshift16 d5 (scratch d6), returns packed (class, param) in d0.l
    a.label("pick_weap")
    _emit_xorshift16(a, 5, 6)
    a.move_w_dn_dn(5, 0)
    a.andi_w_dn(3, 0)
    a.bne_s("mw_1")
    a.move_l_imm_dn(0x000B000F, 0)              # Shotgun (class 11, 15 shells)
    a.rts()
    a.label("mw_1")
    a.cmpi_w_dn(1, 0)
    a.bne_s("mw_2")
    a.move_l_imm_dn(0x000D003C, 0)              # Pulse Rifle (class 13, 60 rounds)
    a.rts()
    a.label("mw_2")
    a.cmpi_w_dn(2, 0)
    a.bne_s("mw_3")
    a.move_l_imm_dn(0x00100019, 0)              # Flamethrower (class 16, 25 fuel)
    a.rts()
    a.label("mw_3")
    a.move_l_imm_dn(0x00120028, 0)              # Smartgun (class 18, 40 rounds)
    a.rts()
    return a.finish(512)


def assemble_dx_randomizer_floor() -> bytes:
    """$00C01800: Called from Hook 8 (RAND_SET) — Seeded shuffle of floor pickups in AVP_OBJMAP."""
    a = M68kAsm(SLOT_RAND_FLOOR)
    a.btst_imm_abs_l(1, DX_FLAGS_HI)            # bit 9 = OPT_RANDOMIZER
    a.bne_s("do_floor")
    a.rts()

    a.label("do_floor")
    a.movem_l_to_sp([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5])
    a.movea_l_abs_l_an(AVP_OBJ_ARRAY_PTR, 3)    # a3 = *(u32*)$3E860 (object array base)
    a.tst_l_an(3)
    a.beq_w("done")
    a.lea_abs_l(AVP_OBJMAP, 0)                  # a0 = AVP_OBJMAP
    a.lea_abs_l(AVP_ITEM_TABLE, 4)              # a4 = $2445E item table
    a.lea_abs_l(DX_FLOOR_LIST, 1)               # a1 = collected 1-based object index list
    a.moveq(0, 4)                               # d4 = count (max 128)
    a.move_w_imm_dn(4095, 2)                    # 64 * 64 - 1 cells

    # 1. Collect all floor pickup object indices (item_class > 10 && != $FFFF)
    a.label("scan_loop")
    a.move_w_an_post_dn(0, 0)                   # d0.w = 1-based object index
    a.beq_s("scan_next")
    a.cmpi_w_dn(128, 4)
    a.bge_s("scan_done")
    a.move_w_dn_dn(0, 1)
    a.subq_w_dn(1, 1)
    a.mulu_w_imm_dn(0x30, 1)                    # (idx - 1) * 48
    a.movea_l_an_an(3, 2)
    a.adda_l_dn_an(1, 2)                        # a2 = &objects[idx - 1]
    a.move_w_disp_an_dn(0x2E, 2, 1)             # d1.w = item_id
    a.cmpi_w_dn(48, 1)
    a.bhs_s("scan_next")                        # bounds guard on $2445E table
    a.lsl_w_imm_dn(2, 1)                        # * 4 bytes
    a.move_w_an_idx_dn(4, 1, 1)                 # d1.w = item_class
    a.cmpi_w_dn(10, 1)
    a.bls_s("scan_next")                        # skip empty (0) and keycards (1..10)
    a.cmpi_w_dn(0xFFFF, 1)
    a.beq_s("scan_next")                        # skip corpses/lockers ($FFFF)
    a.move_w_dn_an_post(0, 1)                   # store 1-based object index in DX_FLOOR_LIST
    a.addq_w_dn(1, 4)
    a.label("scan_next")
    a.dbra(2, "scan_loop")

    a.label("scan_done")
    a.cmpi_w_dn(2, 4)
    a.blt_w("done")

    # 2. Seed Xorshift16 in d5.w = (dx_active_seed ^ (level * $1337)) | 1
    a.move_w_abs_l_dn(DX_ACTIVE_SEED, 5)
    a.move_w_abs_l_dn(AVP_CUR_LEVEL, 0)
    a.mulu_w_imm_dn(0x1337, 0)
    a.eor_w_dn_dn(0, 5)
    a.bne_s("fseed_ok")
    a.move_w_imm_dn(0xB33F, 5)
    a.label("fseed_ok")

    # 3. Fisher-Yates shuffle of obj->$2E (item_id) across DX_FLOOR_LIST[0..count-1]
    a.lea_abs_l(DX_FLOOR_LIST, 1)
    a.subq_w_dn(1, 4)                           # d4 = i (count - 1 down to 1)
    a.label("ffy_loop")
    a.tst_w_dn(4)
    a.ble_s("done")
    _emit_xorshift16(a, 5, 6)
    a.moveq(0, 0)
    a.move_w_dn_dn(5, 0)
    a.move_w_dn_dn(4, 2)
    a.addq_w_dn(1, 2)
    a.divu_w_dn_dn(2, 0)
    a.swap_dn(0)                                # d0.w = j (0..i)

    # a2 = &objects[list[i] - 1]
    a.move_w_dn_dn(4, 2)
    a.add_w_dn_dn(2, 2)                         # i * 2
    a.move_w_an_idx_dn(1, 2, 2)                 # list[i]
    a.subq_w_dn(1, 2)
    a.mulu_w_imm_dn(0x30, 2)
    a.movea_l_an_an(3, 2)
    a.adda_l_dn_an(2, 2)

    # a5 = &objects[list[j] - 1]
    a.add_w_dn_dn(0, 0)                         # j * 2
    a.move_w_an_idx_dn(1, 0, 0)                 # list[j]
    a.subq_w_dn(1, 0)
    a.mulu_w_imm_dn(0x30, 0)
    a.movea_l_an_an(3, 5)
    a.adda_l_dn_an(0, 5)

    # Swap $2E(a2).w <-> $2E(a5).w
    a.move_w_disp_an_dn(0x2E, 2, 0)
    a.move_w_disp_an_dn(0x2E, 5, 2)
    a.move_w_dn_disp_an(2, 0x2E, 2)
    a.move_w_dn_disp_an(0, 0x2E, 5)

    a.subq_w_dn(1, 4)
    a.bra_s("ffy_loop")

    a.label("done")
    a.movem_l_from_sp([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5])
    a.rts()
    return a.finish(256)


def assemble_dx_compact_op_hook() -> bytes:
    """$00C01900: Hook 17 ($00D3E0) — Narrow 3D viewport OP object to 256 px (IWIDTH=64, XPOS=32, DATA+64)
    when PERF_COMPACT_VIEW is ON, yielding pure hardware black sidebars and 20% less OP bus traffic.
    """
    a = M68kAsm(SLOT_COMPACT_OP)
    a.move_l_dn_to_sp(1)
    a.lea_abs_l(0x00007D60, 0)                  # a0 = 3D viewport OP Bitmap Object template ($7D60)
    a.btst_imm_abs_l(6, DX_FLAGS_HI)            # bit 14 = PERF_COMPACT_VIEW?
    a.beq_s("full_vw")

    # Compact 256-px view: DATA += 64 (+32 px), IWIDTH = 64 (bits 0..5 of $7D68 = 4), XPOS = 32
    a.addi_l_dn(64, 0)                          # d0 += 64 (still 8-byte phrase aligned)
    a.move_l_disp_an_dn(8, 0, 1)
    a.andi_l_dn(0xFFFFFFC0, 1)
    a.ori_l_dn(4, 1)                            # IWIDTH = 4 << 4 = 64 phrases (256 px)
    a.move_l_dn_disp_an(1, 8, 0)
    a.move_l_disp_an_dn(12, 0, 1)
    a.andi_l_dn(0xFFFFF000, 1)
    a.ori_l_dn(32, 1)                           # XPOS = 32 (32-px pure black bars left & right)
    a.move_l_dn_disp_an(1, 12, 0)
    a.bra_s("done")

    a.label("full_vw")
    # Vanilla 320-px view: IWIDTH = 80 (bits 0..5 of $7D68 = 5), XPOS = 0
    a.move_l_disp_an_dn(8, 0, 1)
    a.andi_l_dn(0xFFFFFFC0, 1)
    a.ori_l_dn(5, 1)                            # IWIDTH = 5 << 4 = 80 phrases (320 px)
    a.move_l_dn_disp_an(1, 8, 0)
    a.move_l_disp_an_dn(12, 0, 1)
    a.andi_l_dn(0xFFFFF000, 1)                  # XPOS = 0
    a.move_l_dn_disp_an(1, 12, 0)

    a.label("done")
    a.move_l_sp_to_dn(1)
    a.andi_b_dn(0xF8, 0)                        # displaced instruction from $00D3E4
    a.rts()
    return a.finish(256)


def build_menu_strings_v2c() -> tuple[bytes, dict[str, int]]:
    """Build Pascal-length-prefixed HUD strings at $00C00900 for all 12 DX Options rows."""
    entries = {
        "title": "DX OPTIONS",
        "help": "UD SEL LR TOG",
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
        "rand_on": "RANDOM: ON",
        "rand_off": "RANDOM: OFF",
        "perm_on": "PERMADEATH: ON",
        "perm_off": "PERMADEATH:OFF",
        "cap_stock": "CAP: STOCK",
        "cap_15": "CAP: 15 FPS",
        "cap_20": "CAP: 20 FPS",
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


def assemble_dx_options_menu_v2c(str_addrs: dict[str, int]) -> bytes:
    """$00C01E00: 12-row contextual DX Options Menu (*) + live PERF_FRAME_CAP / COMPACT_VIEW / DRAW_DIST.

    Rows (0..11):
      0: ACID NERF (all)
      1: DX HONOR (Predator only)
      2: 1BTN CYC (Marine & Predator only)
      3: MAP MODE: FIX/ROT (all)
      4: FLOOR CLR (all)
      5: ALIEN MAP (Alien only)
      6: RANDOM (all)
      7: PERMADEATH (all)
      8: CAP (all)
      9: COMPACT VW (all)
      10: SHORT DIST (all)
      11: SEED (all, read-only)
    """
    NUM_ROWS = 11
    a = M68kAsm(SLOT_OPTIONS_V2)
    a.movem_l_to_sp([0, 1, 2, 3, 4], [0, 1, 2])

    # 1. Live PERF_FRAME_CAP (bits 11-12 -> AVP_VBCOUNT $0002EEA0)
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.bne_s("cap_not_stock")
    a.move_w_abs_l_abs_l(DX_STOCK_VBCOUNT, AVP_VBCOUNT)
    a.bra_s("perf_gpu")
    a.label("cap_not_stock")
    a.cmpi_w_dn(1, 0)
    a.bne_s("cap_not_15")
    a.move_w_imm_abs_l(5, AVP_VBCOUNT)
    a.bra_s("perf_gpu")
    a.label("cap_not_15")
    a.cmpi_w_dn(2, 0)
    a.bne_s("cap_uncap")
    a.move_w_imm_abs_l(4, AVP_VBCOUNT)
    a.bra_s("perf_gpu")
    a.label("cap_uncap")
    a.move_w_imm_abs_l(2, AVP_VBCOUNT)

    # 2. Live 3D GPU performance patch: PERF_COMPACT_VIEW (bit 14 -> $4F000 bit 6)
    #    320 cols (0..320, Z-buf $4004) vs 258 cols (31..289, Z-buf $40FC = $4004 + 31*8)
    #    Also sets Jaguar BG ($F00058) = $8800 (neutral CRY black) so Predator RMW HUD stays yellow!
    a.label("perf_gpu")
    a.btst_imm_abs_l(6, DX_FLAGS_HI)
    a.beq_s("vw_full")
    a.move_w_imm_abs_l(0x40FC, GPU_ZBUF_START)
    a.move_w_imm_abs_l(0x8FEE, GPU_WALL_START_COL)
    a.move_w_imm_abs_l(0x0121, GPU_WALL_END_COL)
    a.move_w_imm_abs_l(0x8800, REG_JAG_BG)
    a.bra_s("cap_done")
    a.label("vw_full")
    a.move_w_imm_abs_l(0x4004, GPU_ZBUF_START)
    a.move_w_imm_abs_l(0x8C0E, GPU_WALL_START_COL)
    a.move_w_imm_abs_l(0x0140, GPU_WALL_END_COL)
    a.clr_w_abs_l(REG_JAG_BG)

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
    a.bset_imm_abs_l(0, AVP_JOY_EDGE_B1)        # consume '*' edge

    a.tst_b_abs_l(DX_MENU_OPEN)
    a.bne_s("close_menu")
    a.move_b_imm_abs_l(1, DX_MENU_OPEN)
    a.clr_b_abs_l(DX_MENU_DIRTY)
    # Remember last DX_MENU_IDX; clamp to 0 only if out of bounds (>= NUM_ROWS)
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

    # 4. Menu navigation: Up (bit 20), Down (bit 21), B/C/Left/Right toggle
    a.label("menu_nav")
    a.moveq(0, 4)
    a.move_b_abs_l_dn(DX_MENU_IDX, 4)

    a.btst_imm_abs_l(4, AVP_JOY_EDGE_B1)        # Up
    a.bne_s("chk_down")
    a.label("up_step")
    a.subq_w_dn(1, 4)
    a.bpl_s("up_chk")
    a.moveq(NUM_ROWS - 1, 4)
    a.label("up_chk")
    a.cmpi_w_dn(1, 4)                           # DX HONOR: Predator (8) only
    a.bne_s("up_c2")
    a.cmpi_w_abs_l(8, AVP_PLAYER_TYPE)
    a.bne_s("up_step")
    a.label("up_c2")
    a.cmpi_w_dn(2, 4)                           # 1BTN CYC: skip Alien (4)
    a.bne_s("up_c5")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.beq_s("up_step")
    a.label("up_c5")
    a.cmpi_w_dn(5, 4)                           # ALIEN MAP: Alien (4) only
    a.bne_s("up_ok")
    a.cmpi_w_abs_l(4, AVP_PLAYER_TYPE)
    a.bne_s("up_step")
    a.label("up_ok")
    a.move_b_dn_abs_l(4, DX_MENU_IDX)
    a.bra_w("render_menu")

    a.label("chk_down")
    a.btst_imm_abs_l(5, AVP_JOY_EDGE_B1)        # Down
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
    toggles = (
        (0, 6, DX_FLAGS_LO, "t1"),
        (1, 7, DX_FLAGS_LO, "t2"),
        (2, 5, DX_FLAGS_LO, "t3"),
        (3, 2, DX_FLAGS_LO, "t4"),
        (4, 3, DX_FLAGS_LO, "t5"),
        (5, 0, DX_FLAGS_HI, "t6"),
        (6, 1, DX_FLAGS_HI, "t7"),
        (7, 2, DX_FLAGS_HI, "t8"),
    )
    for ridx, bit, baddr, nxt in toggles:
        if ridx == 0:
            a.tst_w_dn(4)
        else:
            a.cmpi_w_dn(ridx, 4)
        a.bne_s(nxt)
        a.bchg_imm_abs_l(bit, baddr)
        a.bra_w("mark_dirty")
        a.label(nxt)

    # Row 8: PERF_FRAME_CAP (bits 11-12)
    a.cmpi_w_dn(8, 4)
    a.bne_s("t9")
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

    # Row 9: PERF_COMPACT_VIEW (bit 14 -> $4F000 bit 6)
    a.label("t9")
    a.cmpi_w_dn(9, 4)
    a.bne_s("render_menu")                      # Row 10 (SEED) read-only
    a.bchg_imm_abs_l(6, DX_FLAGS_HI)

    a.label("mark_dirty")
    a.move_b_imm_abs_l(1, DX_MENU_DIRTY)

    # 5. Render selected row into 3-line HUD message struct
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
    _emit_bool_row(6, 1, DX_FLAGS_HI, "rand_on", "rand_off", "r7")
    _emit_bool_row(7, 2, DX_FLAGS_HI, "perm_on", "perm_off", "r8")

    # Row 8: CAP
    a.cmpi_w_dn(8, 4)
    a.bne_s("r9")
    a.move_w_abs_l_dn(DX_FLAGS_ADDR, 0)
    a.lsr_w_imm_dn(8, 0)
    a.lsr_w_imm_dn(3, 0)
    a.andi_w_dn(3, 0)
    a.move_l_imm_dn(str_addrs["cap_stock"], 2)
    a.tst_w_dn(0)
    a.beq_w("write_msg")
    a.move_l_imm_dn(str_addrs["cap_15"], 2)
    a.cmpi_w_dn(1, 0)
    a.beq_w("write_msg")
    a.move_l_imm_dn(str_addrs["cap_20"], 2)
    a.cmpi_w_dn(2, 0)
    a.beq_w("write_msg")
    a.move_l_imm_dn(str_addrs["cap_uncap"], 2)
    a.bra_w("write_msg")

    a.label("r9")
    _emit_bool_row(9, 6, DX_FLAGS_HI, "cmp_on", "cmp_off", "r10")

    # Row 10: SEED: XXXX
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
