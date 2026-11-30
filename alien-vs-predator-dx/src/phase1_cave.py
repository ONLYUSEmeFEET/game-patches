"""Phase 1 68000 expansion cave encoder for Alien vs. Predator DX ($00C00000).

Implements the exact routines specified in `specs/phase1-proof-of-life.md` with
automatic label resolution, slot bounds checks, and Capstone 68000 disassembly
self-verification.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from m68k_asm import M68kAsm, verify_with_capstone

# Cave base & slot layout (must match specs/phase2a-eeprom-and-options.md §5)
CAVE_CPU_BASE = 0x00C00000
SLOT_BOOT_INIT = 0x00C00000        # 0x400000..0x4000FF (256 B)
SLOT_ACID_TICK = 0x00C00100        # 0x400100..0x40013F (64 B)
SLOT_PREDATOR_HONOR = 0x00C00140   # 0x400140..0x40019F (96 B)
SLOT_WEAPON_CYCLE = 0x00C001A0     # 0x4001A0..0x40021F (128 B)
SLOT_VISION_CYCLE = 0x00C00220     # 0x400220..0x4002BF (160 B)
SLOT_CRY_LUTS = 0x00C01000         # 0x401000..0x4015FF (1,536 B)

# Custom DRAM addresses ($0004F000..$0004F0FF)
DX_FLAGS_ADDR = 0x0004F000         # u16: $01E0 = bits 5,6,7,8 always ON
DX_FLAGS_LO = 0x0004F001           # low byte of big-endian u16 dx_flags
DX_ACID_TICK_ADDR = 0x0004F004     # u16: reserved (cleared at boot)
PHASE1_DEFAULT_FLAGS = 0x01E0      # OPT_CYCLE_BTN(5) | OPT_ACID_NERF(6) | OPT_DX_HONOR(7) | OPT_ALIEN_MAP(8)

# Retail DRAM addresses (confirmed in dram_008000.bin)
AVP_JOY_EDGE_LO = 0x0002EE63       # low byte of AVP_JOY_EDGE ($2EE60.l): bit 4=0, bit 2=6, bit 0=#
AVP_JOY_HELD_B1 = 0x0002EE69       # byte 1 of AVP_JOY_HELD ($2EE68.l): bit 0=* (bit 16 of u32)
AVP_CUR_WEAPNO = 0x0002F306        # u16
AVP_NEW_WEAPS = 0x0002F30A         # u8 owned weapon bitmask
AVP_NEW_WEAPNO = 0x0002F30C        # u16 pending weapon switch
AVP_MAX_WEAP = 0x0002F362          # u16 selectable weapon count (0..4)
AVP_PLAYER_ENERGY = 0x00030A6A     # u16
AVP_PRED_VIS_IDX = 0x00030A88      # u16 vision spectrum index (0,4,8,12,16)
AVP_PRED_VIS_TMR = 0x00030A8A      # u16 vision transition countdown timer
AVP_PRED_CLOAK = 0x00030A95        # u8 vision/cloak toggle (0=off, $FF=on)
AVP_PRED_VIS_STATE = 0x00030A96    # u8 vision state (0=off, 1=deactivating, 2=active)


@dataclass(frozen=True)
class DramHookSpec:
    label: str
    dram_addr: int
    expected: bytes
    replacement: bytes


PHASE1_DRAM_HOOKS: tuple[DramHookSpec, ...] = (
    DramHookSpec(
        label="hook_dram_acid_tick",
        dram_addr=0x000174DE,
        expected=bytes.fromhex("0479000300030A6A"),
        replacement=bytes.fromhex("4EB900C001004E71"),
    ),
    DramHookSpec(
        label="hook_dram_predator_honor",
        dram_addr=0x000173CC,
        expected=bytes.fromhex("0801000B67000012"),
        replacement=bytes.fromhex("4EF900C001404E71"),
    ),
    DramHookSpec(
        label="hook_dram_weapon_cycle",
        dram_addr=0x00010438,
        expected=bytes.fromhex("4A4567000012"),
        replacement=bytes.fromhex("4EF900C001A0"),
    ),
    DramHookSpec(
        label="hook_dram_predator_vision_cycle",
        dram_addr=0x000102E6,
        expected=bytes.fromhex("0800000966000008463900030A95"),
        replacement=bytes.fromhex("4EB900C002204E714E714E714E71"),
    ),
)


class M68kAsm:
    """Minimal, explicit Motorola 68000 big-endian assembler with short-branch fixups."""

    def __init__(self, base_addr: int) -> None:
        self.base_addr = base_addr
        self.buf = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple[int, str, str]] = []  # (offset, kind, label)

    @property
    def pc(self) -> int:
        return self.base_addr + len(self.buf)

    def label(self, name: str) -> None:
        if name in self.labels:
            raise ValueError(f"Duplicate label: {name}")
        self.labels[name] = self.pc

    def w(self, val: int) -> None:
        self.buf.extend(struct.pack(">H", val & 0xFFFF))

    def l(self, val: int) -> None:
        self.buf.extend(struct.pack(">I", val & 0xFFFFFFFF))

    def move_w_imm_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x33FC)
        self.w(imm)
        self.l(addr)

    def move_l_imm_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x23FC)
        self.l(imm)
        self.l(addr)

    def clr_w_abs_l(self, addr: int) -> None:
        self.w(0x4279)
        self.l(addr)

    def addq_w_abs_l(self, imm: int, addr: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5079 | (q << 9))
        self.l(addr)

    def subi_w_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0479)
        self.w(imm)
        self.l(addr)

    def btst_imm_abs_l(self, bit: int, addr: int) -> None:
        self.w(0x0839)
        self.w(bit)
        self.l(addr)

    def btst_imm_dn(self, bit: int, dn: int) -> None:
        self.w(0x0800 | dn)
        self.w(bit)

    def btst_dn_abs_l(self, dn: int, addr: int) -> None:
        self.w(0x0139 | (dn << 9))
        self.l(addr)

    def bclr_imm_dn(self, bit: int, dn: int) -> None:
        self.w(0x0880 | dn)
        self.w(bit)

    def tst_b_abs_l(self, addr: int) -> None:
        self.w(0x4A39)
        self.l(addr)

    def tst_w_abs_l(self, addr: int) -> None:
        self.w(0x4A79)
        self.l(addr)

    def cmpi_b_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0C39)
        self.w(imm & 0xFF)
        self.l(addr)

    def cmpi_w_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0C79)
        self.w(imm & 0xFFFF)
        self.l(addr)

    def not_b_abs_l(self, addr: int) -> None:
        self.w(0x4639)
        self.l(addr)

    def tst_w_dn(self, dn: int) -> None:
        self.w(0x4A40 | dn)

    def neg_l_dn(self, dn: int) -> None:
        self.w(0x4480 | dn)

    def asr_l_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE080 | (c << 9) | dn)

    def asl_l_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE180 | (c << 9) | dn)

    def move_w_abs_l_dn(self, addr: int, dn: int) -> None:
        self.w(0x3039 | (dn << 9))
        self.l(addr)

    def move_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x3000 | (dst << 9) | src)

    def moveq(self, imm: int, dn: int) -> None:
        self.w(0x7000 | (dn << 9) | (imm & 0xFF))

    def cmpi_w_dn(self, imm: int, dn: int) -> None:
        self.w(0x0C40 | dn)
        self.w(imm)

    def cmp_w_dn_dn(self, src: int, dst: int) -> None:
        """cmp.w src, dst (computes dst - src)."""
        self.w(0xB040 | (dst << 9) | src)

    def addq_w_dn(self, imm: int, dn: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5040 | (q << 9) | dn)

    def subq_w_dn(self, imm: int, dn: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5140 | (q << 9) | dn)

    def movem_l_to_sp(self, regs: list[int]) -> None:
        """movem.l dX-dY, -(a7) (predecrement mask: d0=bit15 .. d7=bit8)."""
        mask = 0
        for r in regs:
            mask |= 1 << (15 - r)
        self.w(0x48E7)
        self.w(mask)

    def movem_l_from_sp(self, regs: list[int]) -> None:
        """movem.l (a7)+, dX-dY (postincrement mask: d0=bit0 .. d7=bit7)."""
        mask = 0
        for r in regs:
            mask |= 1 << r
        self.w(0x4CDF)
        self.w(mask)

    def jmp_abs_l(self, addr: int) -> None:
        self.w(0x4EF9)
        self.l(addr)

    def rts(self) -> None:
        self.w(0x4E75)

    def _bcc_s(self, opcode_hi: int, target: str) -> None:
        self.fixups.append((len(self.buf), "bcc_s", target))
        self.w(opcode_hi)

    def bra_s(self, target: str) -> None:
        self._bcc_s(0x6000, target)

    def beq_s(self, target: str) -> None:
        self._bcc_s(0x6700, target)

    def bne_s(self, target: str) -> None:
        self._bcc_s(0x6600, target)

    def ble_s(self, target: str) -> None:
        self._bcc_s(0x6F00, target)

    def dbra(self, dn: int, target: str) -> None:
        self.w(0x51C8 | dn)
        self.fixups.append((len(self.buf), "disp16", target))
        self.w(0x0000)

    def finish(self, max_size: int) -> bytes:
        for off, kind, target in self.fixups:
            if target not in self.labels:
                raise ValueError(f"Undefined label: {target}")
            t_addr = self.labels[target]
            if kind == "bcc_s":
                disp = t_addr - (self.base_addr + off + 2)
                if disp == 0 or not (-128 <= disp <= 127) or (disp & 1):
                    raise ValueError(f"Short branch to '{target}' out of range: {disp}")
                self.buf[off + 1] = disp & 0xFF
            elif kind == "disp16":
                disp = t_addr - (self.base_addr + off)
                if not (-32768 <= disp <= 32767) or (disp & 1):
                    raise ValueError(f"16-bit disp to '{target}' out of range: {disp}")
                struct.pack_into(">h", self.buf, off, disp)
            else:
                raise ValueError(f"Unknown fixup kind: {kind}")

        if len(self.buf) > max_size:
            raise ValueError(
                f"Routine at ${self.base_addr:06X} is {len(self.buf)} B (exceeds {max_size} B slot)"
            )
        return bytes(self.buf)


def assemble_dx_boot_init() -> bytes:
    """$00C00000: Initialize DX RAM, patch Hooks 1-4 into DRAM, jump to $00008000."""
    a = M68kAsm(SLOT_BOOT_INIT)
    a.move_w_imm_abs_l(PHASE1_DEFAULT_FLAGS, DX_FLAGS_ADDR)
    a.clr_w_abs_l(DX_FLAGS_ADDR + 2)
    a.clr_w_abs_l(DX_ACID_TICK_ADDR)
    a.clr_w_abs_l(DX_ACID_TICK_ADDR + 2)

    # Emit exact DRAM writes for each declared Phase 1 DRAM hook
    for hook in PHASE1_DRAM_HOOKS:
        addr = hook.dram_addr
        data = hook.replacement
        pos = 0
        while pos + 4 <= len(data):
            val = struct.unpack_from(">I", data, pos)[0]
            a.move_l_imm_abs_l(val, addr + pos)
            pos += 4
        while pos + 2 <= len(data):
            val = struct.unpack_from(">H", data, pos)[0]
            a.move_w_imm_abs_l(val, addr + pos)
            pos += 2
        assert pos == len(data)

    a.jmp_abs_l(0x00008000)
    return a.finish(256)


def assemble_dx_acid_tick() -> bytes:
    """$00C00100: Hook 1 — Dead Alien acid pool nerf (1 HP/frame when OPT_ACID_NERF set)."""
    a = M68kAsm(SLOT_ACID_TICK)
    a.btst_imm_abs_l(6, DX_FLAGS_LO)
    a.beq_s("vanilla")
    a.subi_w_abs_l(1, AVP_PLAYER_ENERGY)
    a.rts()
    a.label("vanilla")
    a.subi_w_abs_l(3, AVP_PLAYER_ENERGY)
    a.rts()
    return a.finish(64)


def assemble_dx_predator_honor() -> bytes:
    """$00C00140: Hook 2 — Predator Honor Rebalance (OPT_DX_HONOR)."""
    a = M68kAsm(SLOT_PREDATOR_HONOR)
    a.btst_imm_abs_l(7, DX_FLAGS_LO)
    a.beq_s("vanilla")
    a.btst_imm_dn(11, 1)
    a.beq_s("done")
    a.btst_imm_dn(10, 1)
    a.bne_s("inv_melee")
    a.asr_l_imm_dn(2, 0)
    a.neg_l_dn(0)
    a.bra_s("done")
    a.label("inv_melee")
    a.asr_l_imm_dn(1, 0)
    a.bra_s("done")
    a.label("vanilla")
    a.btst_imm_dn(11, 1)
    a.beq_s("van_vis")
    a.neg_l_dn(0)
    a.btst_imm_dn(10, 1)
    a.bne_s("done")
    a.asl_l_imm_dn(1, 0)
    a.bra_s("done")
    a.label("van_vis")
    a.btst_imm_dn(10, 1)
    a.bne_s("done")
    a.asr_l_imm_dn(1, 0)
    a.label("done")
    a.jmp_abs_l(0x000173EE)
    return a.finish(96)


def assemble_dx_weapon_cycle() -> bytes:
    """$00C001A0: Hook 3 — 1-button Marine/Predator weapon cycling on Keypad 0."""
    a = M68kAsm(SLOT_WEAPON_CYCLE)
    a.tst_w_dn(5)
    a.bne_s("apply")
    a.btst_imm_abs_l(5, DX_FLAGS_LO)
    a.beq_s("none")
    a.btst_imm_abs_l(4, AVP_JOY_EDGE_LO)
    a.bne_s("none")
    a.movem_l_to_sp([1, 2, 3])
    a.move_w_abs_l_dn(AVP_MAX_WEAP, 3)
    a.cmpi_w_dn(1, 3)
    a.ble_s("pop_none")
    a.move_w_abs_l_dn(AVP_NEW_WEAPNO, 1)
    a.bne_s("have_cur")
    a.move_w_abs_l_dn(AVP_CUR_WEAPNO, 1)
    a.label("have_cur")
    a.move_w_dn_dn(3, 2)
    a.subq_w_dn(1, 2)
    a.label("next")
    a.addq_w_dn(1, 1)
    a.cmp_w_dn_dn(3, 1)
    a.ble_s("chk")
    a.moveq(1, 1)
    a.label("chk")
    a.btst_dn_abs_l(1, AVP_NEW_WEAPS)
    a.bne_s("found")
    a.dbra(2, "next")
    a.label("pop_none")
    a.movem_l_from_sp([1, 2, 3])
    a.label("none")
    a.jmp_abs_l(0x0001044E)
    a.label("found")
    a.move_w_dn_dn(1, 5)
    a.movem_l_from_sp([1, 2, 3])
    a.label("apply")
    a.jmp_abs_l(0x0001043E)
    return a.finish(128)


def assemble_dx_predator_vision_cycle() -> bytes:
    """$00C00220: Hook 4 — 1-button Predator vision cycle on Keypad # (OFF -> 5 modes -> OFF)."""
    a = M68kAsm(SLOT_VISION_CYCLE)
    a.btst_imm_dn(9, 0)
    a.bne_s("check_dx")
    a.not_b_abs_l(AVP_PRED_CLOAK)
    a.rts()
    a.label("check_dx")
    a.btst_imm_abs_l(5, DX_FLAGS_LO)
    a.beq_s("done")
    a.btst_imm_dn(0, 0)
    a.bne_s("done")
    a.btst_imm_abs_l(0, AVP_JOY_HELD_B1)
    a.beq_s("done")
    a.tst_b_abs_l(AVP_PRED_CLOAK)
    a.bne_s("active")
    # Vision currently OFF: wait until turn-off animation finishes ($30A96 == 0)
    a.tst_b_abs_l(AVP_PRED_VIS_STATE)
    a.bne_s("done")
    a.clr_w_abs_l(AVP_PRED_VIS_IDX)      # always start cleanly at Mode 1 ($08)
    a.not_b_abs_l(AVP_PRED_CLOAK)
    a.rts()
    a.label("active")
    # Vision currently ON: only advance/turn off when stable ($30A96 == 2, $30A8A == 0)
    a.cmpi_b_abs_l(2, AVP_PRED_VIS_STATE)
    a.bne_s("done")
    a.tst_w_abs_l(AVP_PRED_VIS_TMR)
    a.bne_s("done")
    a.cmpi_w_abs_l(0x0010, AVP_PRED_VIS_IDX)  # 5th/last mode ($10) wraps back to OFF
    a.bne_s("cycle_mode")
    a.not_b_abs_l(AVP_PRED_CLOAK)
    a.rts()
    a.label("cycle_mode")
    a.bclr_imm_dn(2, 0)
    a.label("done")
    a.rts()
    return a.finish(160)


def verify_with_capstone(routines: list[tuple[str, int, bytes]]) -> None:
    """Verify every assembled routine decodes cleanly byte-for-byte via Capstone."""
    from capstone import CS_ARCH_M68K, CS_MODE_M68K_000, Cs

    md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
    for name, base_addr, code in routines:
        decoded_len = 0
        for ins in md.disasm(code, base_addr):
            decoded_len += len(ins.bytes)
        if decoded_len != len(code):
            raise RuntimeError(
                f"Capstone decode mismatch in {name} @${base_addr:06X}: "
                f"decoded {decoded_len}/{len(code)} bytes"
            )
