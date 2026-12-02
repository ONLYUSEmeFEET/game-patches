"""Minimal, explicit Motorola 68000 big-endian assembler with Capstone verification."""

from __future__ import annotations

import struct


class M68kAsm:
    """Motorola 68000 big-endian emitter with automatic .s / .w branch & dbra fixups."""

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

    def raw(self, data: bytes) -> None:
        self.buf.extend(data)

    # --- Data movement ---
    def move_b_imm_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x13FC)
        self.w(imm & 0xFF)
        self.l(addr)

    def move_w_imm_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x33FC)
        self.w(imm & 0xFFFF)
        self.l(addr)

    def move_l_imm_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x23FC)
        self.l(imm)
        self.l(addr)

    def move_w_abs_l_abs_l(self, src: int, dst: int) -> None:
        self.w(0x33F9)
        self.l(src)
        self.l(dst)

    def move_b_abs_l_dn(self, addr: int, dn: int) -> None:
        self.w(0x1039 | (dn << 9))
        self.l(addr)

    def move_b_dn_abs_l(self, dn: int, addr: int) -> None:
        self.w(0x13C0 | dn)
        self.l(addr)

    def move_w_abs_l_dn(self, addr: int, dn: int) -> None:
        self.w(0x3039 | (dn << 9))
        self.l(addr)

    def move_w_dn_abs_l(self, dn: int, addr: int) -> None:
        self.w(0x33C0 | dn)
        self.l(addr)

    def move_l_abs_l_dn(self, addr: int, dn: int) -> None:
        self.w(0x2039 | (dn << 9))
        self.l(addr)

    def move_l_dn_abs_l(self, dn: int, addr: int) -> None:
        self.w(0x23C0 | dn)
        self.l(addr)

    def move_w_imm_dn(self, imm: int, dn: int) -> None:
        self.w(0x303C | (dn << 9))
        self.w(imm & 0xFFFF)

    def move_l_imm_dn(self, imm: int, dn: int) -> None:
        self.w(0x203C | (dn << 9))
        self.l(imm)

    def move_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x3000 | (dst << 9) | src)

    def move_l_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x2000 | (dst << 9) | src)

    def moveq(self, imm: int, dn: int) -> None:
        self.w(0x7000 | (dn << 9) | (imm & 0xFF))

    def lea_abs_l(self, addr: int, an: int) -> None:
        self.w(0x41F9 | (an << 9))
        self.l(addr)

    def lea_label(self, target: str, an: int) -> None:
        """lea target(pc), aN (16-bit PC-relative)."""
        self.w(0x41FA | (an << 9))
        self.fixups.append((len(self.buf), "disp16", target))
        self.w(0x0000)

    def move_w_abs_l_an_idx(self, src_abs: int, an: int, dn: int) -> None:
        """move.w src_abs.l, (0, aN, dN.w)"""
        self.w(0x31B9 | (an << 9))
        self.l(src_abs)
        self.w((dn << 12) | 0x0000)  # dN.w, disp8=0

    def move_l_an_idx_dn(self, an: int, idx_dn: int, dst_dn: int) -> None:
        """move.l (0, aN, idx_dn.w), dst_dn"""
        self.w(0x2030 | (dst_dn << 9) | an)
        self.w((idx_dn << 12) | 0x0000)

    def move_b_imm_an_post(self, imm: int, an: int) -> None:
        self.w(0x10FC | (an << 9))
        self.w(imm & 0xFF)

    def move_b_dn_an_post(self, dn: int, an: int) -> None:
        self.w(0x10C0 | (an << 9) | dn)

    def move_w_imm_an_post(self, imm: int, an: int) -> None:
        self.w(0x30FC | (an << 9))
        self.w(imm & 0xFFFF)

    def move_l_imm_an_post(self, imm: int, an: int) -> None:
        self.w(0x20FC | (an << 9))
        self.l(imm)

    def move_l_dn_an_post(self, dn: int, an: int) -> None:
        self.w(0x20C0 | (an << 9) | dn)

    def move_w_an_post_an_post(self, src_an: int, dst_an: int) -> None:
        self.w(0x30D8 | (dst_an << 9) | src_an)

    def move_l_an_post_an(self, src_an: int, dst_an: int) -> None:
        self.w(0x2058 | (dst_an << 9) | src_an)

    def move_w_an_post_dn(self, src_an: int, dst_dn: int) -> None:
        self.w(0x3018 | (dst_dn << 9) | src_an)

    def move_b_an_idx_dn(self, an: int, idx_dn: int, dst_dn: int) -> None:
        """move.b (0, aN, idx_dn.w), dst_dn"""
        self.w(0x1030 | (dst_dn << 9) | an)
        self.w((idx_dn << 12) | 0x0000)

    def move_l_dn_to_sp(self, dn: int) -> None:
        self.w(0x2F00 | dn)

    def move_l_sp_to_dn(self, dn: int) -> None:
        self.w(0x201F | (dn << 9))

    def move_w_dn_to_sp(self, dn: int) -> None:
        self.w(0x3F00 | dn)

    def move_w_sp_to_dn(self, dn: int) -> None:
        self.w(0x301F | (dn << 9))

    def move_l_an_to_sp(self, an: int) -> None:
        self.w(0x2F08 | an)

    def move_l_sp_to_an(self, an: int) -> None:
        self.w(0x205F | (an << 9))

    def movea_l_imm_an(self, imm: int, an: int) -> None:
        self.w(0x207C | (an << 9))
        self.l(imm)

    def movea_l_dn_an(self, dn: int, an: int) -> None:
        self.w(0x2040 | (an << 9) | dn)

    def movea_l_an_an(self, src_an: int, dst_an: int) -> None:
        self.w(0x2048 | (dst_an << 9) | src_an)

    def move_w_an_dn(self, an: int, dn: int) -> None:
        self.w(0x3010 | (dn << 9) | an)

    def move_l_an_dn(self, an: int, dn: int) -> None:
        self.w(0x2010 | (dn << 9) | an)

    def move_l_disp_an_dn(self, disp: int, an: int, dn: int) -> None:
        self.w(0x2028 | (dn << 9) | an)
        self.w(disp & 0xFFFF)

    def move_b_disp_an_dn(self, disp: int, an: int, dn: int) -> None:
        self.w(0x1028 | (dn << 9) | an)
        self.w(disp & 0xFFFF)

    def move_w_dn_an(self, dn: int, an: int) -> None:
        self.w(0x3080 | (an << 9) | dn)

    def move_w_dn_disp_an(self, dn: int, disp: int, an: int) -> None:
        self.w(0x3140 | (an << 9) | dn)
        self.w(disp & 0xFFFF)

    def move_l_dn_an(self, dn: int, an: int) -> None:
        self.w(0x2080 | (an << 9) | dn)

    def move_l_dn_disp_an(self, dn: int, disp: int, an: int) -> None:
        self.w(0x2140 | (an << 9) | dn)
        self.w(disp & 0xFFFF)

    def move_w_an_idx_dn(self, an: int, idx_dn: int, dst_dn: int) -> None:
        """move.w (0, aN, idx_dn.w), dst_dn"""
        self.w(0x3030 | (dst_dn << 9) | an)
        self.w((idx_dn << 12) | 0x0000)

    def move_b_an_idx_to_an(self, src_an: int, idx_dn: int, dst_an: int) -> None:
        """move.b (0, src_an, idx_dn.w), (dst_an)"""
        self.w(0x10B0 | (dst_an << 9) | src_an)
        self.w((idx_dn << 12) | 0x0000)

    def clr_l_an_post(self, an: int) -> None:
        self.w(0x4298 | an)

    def tst_b_disp_an(self, disp: int, an: int) -> None:
        self.w(0x4A28 | an)
        self.w(disp & 0xFFFF)

    def btst_dn_dn(self, bit_dn: int, val_dn: int) -> None:
        self.w(0x0100 | (bit_dn << 9) | val_dn)

    def movem_l_to_sp(self, d_regs: list[int], a_regs: list[int] | None = None) -> None:
        """movem.l regs, -(a7) (predecrement mask: d0=bit15..d7=bit8, a0=bit7..a7=bit0)."""
        mask = 0
        for r in d_regs:
            mask |= 1 << (15 - r)
        for r in (a_regs or []):
            mask |= 1 << (7 - r)
        self.w(0x48E7)
        self.w(mask)

    def movem_l_from_sp(self, d_regs: list[int], a_regs: list[int] | None = None) -> None:
        """movem.l (a7)+, regs (postincrement mask: d0=bit0..d7=bit7, a0=bit8..a7=bit15)."""
        mask = 0
        for r in d_regs:
            mask |= 1 << r
        for r in (a_regs or []):
            mask |= 1 << (8 + r)
        self.w(0x4CDF)
        self.w(mask)

    # --- Clear / Test / Bit ops ---
    def clr_b_abs_l(self, addr: int) -> None:
        self.w(0x4239)
        self.l(addr)

    def clr_w_abs_l(self, addr: int) -> None:
        self.w(0x4279)
        self.l(addr)

    def clr_l_abs_l(self, addr: int) -> None:
        self.w(0x42B9)
        self.l(addr)

    def clr_w_an_post(self, an: int) -> None:
        self.w(0x4258 | an)

    def tst_b_abs_l(self, addr: int) -> None:
        self.w(0x4A39)
        self.l(addr)

    def tst_w_abs_l(self, addr: int) -> None:
        self.w(0x4A79)
        self.l(addr)

    def tst_w_dn(self, dn: int) -> None:
        self.w(0x4A40 | dn)

    def tst_l_an(self, an: int) -> None:
        """cmpa.w #0, aN (sets Z if aN == 0)."""
        self.w(0xB0FC | (an << 9))
        self.w(0x0000)

    def not_b_abs_l(self, addr: int) -> None:
        self.w(0x4639)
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

    def bset_imm_abs_l(self, bit: int, addr: int) -> None:
        self.w(0x08F9)
        self.w(bit)
        self.l(addr)

    def bchg_imm_abs_l(self, bit: int, addr: int) -> None:
        self.w(0x0879)
        self.w(bit)
        self.l(addr)

    def bclr_imm_dn(self, bit: int, dn: int) -> None:
        self.w(0x0880 | dn)
        self.w(bit)

    def bclr_imm_abs_l(self, bit: int, addr: int) -> None:
        self.w(0x08B9)
        self.w(bit)
        self.l(addr)

    def ori_b_imm_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0039)
        self.w(imm & 0xFF)
        self.l(addr)

    # --- Arithmetic / Logic / Compare ---
    def addq_w_abs_l(self, imm: int, addr: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5079 | (q << 9))
        self.l(addr)

    def subi_w_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0479)
        self.w(imm & 0xFFFF)
        self.l(addr)

    def addq_w_dn(self, imm: int, dn: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5040 | (q << 9) | dn)

    def subq_w_dn(self, imm: int, dn: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5140 | (q << 9) | dn)

    def add_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0xD040 | (dst << 9) | src)

    def add_w_abs_l_dn(self, addr: int, dn: int) -> None:
        self.w(0xD079 | (dn << 9))
        self.l(addr)

    def sub_w_abs_l_dn(self, addr: int, dn: int) -> None:
        """sub.w addr.l, dN (dN -= *(u16*)addr)."""
        self.w(0x9079 | (dn << 9))
        self.l(addr)

    def neg_w_dn(self, dn: int) -> None:
        self.w(0x4440 | dn)

    def swap_dn(self, dn: int) -> None:
        self.w(0x4840 | dn)

    def ext_w_dn(self, dn: int) -> None:
        self.w(0x4880 | dn)

    def ext_l_dn(self, dn: int) -> None:
        self.w(0x48C0 | dn)

    def adda_w_dn_an(self, dn: int, an: int) -> None:
        self.w(0xD0C0 | (an << 9) | dn)

    def adda_w_imm_an(self, imm: int, an: int) -> None:
        self.w(0xD0FC | (an << 9))
        self.w(imm & 0xFFFF)

    def adda_l_imm_an(self, imm: int, an: int) -> None:
        self.w(0xD1FC | (an << 9))
        self.l(imm)

    def movea_l_abs_l_an(self, addr: int, an: int) -> None:
        self.w(0x2079 | (an << 9))
        self.l(addr)

    def move_l_an_abs_l(self, an: int, addr: int) -> None:
        self.w(0x23C8 | an)
        self.l(addr)

    def move_w_disp_an_dn(self, disp: int, an: int, dn: int) -> None:
        self.w(0x3028 | (dn << 9) | an)
        self.w(disp & 0xFFFF)

    def move_w_dn_an_post(self, dn: int, an: int) -> None:
        self.w(0x30C0 | (an << 9) | dn)

    def divu_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x80C0 | (dst << 9) | src)

    def adda_l_dn_an(self, dn: int, an: int) -> None:
        self.w(0xD1C0 | (an << 9) | dn)

    def addq_l_an(self, imm: int, an: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5088 | (q << 9) | an)

    def subq_b_abs_l(self, imm: int, addr: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5139 | (q << 9))
        self.l(addr)

    def addq_w_abs_l(self, imm: int, addr: int) -> None:
        assert 1 <= imm <= 8
        q = 0 if imm == 8 else imm
        self.w(0x5079 | (q << 9))
        self.l(addr)

    def clr_w_abs_l(self, addr: int) -> None:
        self.w(0x4279)
        self.l(addr)

    def clr_l_abs_w(self, addr_w: int) -> None:
        self.w(0x42B8)
        self.w(addr_w & 0xFFFF)

    def move_l_imm_abs_w(self, imm: int, addr_w: int) -> None:
        self.w(0x21FC)
        self.l(imm)
        self.w(addr_w & 0xFFFF)

    def move_l_abs_l_abs_w(self, src_l: int, dst_w: int) -> None:
        self.w(0x21F9)
        self.l(src_l)
        self.w(dst_w & 0xFFFF)

    def move_l_dn_abs_w(self, dn: int, dst_w: int) -> None:
        self.w(0x21C0 | dn)
        self.w(dst_w & 0xFFFF)

    def sub_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x9040 | (dst << 9) | src)

    def add_l_dn_dn(self, src: int, dst: int) -> None:
        self.w(0xD080 | (dst << 9) | src)

    def mulu_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0xC0C0 | (dst << 9) | src)

    def divu_w_imm_dn(self, imm: int, dn: int) -> None:
        self.w(0x80FC | (dn << 9))
        self.w(imm & 0xFFFF)

    def andi_b_dn(self, imm: int, dn: int) -> None:
        self.w(0x0200 | dn)
        self.w(imm & 0xFF)

    def andi_l_dn(self, imm: int, dn: int) -> None:
        self.w(0x0280 | dn)
        self.l(imm)

    def ori_w_dn(self, imm: int, dn: int) -> None:
        self.w(0x0040 | dn)
        self.w(imm & 0xFFFF)

    def ori_l_dn(self, imm: int, dn: int) -> None:
        self.w(0x0080 | dn)
        self.l(imm)

    def or_w_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x8040 | (dst << 9) | src)

    def or_l_dn_dn(self, src: int, dst: int) -> None:
        self.w(0x8080 | (dst << 9) | src)

    def lsl_l_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE188 | (c << 9) | dn)

    def lsr_l_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE088 | (c << 9) | dn)

    def cmpa_l_imm_an(self, imm: int, an: int) -> None:
        self.w(0xB1FC | (an << 9))
        self.l(imm)

    def cmp_w_abs_l_dn(self, addr: int, dn: int) -> None:
        self.w(0xB079 | (dn << 9))
        self.l(addr)

    def cmp_b_an_dn(self, an: int, dn: int) -> None:
        self.w(0xB010 | (dn << 9) | an)

    def cmp_b_dn_dn(self, src: int, dst: int) -> None:
        self.w(0xB000 | (dst << 9) | src)

    def addi_w_dn(self, imm: int, dn: int) -> None:
        self.w(0x0640 | dn)
        self.w(imm & 0xFFFF)

    def addi_l_dn(self, imm: int, dn: int) -> None:
        self.w(0x0680 | dn)
        self.l(imm)

    def eor_w_dn_dn(self, src: int, dst: int) -> None:
        """eor.w src, dst (dst ^= src)."""
        self.w(0xB140 | (src << 9) | dst)

    def eori_w_dn(self, imm: int, dn: int) -> None:
        self.w(0x0A40 | dn)
        self.w(imm & 0xFFFF)

    def andi_w_dn(self, imm: int, dn: int) -> None:
        self.w(0x0240 | dn)
        self.w(imm & 0xFFFF)

    def andi_w_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0279)
        self.w(imm & 0xFFFF)
        self.l(addr)

    def or_w_dn_abs_l(self, dn: int, addr: int) -> None:
        self.w(0x8179 | (dn << 9))
        self.l(addr)

    def mulu_w_imm_dn(self, imm: int, dn: int) -> None:
        self.w(0xC0FC | (dn << 9))
        self.w(imm & 0xFFFF)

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

    def lsr_w_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE048 | (c << 9) | dn)

    def lsl_w_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE148 | (c << 9) | dn)

    def rol_w_imm_dn(self, count: int, dn: int) -> None:
        assert 1 <= count <= 8
        c = 0 if count == 8 else count
        self.w(0xE158 | (c << 9) | dn)

    def cmpi_b_dn(self, imm: int, dn: int) -> None:
        self.w(0x0C00 | dn)
        self.w(imm & 0xFF)

    def cmpi_w_dn(self, imm: int, dn: int) -> None:
        self.w(0x0C40 | dn)
        self.w(imm & 0xFFFF)

    def cmpi_l_dn(self, imm: int, dn: int) -> None:
        self.w(0x0C80 | dn)
        self.l(imm)

    def cmpi_b_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0C39)
        self.w(imm & 0xFF)
        self.l(addr)

    def cmpi_w_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0C79)
        self.w(imm & 0xFFFF)
        self.l(addr)

    def cmpi_l_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x0CB9)
        self.l(imm)
        self.l(addr)

    def tst_l_abs_l(self, addr: int) -> None:
        self.w(0x4AB9)
        self.l(addr)

    def tst_l_dn(self, dn: int) -> None:
        self.w(0x4A80 | dn)

    def addi_l_abs_l(self, imm: int, addr: int) -> None:
        self.w(0x06B9)
        self.l(imm)
        self.l(addr)

    def cmp_w_dn_dn(self, src: int, dst: int) -> None:
        """cmp.w src, dst (computes dst - src)."""
        self.w(0xB040 | (dst << 9) | src)

    # --- Control flow ---
    def jsr_abs_l(self, addr: int) -> None:
        self.w(0x4EB9)
        self.l(addr)

    def jmp_abs_l(self, addr: int) -> None:
        self.w(0x4EF9)
        self.l(addr)

    def rts(self) -> None:
        self.w(0x4E75)

    def _bcc_s(self, opcode_hi: int, target: str) -> None:
        self.fixups.append((len(self.buf), "bcc_s", target))
        self.w(opcode_hi)

    def _bcc_w(self, opcode_hi: int, target: str) -> None:
        self.w(opcode_hi)
        self.fixups.append((len(self.buf), "disp16", target))
        self.w(0x0000)

    def bra_s(self, target: str) -> None:
        self._bcc_s(0x6000, target)

    def beq_s(self, target: str) -> None:
        self._bcc_s(0x6700, target)

    def bne_s(self, target: str) -> None:
        self._bcc_s(0x6600, target)

    def ble_s(self, target: str) -> None:
        self._bcc_s(0x6F00, target)

    def bhi_s(self, target: str) -> None:
        self._bcc_s(0x6200, target)

    def bls_s(self, target: str) -> None:
        self._bcc_s(0x6300, target)

    def bhs_s(self, target: str) -> None:
        self._bcc_s(0x6400, target)

    def bpl_s(self, target: str) -> None:
        self._bcc_s(0x6A00, target)

    def bgt_s(self, target: str) -> None:
        self._bcc_s(0x6E00, target)

    def bge_s(self, target: str) -> None:
        self._bcc_s(0x6C00, target)

    def blt_s(self, target: str) -> None:
        self._bcc_s(0x6D00, target)

    def bmi_s(self, target: str) -> None:
        self._bcc_s(0x6B00, target)

    def bcc_s(self, target: str) -> None:
        self._bcc_s(0x6400, target)

    def bcs_s(self, target: str) -> None:
        self._bcc_s(0x6500, target)

    def bge_w(self, target: str) -> None:
        self._bcc_w(0x6C00, target)

    def blt_w(self, target: str) -> None:
        self._bcc_w(0x6D00, target)

    def bmi_w(self, target: str) -> None:
        self._bcc_w(0x6B00, target)

    def bsr_w(self, target: str) -> None:
        self._bcc_w(0x6100, target)

    def bpl_w(self, target: str) -> None:
        self._bcc_w(0x6A00, target)

    def bra_w(self, target: str) -> None:
        self._bcc_w(0x6000, target)

    def beq_w(self, target: str) -> None:
        self._bcc_w(0x6700, target)

    def bne_w(self, target: str) -> None:
        self._bcc_w(0x6600, target)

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
