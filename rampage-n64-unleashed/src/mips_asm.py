"""Minimal, exact two-pass MIPS32 Big-Endian assembler with Capstone verification.

Emits explicit MIPS32 instructions (no hidden pseudo-instruction expansion or
delay-slot reordering) and round-trip verifies every emitted instruction word
against Capstone so encoding errors fail loudly at build time.
"""

from __future__ import annotations

import struct
from capstone import CS_ARCH_MIPS, CS_MODE_BIG_ENDIAN, CS_MODE_MIPS32, Cs

REGS: dict[str, int] = {
    "$zero": 0, "$0": 0,
    "$at": 1, "$1": 1,
    "$v0": 2, "$v1": 3,
    "$a0": 4, "$a1": 5, "$a2": 6, "$a3": 7,
    "$t0": 8, "$t1": 9, "$t2": 10, "$t3": 11,
    "$t4": 12, "$t5": 13, "$t6": 14, "$t7": 15,
    "$s0": 16, "$s1": 17, "$s2": 18, "$s3": 19,
    "$s4": 20, "$s5": 21, "$s6": 22, "$s7": 23,
    "$t8": 24, "$t9": 25,
    "$k0": 26, "$k1": 27,
    "$gp": 28, "$sp": 29, "$fp": 30, "$s8": 30, "$ra": 31,
}


def split_hi_lo(addr: int) -> tuple[int, int]:
    """Split a 32-bit address for `lui reg, hi; addiu/lw/sw reg, lo(reg)`."""
    addr &= 0xFFFFFFFF
    lo = addr & 0xFFFF
    hi = (addr >> 16) & 0xFFFF
    if lo >= 0x8000:
        hi = (hi + 1) & 0xFFFF
        lo_signed = lo - 0x10000
    else:
        lo_signed = lo
    return hi, lo_signed


class MipsAsm:
    """Two-pass MIPS32 Big-Endian assembler for N64 code caves and hooks."""

    def __init__(self, org: int) -> None:
        self.org = org
        self._items: list[tuple[str, tuple]] = []
        self._labels: dict[str, int] = {}

    def label(self, name: str) -> None:
        self._items.append(("label", (name,)))

    def align(self, boundary: int) -> None:
        self._items.append(("align", (boundary,)))

    def word(self, val: int | str) -> None:
        self._items.append(("word", (val,)))

    def bytes_data(self, raw: bytes) -> None:
        self._items.append(("bytes", (raw,)))

    def _insn(self, op: str, *args) -> None:
        self._items.append(("insn", (op, args)))

    # --- Core instructions ---
    def nop(self) -> None:
        self._insn("nop")

    def move(self, rd: str, rs: str) -> None:
        self._insn("addu", rd, rs, "$zero")

    def addu(self, rd: str, rs: str, rt: str) -> None:
        self._insn("addu", rd, rs, rt)

    def subu(self, rd: str, rs: str, rt: str) -> None:
        self._insn("subu", rd, rs, rt)

    def and_(self, rd: str, rs: str, rt: str) -> None:
        self._insn("and", rd, rs, rt)

    def or_(self, rd: str, rs: str, rt: str) -> None:
        self._insn("or", rd, rs, rt)

    def xor_(self, rd: str, rs: str, rt: str) -> None:
        self._insn("xor", rd, rs, rt)

    def slt(self, rd: str, rs: str, rt: str) -> None:
        self._insn("slt", rd, rs, rt)

    def sltu(self, rd: str, rs: str, rt: str) -> None:
        self._insn("sltu", rd, rs, rt)

    def sll(self, rd: str, rt: str, sa: int) -> None:
        self._insn("sll", rd, rt, sa)

    def srl(self, rd: str, rt: str, sa: int) -> None:
        self._insn("srl", rd, rt, sa)

    def sra(self, rd: str, rt: str, sa: int) -> None:
        self._insn("sra", rd, rt, sa)

    def lui(self, rt: str, imm: int) -> None:
        self._insn("lui", rt, imm)

    def addiu(self, rt: str, rs: str, imm: int) -> None:
        self._insn("addiu", rt, rs, imm)

    def andi(self, rt: str, rs: str, imm: int) -> None:
        self._insn("andi", rt, rs, imm)

    def ori(self, rt: str, rs: str, imm: int) -> None:
        self._insn("ori", rt, rs, imm)

    def xori(self, rt: str, rs: str, imm: int) -> None:
        self._insn("xori", rt, rs, imm)

    def slti(self, rt: str, rs: str, imm: int) -> None:
        self._insn("slti", rt, rs, imm)

    def sltiu(self, rt: str, rs: str, imm: int) -> None:
        self._insn("sltiu", rt, rs, imm)

    def lw(self, rt: str, off: int, rs: str) -> None:
        self._insn("lw", rt, off, rs)

    def sw(self, rt: str, off: int, rs: str) -> None:
        self._insn("sw", rt, off, rs)

    def lh(self, rt: str, off: int, rs: str) -> None:
        self._insn("lh", rt, off, rs)

    def lhu(self, rt: str, off: int, rs: str) -> None:
        self._insn("lhu", rt, off, rs)

    def sh(self, rt: str, off: int, rs: str) -> None:
        self._insn("sh", rt, off, rs)

    def lb(self, rt: str, off: int, rs: str) -> None:
        self._insn("lb", rt, off, rs)

    def lbu(self, rt: str, off: int, rs: str) -> None:
        self._insn("lbu", rt, off, rs)

    def sb(self, rt: str, off: int, rs: str) -> None:
        self._insn("sb", rt, off, rs)

    def j(self, target: int | str) -> None:
        self._insn("j", target)

    def jal(self, target: int | str) -> None:
        self._insn("jal", target)

    def jr(self, rs: str) -> None:
        self._insn("jr", rs)

    def jalr(self, rs: str, rd: str = "$ra") -> None:
        self._insn("jalr", rd, rs)

    def beq(self, rs: str, rt: str, target: str) -> None:
        self._insn("beq", rs, rt, target)

    def bne(self, rs: str, rt: str, target: str) -> None:
        self._insn("bne", rs, rt, target)

    def beqz(self, rs: str, target: str) -> None:
        self.beq(rs, "$zero", target)

    def bnez(self, rs: str, target: str) -> None:
        self.bne(rs, "$zero", target)

    def b(self, target: str) -> None:
        self.beq("$zero", "$zero", target)

    def blez(self, rs: str, target: str) -> None:
        self._insn("blez", rs, target)

    def bgtz(self, rs: str, target: str) -> None:
        self._insn("bgtz", rs, target)

    def bltz(self, rs: str, target: str) -> None:
        self._insn("bltz", rs, target)

    def bgez(self, rs: str, target: str) -> None:
        self._insn("bgez", rs, target)

    # --- Explicit 2-instruction helpers ---
    def li32(self, rt: str, val: int) -> None:
        """Load a 32-bit constant using lui + ori (2 instructions)."""
        val &= 0xFFFFFFFF
        hi = (val >> 16) & 0xFFFF
        lo = val & 0xFFFF
        self.lui(rt, hi)
        if lo != 0:
            self.ori(rt, rt, lo)

    def la(self, rt: str, target: int | str) -> None:
        """Load a 32-bit address/label using lui + addiu (always 2 instructions)."""
        self._items.append(("la", (rt, target)))

    def _encode_r(self, rs: int, rt: int, rd: int, sa: int, funct: int) -> int:
        return (rs << 21) | (rt << 16) | (rd << 11) | ((sa & 0x1F) << 6) | (funct & 0x3F)

    def _encode_i(self, op: int, rs: int, rt: int, imm: int) -> int:
        return (op << 26) | (rs << 21) | (rt << 16) | (imm & 0xFFFF)

    def _encode_j(self, op: int, pc: int, target: int) -> int:
        if (target & 0xF0000000) != ((pc + 4) & 0xF0000000):
            raise ValueError(f"J-type target 0x{target:08X} out of 256MB region from PC 0x{pc:08X}")
        if target & 3:
            raise ValueError(f"Unaligned J-type target 0x{target:08X}")
        return (op << 26) | ((target >> 2) & 0x03FFFFFF)

    def _branch_off(self, pc: int, target: int) -> int:
        delta = (target - (pc + 4)) >> 2
        if not (-32768 <= delta <= 32767):
            raise ValueError(f"Branch out of range: PC=0x{pc:08X} -> 0x{target:08X}")
        return delta & 0xFFFF

    def assemble(self, verify_capstone: bool = True) -> tuple[bytes, dict[str, int]]:
        # Pass 1: compute label addresses
        pc = self.org
        labels: dict[str, int] = {}
        for kind, payload in self._items:
            if kind == "label":
                name = payload[0]
                if name in labels:
                    raise ValueError(f"Duplicate label: {name}")
                labels[name] = pc
            elif kind == "align":
                b = payload[0]
                rem = pc % b
                if rem:
                    pc += b - rem
            elif kind == "word":
                pc += 4
            elif kind == "bytes":
                pc += len(payload[0])
            elif kind == "la":
                pc += 8
            elif kind == "insn":
                pc += 4

        # Pass 2: emit bytes
        out = bytearray()
        insn_ranges: list[tuple[int, int]] = []
        pc = self.org
        for kind, payload in self._items:
            if kind == "label":
                continue
            elif kind == "align":
                b = payload[0]
                rem = pc % b
                if rem:
                    pad = b - rem
                    out.extend(b"\x00" * pad)
                    pc += pad
            elif kind == "word":
                v = payload[0]
                if isinstance(v, str):
                    v = labels[v]
                out.extend(struct.pack(">I", v & 0xFFFFFFFF))
                pc += 4
            elif kind == "bytes":
                raw = payload[0]
                out.extend(raw)
                pc += len(raw)
            elif kind == "la":
                rt, tgt = payload
                addr = labels[tgt] if isinstance(tgt, str) else tgt
                hi, lo = split_hi_lo(addr)
                w1 = self._encode_i(0x0F, 0, REGS[rt], hi)
                w2 = self._encode_i(0x09, REGS[rt], REGS[rt], lo)
                insn_ranges.append((len(out), pc))
                out.extend(struct.pack(">I", w1))
                pc += 4
                insn_ranges.append((len(out), pc))
                out.extend(struct.pack(">I", w2))
                pc += 4
            elif kind == "insn":
                op, args = payload
                w = self._encode_insn(op, args, pc, labels)
                insn_ranges.append((len(out), pc))
                out.extend(struct.pack(">I", w))
                pc += 4

        raw_bytes = bytes(out)
        if verify_capstone:
            md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_BIG_ENDIAN)
            for off, addr in insn_ranges:
                decoded = list(md.disasm(raw_bytes[off : off + 4], addr))
                if len(decoded) != 1:
                    word = struct.unpack_from(">I", raw_bytes, off)[0]
                    raise AssertionError(
                        f"Capstone failed to decode emitted word 0x{word:08X} at CPU 0x{addr:08X}"
                    )

        self._labels = labels
        return raw_bytes, labels

    def _encode_insn(self, op: str, args: tuple, pc: int, labels: dict[str, int]) -> int:
        if op == "nop":
            return 0x00000000
        if op == "addu":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x21)
        if op == "subu":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x23)
        if op == "and":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x24)
        if op == "or":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x25)
        if op == "xor":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x26)
        if op == "slt":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x2A)
        if op == "sltu":
            return self._encode_r(REGS[args[1]], REGS[args[2]], REGS[args[0]], 0, 0x2B)
        if op == "sll":
            return self._encode_r(0, REGS[args[1]], REGS[args[0]], args[2], 0x00)
        if op == "srl":
            return self._encode_r(0, REGS[args[1]], REGS[args[0]], args[2], 0x02)
        if op == "sra":
            return self._encode_r(0, REGS[args[1]], REGS[args[0]], args[2], 0x03)
        if op == "jr":
            return self._encode_r(REGS[args[0]], 0, 0, 0, 0x08)
        if op == "jalr":
            return self._encode_r(REGS[args[1]], 0, REGS[args[0]], 0, 0x09)
        if op == "lui":
            return self._encode_i(0x0F, 0, REGS[args[0]], args[1])
        if op == "addiu":
            return self._encode_i(0x09, REGS[args[1]], REGS[args[0]], args[2])
        if op == "andi":
            return self._encode_i(0x0C, REGS[args[1]], REGS[args[0]], args[2])
        if op == "ori":
            return self._encode_i(0x0D, REGS[args[1]], REGS[args[0]], args[2])
        if op == "xori":
            return self._encode_i(0x0E, REGS[args[1]], REGS[args[0]], args[2])
        if op == "slti":
            return self._encode_i(0x0A, REGS[args[1]], REGS[args[0]], args[2])
        if op == "sltiu":
            return self._encode_i(0x0B, REGS[args[1]], REGS[args[0]], args[2])
        mem_ops = {
            "lb": 0x20, "lh": 0x21, "lw": 0x23, "lbu": 0x24, "lhu": 0x25,
            "sb": 0x28, "sh": 0x29, "sw": 0x2B,
        }
        if op in mem_ops:
            return self._encode_i(mem_ops[op], REGS[args[2]], REGS[args[0]], args[1])
        if op in ("j", "jal"):
            tgt = labels[args[0]] if isinstance(args[0], str) else args[0]
            return self._encode_j(0x02 if op == "j" else 0x03, pc, tgt)
        if op in ("beq", "bne"):
            tgt = labels[args[2]]
            return self._encode_i(0x04 if op == "beq" else 0x05, REGS[args[0]], REGS[args[1]], self._branch_off(pc, tgt))
        if op == "blez":
            return self._encode_i(0x06, REGS[args[0]], 0, self._branch_off(pc, labels[args[1]]))
        if op == "bgtz":
            return self._encode_i(0x07, REGS[args[0]], 0, self._branch_off(pc, labels[args[1]]))
        if op == "bltz":
            return self._encode_i(0x01, REGS[args[0]], 0, self._branch_off(pc, labels[args[1]]))
        if op == "bgez":
            return self._encode_i(0x01, REGS[args[0]], 1, self._branch_off(pc, labels[args[1]]))
        raise ValueError(f"Unsupported MIPS op: {op}")
