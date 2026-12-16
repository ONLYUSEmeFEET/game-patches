#!/usr/bin/env python3
"""Nokia N-Gage Alien Front Arcade E32 binary patcher, CFL3 baker, and BPS v1 generator.

Compiles src/ngage/arcade_patch.c to pure ARMv4 (ARM9TDMI) machine code, links &
relocates it into the reclaimed dead AfoArenaScreen code cave (0x1000491C..0x1000BC00),
updates Symbian 6.1 E32 code relocations for real-hardware relocation safety, repacks
AFO.cfl with all 15 baked custom Arcade PCX assets + genuine-glyph ARCADE main menu
pills (while cutting unused Campaign-only maps/layouts to reclaim ~1 MB), and emits
strictly verified BPS v1 patches + a ready-to-test N-Gage MMC staging directory.

Canonical inputs in assets/canonical/ are NEVER modified.

Verified canonical SHA-256 hashes:
  AF.APP:  1554905586fa0fde0e7b8b3fbb511d1ba17a2c0dbb05817b7cdc390e93c0993a
  AFO.cfl: bb1471aaa290ee35e7b8b60668a1d87967a9f6aac3fa4266413d8a1f32ea6a4206
"""

import argparse
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import zlib
from PIL import Image

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import cfl3_tool

CANONICAL_AF_APP_SHA256 = "1554905586fa0fde0e7b8b3fbb511d1ba17a2c0dbb05817b7cdc390e93c0993a"

CODE_BASE = 0x10000000
CODE_OFF = 0x7C
E32_RELOC_OFF = 0xEEBB0

CAVE_VA = 0x1000491C
CAVE_END = 0x1000BC00
CAVE_MAX_SIZE = CAVE_END - CAVE_VA  # 29,412 bytes

# Unused Campaign-only assets cut from N-Gage AFO.cfl to reclaim ~1.0 MB
CAMPAIGN_CUT_EXACT = {
    "levels/airport.xff",
    "levels/beach.xff",
    "levels/cave.xff",
    "levels/city.xff",
}
CAMPAIGN_CUT_PREFIXES = (
    "layout/overworld_map/",
    "layout/select_level/",
)

# 15 original custom Arcade PCX assets from assets/arcade_pack/ to bake into AFO.cfl
ARCADE_PACK_FILES = [
    "splash_afo.pcx",
    "enterscore_background.pcx",
    "highscore_background.pcx",
    "layout/fonts/arcade_small.pcx",
    "layout/fonts/arcade_big.pcx",
    "layout/game_screen/hud_time_3d_army.pcx",
    "layout/game_screen/hud_time_3d_alien.pcx",
    "layout/arcade/mission_card_army.pcx",
    "layout/arcade/mission_card_alien.pcx",
    "layout/arcade/hud_bar_army.pcx",
    "layout/arcade/hud_bar_alien.pcx",
    "layout/arcade/banner_strip.pcx",
    "layout/arcade/continue_bg.pcx",
    "layout/arcade/results_bg.pcx",
    "layout/arcade/rank_badges.pcx",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def crc32_u32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


# ============================================================================
# Standard BPS v1 (Beat Patch System) Encoder & Decoder
# ============================================================================

def bps_encode_number(val: int) -> bytes:
    out = bytearray()
    while True:
        x = val & 0x7F
        val >>= 7
        if val == 0:
            out.append(0x80 | x)
            break
        out.append(x)
        val -= 1
    return bytes(out)


def bps_decode_number(buf: bytes, pos: int):
    data = 0
    shift = 1
    while True:
        if pos >= len(buf):
            raise ValueError("Truncated BPS varint")
        x = buf[pos]
        pos += 1
        data += (x & 0x7F) * shift
        if x & 0x80:
            break
        shift <<= 7
        data += shift
    return data, pos


def bps_encode_signed(delta: int) -> bytes:
    if delta < 0:
        return bps_encode_number(((-delta) << 1) | 1)
    return bps_encode_number(delta << 1)


def bps_create(source: bytes, target: bytes, metadata: str = "") -> bytes:
    """Create a standard BPS v1 patch using SourceRead, SourceCopy, and TargetRead."""
    meta_bytes = metadata.encode("utf-8")
    patch = bytearray(b"BPS1")
    patch.extend(bps_encode_number(len(source)))
    patch.extend(bps_encode_number(len(target)))
    patch.extend(bps_encode_number(len(meta_bytes)))
    patch.extend(meta_bytes)

    src_len = len(source)
    tgt_len = len(target)

    BLOCK = 32
    block_index = {}
    if src_len != tgt_len:
        for s_off in range(0, src_len - BLOCK + 1, BLOCK):
            key = source[s_off : s_off + BLOCK]
            if key not in block_index:
                block_index[key] = s_off

    out_pos = 0
    src_rel = 0
    pending_tr = bytearray()

    def flush_target_read():
        nonlocal pending_tr
        if pending_tr:
            patch.extend(bps_encode_number(((len(pending_tr) - 1) << 2) | 1))
            patch.extend(pending_tr)
            pending_tr.clear()

    while out_pos < tgt_len:
        if out_pos < src_len and source[out_pos] == target[out_pos]:
            run = 1
            limit = min(src_len, tgt_len)
            while out_pos + run < limit and source[out_pos + run] == target[out_pos + run]:
                run += 1
            if run >= 4 or (len(pending_tr) == 0 and run >= 1):
                flush_target_read()
                patch.extend(bps_encode_number(((run - 1) << 2) | 0))
                out_pos += run
                continue

        if block_index and out_pos + BLOCK <= tgt_len:
            key = target[out_pos : out_pos + BLOCK]
            match_off = block_index.get(key)
            if match_off is not None:
                run = BLOCK
                max_run = min(src_len - match_off, tgt_len - out_pos)
                while run < max_run and source[match_off + run] == target[out_pos + run]:
                    run += 1
                flush_target_read()
                patch.extend(bps_encode_number(((run - 1) << 2) | 2))
                patch.extend(bps_encode_signed(match_off - src_rel))
                src_rel = match_off + run
                out_pos += run
                continue

        pending_tr.append(target[out_pos])
        out_pos += 1

    flush_target_read()

    patch.extend(struct.pack("<II", crc32_u32(source), crc32_u32(target)))
    patch.extend(struct.pack("<I", crc32_u32(bytes(patch))))
    return bytes(patch)


def bps_apply(source: bytes, patch: bytes) -> bytes:
    """Apply and strictly verify a standard BPS v1 patch."""
    if len(patch) < 16 or patch[:4] != b"BPS1":
        raise ValueError("Invalid BPS1 header")

    expected_patch_crc = struct.unpack_from("<I", patch, len(patch) - 4)[0]
    actual_patch_crc = crc32_u32(patch[:-4])
    if actual_patch_crc != expected_patch_crc:
        raise ValueError(
            f"BPS patch CRC32 mismatch: got 0x{actual_patch_crc:08X}, expected 0x{expected_patch_crc:08X}"
        )

    expected_src_crc, expected_tgt_crc = struct.unpack_from("<II", patch, len(patch) - 12)
    actual_src_crc = crc32_u32(source)
    if actual_src_crc != expected_src_crc:
        raise ValueError(
            f"Source file CRC32 mismatch: got 0x{actual_src_crc:08X}, expected 0x{expected_src_crc:08X}"
        )

    pos = 4
    src_size, pos = bps_decode_number(patch, pos)
    tgt_size, pos = bps_decode_number(patch, pos)
    meta_size, pos = bps_decode_number(patch, pos)
    pos += meta_size

    if len(source) != src_size:
        raise ValueError(f"Source size mismatch: got {len(source)}, expected {src_size}")

    out = bytearray(tgt_size)
    out_pos = 0
    src_rel = 0
    tgt_rel = 0
    end_pos = len(patch) - 12

    while pos < end_pos:
        cmd, pos = bps_decode_number(patch, pos)
        action = cmd & 3
        length = (cmd >> 2) + 1
        if action == 0:
            out[out_pos : out_pos + length] = source[out_pos : out_pos + length]
            out_pos += length
        elif action == 1:
            out[out_pos : out_pos + length] = patch[pos : pos + length]
            pos += length
            out_pos += length
        elif action == 2:
            raw_d, pos = bps_decode_number(patch, pos)
            delta = -(raw_d >> 1) if (raw_d & 1) else (raw_d >> 1)
            src_rel += delta
            out[out_pos : out_pos + length] = source[src_rel : src_rel + length]
            src_rel += length
            out_pos += length
        elif action == 3:
            raw_d, pos = bps_decode_number(patch, pos)
            delta = -(raw_d >> 1) if (raw_d & 1) else (raw_d >> 1)
            tgt_rel += delta
            for _ in range(length):
                out[out_pos] = out[tgt_rel]
                out_pos += 1
                tgt_rel += 1

    if out_pos != tgt_size:
        raise ValueError(f"Target output length mismatch: wrote {out_pos}, expected {tgt_size}")

    result = bytes(out)
    actual_tgt_crc = crc32_u32(result)
    if actual_tgt_crc != expected_tgt_crc:
        raise ValueError(
            f"Target CRC32 mismatch after apply: got 0x{actual_tgt_crc:08X}, expected 0x{expected_tgt_crc:08X}"
        )
    return result


# ============================================================================
# ARMv4 Clang Compilation & Deterministic ELF32 Single-Object Relocator
# ============================================================================

def find_clang() -> str:
    for candidate in (r"C:\mingw64\bin\clang.exe", shutil.which("clang")):
        if candidate and os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError("Could not find clang.exe for ARMv4 compilation")


def compile_arcade_patch_obj(src_c: str, out_o: str):
    clang = find_clang()
    os.makedirs(os.path.dirname(os.path.abspath(out_o)), exist_ok=True)
    cmd = [
        clang,
        "--target=armv4t-none-eabi",
        "-mcpu=arm9tdmi",
        "-marm",
        "-Oz",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-Wall",
        "-Wextra",
        "-c",
        src_c,
        "-o",
        out_o,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ARMv4 clang compile failed:\n{res.stdout}\n{res.stderr}")
    if res.stderr.strip():
        print("[clang]", res.stderr.strip())


def link_arm_elf_object(obj_path: str, base_va: int):
    """
    Deterministically link a single ELF32 little-endian ARM relocatable .o file
    at base_va, returning (payload_bytes, exported_symbols_dict, abs32_reloc_rvas).
    """
    data = open(obj_path, "rb").read()
    if data[:4] != b"\x7fELF" or data[4] != 1 or data[5] != 1:
        raise ValueError("Expected ELF32 little-endian object")

    e_shoff = struct.unpack_from("<I", data, 32)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 46)

    shdrs = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        fields = struct.unpack_from("<IIIIIIIIII", data, off)
        shdrs.append({
            "idx": i,
            "name_off": fields[0],
            "type": fields[1],
            "flags": fields[2],
            "addr": fields[3],
            "offset": fields[4],
            "size": fields[5],
            "link": fields[6],
            "info": fields[7],
            "addralign": fields[8],
            "entsize": fields[9],
        })

    shstr = shdrs[e_shstrndx]
    shstr_bytes = data[shstr["offset"] : shstr["offset"] + shstr["size"]]

    def get_cstr(buf, o):
        e = buf.find(b"\x00", o)
        return buf[o:e].decode("ascii", errors="replace")

    for s in shdrs:
        s["name"] = get_cstr(shstr_bytes, s["name_off"])

    # Place allocatable PROGBITS sections (excluding .ARM.exidx / debug / notes)
    SHF_ALLOC = 0x2
    SHT_PROGBITS = 1
    SHT_SYMTAB = 2
    SHT_REL = 9

    alloc_secs = []
    # Put .text.ngage_arcade_init first so entry is always at base_va
    for s in shdrs:
        if s["type"] == SHT_PROGBITS and (s["flags"] & SHF_ALLOC) and s["size"] > 0:
            if s["name"] == ".text.ngage_arcade_init":
                alloc_secs.insert(0, s)
            else:
                alloc_secs.append(s)

    payload = bytearray()
    sec_va = {}
    for s in alloc_secs:
        align = max(4, s["addralign"])
        while len(payload) % align != 0:
            payload.append(0)
        sec_va[s["idx"]] = base_va + len(payload)
        payload.extend(data[s["offset"] : s["offset"] + s["size"]])
    while len(payload) % 4 != 0:
        payload.append(0)

    if len(payload) > CAVE_MAX_SIZE:
        raise ValueError(f"Compiled ARMv4 payload ({len(payload)} B) exceeds code cave ({CAVE_MAX_SIZE} B)")

    # Parse symbol table
    symtab_sec = next(s for s in shdrs if s["type"] == SHT_SYMTAB)
    strtab_sec = shdrs[symtab_sec["link"]]
    strtab_bytes = data[strtab_sec["offset"] : strtab_sec["offset"] + strtab_sec["size"]]

    syms = []
    num_syms = symtab_sec["size"] // 16
    for i in range(num_syms):
        st_name, st_val, st_size, st_info, st_other, st_shndx = struct.unpack_from(
            "<IIIBBH", data, symtab_sec["offset"] + i * 16
        )
        syms.append({
            "name": get_cstr(strtab_bytes, st_name),
            "val": st_val,
            "size": st_size,
            "bind": st_info >> 4,
            "type": st_info & 0xF,
            "shndx": st_shndx,
        })

    def resolve_sym_va(sym_idx: int) -> int:
        sym = syms[sym_idx]
        if sym["shndx"] == 0:
            raise ValueError(f"Undefined external symbol in ARMv4 payload: {sym['name']!r}")
        if sym["shndx"] == 0xFFF1:  # SHN_ABS
            return sym["val"]
        if sym["shndx"] not in sec_va:
            raise ValueError(f"Symbol {sym['name']!r} in unplaced section {sym['shndx']}")
        return sec_va[sym["shndx"]] + sym["val"]

    # Apply all SHT_REL relocations for placed sections
    abs32_rvas = []
    for s in shdrs:
        if s["type"] != SHT_REL:
            continue
        target_sec = s["info"]
        if target_sec not in sec_va:
            continue
        t_base = sec_va[target_sec]
        n_rel = s["size"] // 8
        for i in range(n_rel):
            r_off, r_info = struct.unpack_from("<II", data, s["offset"] + i * 8)
            r_sym = r_info >> 8
            r_type = r_info & 0xFF
            p_va = t_base + r_off
            p_off = p_va - base_va
            s_va = resolve_sym_va(r_sym)

            if r_type == 2:  # R_ARM_ABS32
                addend = struct.unpack_from("<I", payload, p_off)[0]
                val = (s_va + addend) & 0xFFFFFFFF
                struct.pack_into("<I", payload, p_off, val)
                if CODE_BASE <= val < CODE_BASE + 0xEE0A4:
                    abs32_rvas.append(p_va - CODE_BASE)
            elif r_type in (28, 29, 1):  # R_ARM_CALL, R_ARM_JUMP24, R_ARM_PC24
                insn = struct.unpack_from("<I", payload, p_off)[0]
                imm = insn & 0x00FFFFFF
                if imm & 0x800000:
                    imm -= 0x1000000
                addend = imm << 2
                disp = (s_va + addend) - p_va
                if disp & 3:
                    raise ValueError(f"Unaligned ARM branch at 0x{p_va:08X}")
                new_imm = (disp >> 2) & 0x00FFFFFF
                struct.pack_into("<I", payload, p_off, (insn & 0xFF000000) | new_imm)
            else:
                raise ValueError(f"Unsupported ARM relocation type {r_type} at 0x{p_va:08X}")

    exports = {}
    for sym in syms:
        if sym["name"] and sym["shndx"] in sec_va and sym["bind"] == 1:
            exports[sym["name"]] = sec_va[sym["shndx"]] + sym["val"]

    return bytes(payload), exports, sorted(set(abs32_rvas))


def arm_encode_branch(from_va: int, to_va: int, link: bool, cond: int = 0xE) -> int:
    disp = to_va - (from_va + 8)
    if disp & 3:
        raise ValueError(f"Unaligned branch 0x{from_va:08X} -> 0x{to_va:08X}")
    imm24 = (disp >> 2) & 0x00FFFFFF
    op = 0x0B000000 if link else 0x0A000000
    return (cond << 28) | op | imm24


def update_e32_code_relocs(out: bytearray, cave_rva_lo: int, cave_rva_hi: int, new_abs32_rvas: list):
    """
    Update Symbian 6.1 E32 CodeRelocSection at 0xEEBB0 in-place (preserving exact file
    size when possible, or rebuilding cleanly) so dead AfoArenaScreen relocations in
    [cave_rva_lo, cave_rva_hi) are removed and our new R_ARM_ABS32 code pointers get
    valid Symbian 0x1000 | (rva & 0xFFF) relocation entries for real N-Gage hardware.
    """
    sec_sz, old_num = struct.unpack_from("<II", out, E32_RELOC_OFF)
    pos = E32_RELOC_OFF + 8
    end = pos + sec_sz

    # Collect all existing relocations OUTSIDE the cave
    by_page = {}
    while pos < end and pos + 8 <= len(out):
        page, bsz = struct.unpack_from("<II", out, pos)
        if bsz < 8:
            break
        n = (bsz - 8) // 2
        for i in range(n):
            e = struct.unpack_from("<H", out, pos + 8 + i * 2)[0]
            if e == 0:
                continue
            rva = page + (e & 0x0FFF)
            if cave_rva_lo <= rva < cave_rva_hi:
                continue
            by_page.setdefault(page, []).append(e)
        pos += bsz

    # Insert our new cave R_ARM_ABS32 relocations (type 0x1000 = KTextRelocType)
    for rva in new_abs32_rvas:
        page = rva & ~0xFFF
        entry = 0x1000 | (rva & 0x0FFF)
        by_page.setdefault(page, []).append(entry)

    # Rebuild compact sorted E32RelocSection
    new_body = bytearray()
    total_relocs = 0
    for page in sorted(by_page.keys()):
        ents = sorted(set(by_page[page]))
        if not ents:
            continue
        total_relocs += len(ents)
        if len(ents) % 2 == 1:
            ents.append(0)  # 4-byte block alignment padding
        bsz = 8 + len(ents) * 2
        new_body.extend(struct.pack("<II", page, bsz))
        for e in ents:
            new_body.extend(struct.pack("<H", e))

    # Replace E32 reloc section at end of AF.APP
    del out[E32_RELOC_OFF:]
    out.extend(struct.pack("<II", len(new_body), total_relocs))
    out.extend(new_body)
    return old_num, total_relocs


# ============================================================================
# AF.APP Patching Pipeline
# ============================================================================

def patch_af_app_bytes(src_bytes: bytes, obj_path: str):
    src_sha = sha256_bytes(src_bytes)
    if src_sha != CANONICAL_AF_APP_SHA256:
        raise ValueError(
            f"Canonical AF.APP SHA-256 mismatch!\n  got:      {src_sha}\n  expected: {CANONICAL_AF_APP_SHA256}"
        )
    code_base = struct.unpack_from("<I", src_bytes, 19 * 4)[0]
    code_off = struct.unpack_from("<I", src_bytes, 25 * 4)[0]
    if code_base != CODE_BASE or code_off != CODE_OFF:
        raise ValueError(f"Unexpected E32 layout: code_base=0x{code_base:08X} code_off=0x{code_off:X}")

    payload, syms, abs32_rvas = link_arm_elf_object(obj_path, CAVE_VA)
    if syms.get("ngage_arcade_init") != CAVE_VA:
        raise ValueError(f"Expected ngage_arcade_init at 0x{CAVE_VA:08X}, got {syms.get('ngage_arcade_init')}")

    out = bytearray(src_bytes)

    # 1. Inject compiled ARMv4 Arcade payload into dead AfoArenaScreen cave (0x1000491C..0x1000BC00)
    cave_off = CODE_OFF + (CAVE_VA - CODE_BASE)
    out[cave_off : cave_off + len(payload)] = payload
    # Zero remaining bytes of dead cave for clean compression & determinism
    rem_pad = CAVE_MAX_SIZE - len(payload)
    if rem_pad > 0:
        out[cave_off + len(payload) : cave_off + CAVE_MAX_SIZE] = b"\x00" * rem_pad

    # 2. Helper to patch a single 32-bit word with strict expected-bytes verification
    applied = []

    def patch_u32(name: str, va: int, expected_u32: int, new_u32: int):
        off = CODE_OFF + (va - CODE_BASE)
        actual = struct.unpack_from("<I", out, off)[0]
        if actual != expected_u32:
            raise ValueError(
                f"Patch {name} check failed at VA 0x{va:08X} (file 0x{off:X}): "
                f"got 0x{actual:08X}, expected 0x{expected_u32:08X}"
            )
        struct.pack_into("<I", out, off, new_u32)
        applied.append({"name": name, "va": f"0x{va:08X}", "orig": f"0x{expected_u32:08X}", "new": f"0x{new_u32:08X}"})

    def patch_bl(name: str, call_va: int, expected_target: int, new_target: int, link: bool = True, cond: int = 0xE):
        exp = arm_encode_branch(call_va, expected_target, link=link, cond=cond)
        rep = arm_encode_branch(call_va, new_target, link=link, cond=cond)
        patch_u32(name, call_va, exp, rep)

    # Core data & menu fixes
    patch_u32("hovercraft_3d_fix",       0x10010754, 0x00000BBC, 0x00000BC1)
    patch_u32("options_cut_arena_saves", 0x10013D48, 0x1A000008, 0xEA000008)  # BNE -> B 0x10013D70

    # AfoScreenMgr::onEvent switch table (0x10012D84): skip Briefing (ev=9), guard Arena (0x32) & Saves (0x2B)
    patch_u32("ev09_skip_briefing",      0x10012D84 + (0x09 + 1) * 4, 0x10013144, 0x100131E4)
    patch_u32("ev2B_guard_saved_games",  0x10012D84 + (0x2B + 1) * 4, 0x1001365C, 0x10013790)
    patch_u32("ev32_guard_ngage_arena",  0x10012D84 + (0x32 + 1) * 4, 0x1001376C, 0x10013790)

    # Arcade state init (replaces dead AfoArenaScreen ctor at 0x10012CE4; note conditional BLNE!)
    patch_bl("arcade_state_init",        0x10012CE4, 0x100079C8, syms["ngage_arcade_init"], link=True, cond=0x1)

    # 8 unused voices slot expansion
    patch_bl("sound_mgr_ctor",           0x1000022C, 0x100260DC, syms["ngage_sound_mgr_ctor"], link=True, cond=0x1)

    # Level load & start/finish hooks
    patch_u32("load_level_init_vtbl",    0x100EA0CC, 0x1001B3F4, syms["ngage_load_level_init"])
    patch_bl("start_level",              0x10015DB8, 0x100160C4, syms["ngage_start_level"])
    patch_bl("finish_level_1",           0x1001333C, 0x10016780, syms["ngage_finish_level"])
    patch_bl("finish_level_2",           0x10013C0C, 0x10016780, syms["ngage_finish_level"])

    # AfoGameScreen vtable hooks (onControlDown, onTick, render)
    patch_u32("gamescreen_onkey_vtbl",   0x100E9090, 0x10016874, syms["ngage_gamescreen_onkey"])
    patch_u32("gamescreen_ontick_vtbl",  0x100E90B4, 0x100169D0, syms["ngage_gamescreen_ontick"])
    patch_u32("gamescreen_render_vtbl",  0x100E90C0, 0x100DAB70, syms["ngage_gamescreen_render"])

    # Combat, Respawn, Ground-Hole Fix, Anti-Wall-Tunneling & HUD Digits hooks
    patch_bl("hud_kill_msg",             0x1000E1E0, 0x10003F54, syms["ngage_hud_kill_msg"])
    patch_bl("enemy_auto_respawn",       0x1000DE2C, 0x1000DB0C, syms["ngage_veh_is_friendly"])
    patch_bl("enemy_furthest_respawn",   0x1000DE74, 0x10021848, syms["ngage_spawn_furthest"])
    patch_bl("player_arcade_respawn",    0x1000C908, 0x1000E098, syms["ngage_veh_take_damage"])
    patch_u32("veh_collide_wall_guard",  0x1000DC08, 0xE12FFF1C, arm_encode_branch(0x1000DC08, syms["ngage_veh_collide_step"], link=True))
    patch_u32("veh_move_wall_guard",     0x1000DC1C, 0xE12FFF1C, arm_encode_branch(0x1000DC1C, syms["ngage_veh_move_step"], link=True))
    patch_bl("ground_plane_hole_fix",    0x10016D6C, 0x100184B8, syms["ngage_ground_render"])
    patch_bl("hud_kills_remaining",      0x10024344, 0x100111D0, syms["ngage_hud_kills_digits"])

    # OPTIONS -> High Scores renders baked Arcade Top 10; isolate Campaign rankings/autosave
    patch_bl("highscores_render_arcade", 0x100DABC4, 0x10022A94, syms["ngage_rankings_render"], link=False)
    patch_bl("rankings_render_arcade",   0x100DAC04, 0x10023A14, syms["ngage_rankings_render"], link=False)
    patch_bl("disable_camp_rankings",    0x10023064, 0x1002321C, syms["ngage_noop_ret0"], cond=0x0)
    patch_bl("disable_autosave_1",       0x10017838, 0x100173DC, syms["ngage_noop_ret0"])
    patch_bl("disable_autosave_2",       0x10023864, 0x100173DC, syms["ngage_noop_ret0"])

    # 1v1 Multiplayer end-of-match disconnect & winner fix
    patch_bl("mp_net_disconnect_1",      0x1001EB04, 0x1001EC00, syms["ngage_net_disconnect"])
    patch_bl("mp_net_disconnect_2",      0x1001ED98, 0x1001EC00, syms["ngage_net_disconnect"])
    patch_u32("mp_end_screen_init_vtbl", 0x100EAA5C, 0x10015208, syms["ngage_end_screen_init"])

    # Pool free-list sanitization for endless Arcade stage transitions
    for idx, call_va in enumerate([0x100104BC, 0x10010728, 0x10010778, 0x10010788, 0x100107B0, 0x100107C0]):
        patch_bl(f"res_load_sanitize_{idx}", call_va, 0x1001F5F0, syms["ngage_res_load"])

    # 3. Update Symbian E32 code relocation table cleanly for real N-Gage hardware
    old_rc, new_rc = update_e32_code_relocs(out, CAVE_VA - CODE_BASE, CAVE_END - CODE_BASE, abs32_rvas)

    return bytes(out), {
        "payload_bytes": len(payload),
        "cave_bytes": CAVE_MAX_SIZE,
        "abs32_relocs_added": len(abs32_rvas),
        "e32_relocs_before": old_rc,
        "e32_relocs_after": new_rc,
        "patches_applied": len(applied),
        "symbols": {k: f"0x{v:08X}" for k, v in sorted(syms.items())},
    }


# ============================================================================
# AFO.cfl Arcade Baker (Genuine ARCADE Main Menu Pills + 15 Custom PCX Assets)
# ============================================================================

def encode_xforge_pcx_p(p_img: Image.Image) -> bytes:
    """Encode a Pillow mode-'P' image as X-Forge-compatible 8-bit RLE PCX v5."""
    w, h = p_img.size
    assert p_img.mode == "P" and (w % 2 == 0)
    pal_bytes = bytes(p_img.getpalette() or b"").ljust(768, b"\x00")[:768]
    raw = p_img.tobytes()
    hdr = struct.pack(
        "<BBBBHHHHHH48sBBHHHH54s",
        10, 5, 1, 8, 0, 0, w - 1, h - 1, 72, 72, bytes(48), 0, 1, w, 1, w, h, bytes(54)
    )
    rle = bytearray()
    for y in range(h):
        row = raw[y * w : (y + 1) * w]
        i = 0
        while i < w:
            val = row[i]
            run = 1
            while i + run < w and row[i + run] == val and run < 63:
                run += 1
            if run > 1 or val >= 0xC0:
                rle.append(0xC0 | run)
                rle.append(val)
            else:
                rle.append(val)
            i += run
    return hdr + bytes(rle) + b"\x0C" + pal_bytes


def compose_genuine_arcade_menu_pcx(src_data: bytes, entries_by_norm: dict):
    """
    Build patched main_menu_arcade_selected.pcx and main_menu_background.pcx directly
    from the user's canonical AFO.cfl stencil glyphs (A, R, C, A, D, E), matching PC!
    """
    def load_rgb(name):
        raw = cfl3_tool.extract_entry(src_data, entries_by_norm[name])
        return Image.open(io.BytesIO(raw)).convert("RGB")

    sel_camp = load_rgb("main_menu_arcade_selected.pcx")
    sel_hard = load_rgb("layout/difficulty/hard_hilite.pcx")
    sel_easy = load_rgb("layout/difficulty/easy_hilite.pcx")
    bg_main = load_rgb("main_menu_background.pcx")
    bg_diff = load_rgb("layout/difficulty/background.pcx")

    # Selected pill (70x20): paint interior (8..61, 5..14) with pill green and paste A R C A D E
    sel_out = sel_camp.copy()
    fill_sel = sel_camp.getpixel((35, 4))
    for y in range(5, 15):
        for x in range(8, 62):
            sel_out.putpixel((x, y), fill_sel)
    sel_out.paste(sel_hard.crop((26, 6, 33, 14)), (14, 6))  # A
    sel_out.paste(sel_hard.crop((33, 6, 40, 14)), (21, 6))  # R
    sel_out.paste(sel_camp.crop((9, 6, 16, 14)),  (28, 6))  # C
    sel_out.paste(sel_hard.crop((26, 6, 33, 14)), (35, 6))  # A
    sel_out.paste(sel_hard.crop((40, 6, 47, 14)), (42, 6))  # D
    sel_out.paste(sel_easy.crop((19, 7, 26, 15)), (49, 6))  # E
    sel_p = sel_out.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    sel_pcx = encode_xforge_pcx_p(sel_p)

    # Unselected background (176x208): paint interior (113..167, 98..107) and paste A R C A D E
    bg_out = bg_main.copy()
    fill_unsel = bg_main.getpixel((135, 97))
    for y in range(98, 108):
        for x in range(113, 168):
            bg_out.putpixel((x, y), fill_unsel)
    bg_out.paste(bg_diff.crop((83, 157, 90, 165)),  (119, 99))  # A
    bg_out.paste(bg_diff.crop((90, 157, 97, 165)),  (126, 99))  # R
    bg_out.paste(bg_main.crop((115, 99, 122, 107)), (133, 99))  # C
    bg_out.paste(bg_diff.crop((83, 157, 90, 165)),  (140, 99))  # A
    bg_out.paste(bg_diff.crop((97, 157, 104, 165)), (147, 99))  # D
    bg_out.paste(bg_diff.crop((76, 118, 83, 126)),  (154, 99))  # E
    bg_p = bg_out.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    bg_pcx = encode_xforge_pcx_p(bg_p)

    return {
        "main_menu_arcade_selected.pcx": sel_pcx,
        "main_menu_background.pcx": bg_pcx,
    }


def make_cfl3_zlib_block(raw: bytes) -> bytes:
    z = zlib.compress(raw, 9)[:-4]  # Fathammer CFL3 strips 4-byte Adler32 trailer
    return struct.pack("<II", 4 + len(z), len(raw)) + z


def build_arcade_cfl(canonical_cfl_path: str, arcade_pack_dir: str, out_cfl_path: str):
    """Build patched N-Gage AFO.cfl: cut Campaign maps, replace menu pills, bake 15 custom PCX."""
    src_data, src_meta, entries = cfl3_tool.parse_cfl3(canonical_cfl_path)

    # Index canonical entries case-insensitively for menu pill extraction
    entries_by_norm = {}
    for e in entries:
        k = e["name"].replace("\\", "/").lstrip("/").lower()
        if k not in entries_by_norm:
            entries_by_norm[k] = e

    # Collect replacement/addition payloads (keyed by lowercase normalized path)
    inject_map = {}  # norm_lower -> (cfl_name, raw_bytes)
    menu_patches = compose_genuine_arcade_menu_pcx(src_data, entries_by_norm)
    for rel, raw in menu_patches.items():
        inject_map[rel.lower()] = (rel, raw)

    for rel in ARCADE_PACK_FILES:
        full_p = os.path.join(arcade_pack_dir, rel)
        if not os.path.isfile(full_p):
            raise FileNotFoundError(f"Missing baked Arcade PCX asset: {full_p}")
        inject_map[rel.lower()] = (rel, open(full_p, "rb").read())

    # Filter canonical entries: dedup + cut Campaign-only maps/layouts + replace patched files
    seen = set()
    kept_canonical = []
    cut_entries = []
    replaced_entries = []

    for e in entries:
        norm = e["name"].replace("\\", "/").lstrip("/")
        nl = norm.lower()
        if nl in seen:
            continue
        seen.add(nl)
        if nl in CAMPAIGN_CUT_EXACT or any(nl.startswith(p) for p in CAMPAIGN_CUT_PREFIXES):
            cut_entries.append(norm)
            continue
        if nl in inject_map:
            replaced_entries.append(norm)
            continue
        kept_canonical.append(e)

    # Emit kept canonical blocks in original physical offset order (maximizes BPS SourceCopy!)
    ordered_kept = sorted(kept_canonical, key=lambda x: x["offset"])
    out = bytearray(12)
    final_toc = []  # (name, uncompressed_size, offset, comp_type)

    for e in ordered_kept:
        off = e["offset"]
        ct = e["comp_type"]
        if ct == 0:
            raw_sz = struct.unpack_from("<I", src_data, off)[0]
            block = src_data[off : off + 4 + raw_sz]
        else:
            c_sz = struct.unpack_from("<I", src_data, off)[0]
            block = src_data[off : off + 4 + c_sz]
        new_off = len(out)
        out.extend(block)
        final_toc.append((e["name"], e["uncompressed_size"], new_off, ct))

    # Emit all injected/replaced custom Arcade PCX entries (zlib compressed, comp_type=1)
    added_names = []
    for nl in sorted(inject_map.keys()):
        cfl_name, raw = inject_map[nl]
        # Preserve original exact case if replacing an existing canonical entry
        if nl in entries_by_norm:
            cfl_name = entries_by_norm[nl]["name"]
        else:
            added_names.append(cfl_name)
        new_off = len(out)
        out.extend(make_cfl3_zlib_block(raw))
        final_toc.append((cfl_name, len(raw), new_off, 1))

    # Emit TOC
    toc_buf = bytearray()
    for name, usz, new_off, ct in final_toc:
        name_b = name.encode("ascii")
        toc_buf.extend(struct.pack("<IIIH", usz, new_off, ct, len(name_b)))
        toc_buf.extend(name_b)

    toc_off = len(out)
    toc_usz = len(toc_buf)
    ztoc = zlib.compress(bytes(toc_buf), 9)[:-4]
    out.extend(struct.pack("<III", 1, 4 + len(ztoc), toc_usz))
    out.extend(ztoc)

    total_size = len(out) + 8
    out.extend(struct.pack("<I4s", total_size, b"3CFL"))
    struct.pack_into("<4sII", out, 0, b"CFL3", toc_off, toc_usz)

    os.makedirs(os.path.dirname(os.path.abspath(out_cfl_path)), exist_ok=True)
    with open(out_cfl_path, "wb") as f:
        f.write(out)

    # Strict round-trip verify EVERY SINGLE ENTRY in the repacked CFL3!
    v_data, v_meta, v_entries = cfl3_tool.parse_cfl3(out_cfl_path)
    if len(v_entries) != len(final_toc):
        raise ValueError(f"Repacked CFL3 entry count mismatch: {len(v_entries)} vs {len(final_toc)}")
    for ve in v_entries:
        _ = cfl3_tool.extract_entry(v_data, ve)

    return src_data, bytes(out), {
        "src_entries": len(entries),
        "dst_entries": len(final_toc),
        "cut_campaign_entries": len(cut_entries),
        "replaced_entries": len(replaced_entries),
        "added_arcade_entries": len(added_names),
        "src_size": len(src_data),
        "dst_size": total_size,
        "bytes_saved": len(src_data) - total_size,
    }


def cmd_build(args):
    af_src_path = os.path.join(args.canonical_dir, "AF.APP")
    cfl_src_path = os.path.join(args.canonical_dir, "AFO.cfl")
    arcade_pack_dir = os.path.join(REPO_ROOT, "assets", "arcade_pack")
    src_c = os.path.join(REPO_ROOT, "src", "ngage", "arcade_patch.c")
    obj_o = os.path.join(REPO_ROOT, "build", "ngage", "arcade_patch.o")

    print("[1/4] Compiling ARMv4 (ARM9TDMI) Arcade backport payload...")
    compile_arcade_patch_obj(src_c, obj_o)

    print("[2/4] Linking payload into AF.APP cave + updating Symbian E32 relocations...")
    af_src = open(af_src_path, "rb").read()
    af_patched, af_info = patch_af_app_bytes(af_src, obj_o)

    mmc_app_dir = os.path.join(args.mmc_dir, "System", "Apps", "AlienFront")
    os.makedirs(mmc_app_dir, exist_ok=True)
    os.makedirs(args.out_dir, exist_ok=True)

    af_mmc_path = os.path.join(mmc_app_dir, "AF.APP")
    cfl_mmc_path = os.path.join(mmc_app_dir, "AFO.cfl")
    with open(af_mmc_path, "wb") as f:
        f.write(af_patched)

    for extra in ("AF.RSC", "AF.AIF", "AF_caption.rsc"):
        ep = os.path.join(args.canonical_dir, extra)
        if os.path.isfile(ep):
            shutil.copy2(ep, os.path.join(mmc_app_dir, extra))

    print("[3/4] Baking 15 custom PCX assets + ARCADE pills into AFO.cfl (cutting Campaign maps)...")
    cfl_src, cfl_patched, cfl_info = build_arcade_cfl(cfl_src_path, arcade_pack_dir, cfl_mmc_path)

    print("[4/4] Generating and round-trip verifying BPS v1 patches...")
    af_bps = bps_create(af_src, af_patched, "Alien Front Arcade (Nokia N-Gage) AF.APP backport")
    cfl_bps = bps_create(cfl_src, cfl_patched, "Alien Front Arcade (Nokia N-Gage) AFO.cfl asset bake")

    if bps_apply(af_src, af_bps) != af_patched:
        raise RuntimeError("AF.APP BPS round-trip verification FAILED")
    if bps_apply(cfl_src, cfl_bps) != cfl_patched:
        raise RuntimeError("AFO.cfl BPS round-trip verification FAILED")

    af_bps_path = os.path.join(args.out_dir, "alien_front_arcade_af_app.bps")
    cfl_bps_path = os.path.join(args.out_dir, "alien_front_arcade_afo_cfl.bps")
    with open(af_bps_path, "wb") as f:
        f.write(af_bps)
    with open(cfl_bps_path, "wb") as f:
        f.write(cfl_bps)

    manifest = {
        "title": "Alien Front Arcade - Nokia N-Gage ROM Patch",
        "af_app": {
            "source_sha256": sha256_bytes(af_src),
            "target_sha256": sha256_bytes(af_patched),
            "patch_file": "alien_front_arcade_af_app.bps",
            "patch_size": len(af_bps),
            "patch_sha256": sha256_bytes(af_bps),
            **af_info,
        },
        "afo_cfl": {
            "source_sha256": sha256_bytes(cfl_src),
            "target_sha256": sha256_bytes(cfl_patched),
            "patch_file": "alien_front_arcade_afo_cfl.bps",
            "patch_size": len(cfl_bps),
            "patch_sha256": sha256_bytes(cfl_bps),
            **cfl_info,
        },
    }
    manifest_path = os.path.join(args.out_dir, "patch_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"  [OK] AF.APP patched ({af_info['payload_bytes']}/{af_info['cave_bytes']} B cave, "
          f"{af_info['patches_applied']} hooks, E32 relocs {af_info['e32_relocs_before']}->{af_info['e32_relocs_after']})")
    print(f"  [OK] {af_bps_path} ({len(af_bps):,} bytes, SHA-256={sha256_bytes(af_bps)[:16]}...)")
    print(f"  [OK] AFO.cfl baked ({cfl_info['src_size']:,} -> {cfl_info['dst_size']:,} bytes, "
          f"saved {cfl_info['bytes_saved']:,} bytes, cut {cfl_info['cut_campaign_entries']} campaign entries, "
          f"+{cfl_info['added_arcade_entries']} added / {cfl_info['replaced_entries']} replaced)")
    print(f"  [OK] {cfl_bps_path} ({len(cfl_bps):,} bytes, SHA-256={sha256_bytes(cfl_bps)[:16]}...)")
    print(f"  [OK] N-Gage MMC staged at {mmc_app_dir}")


def cmd_apply(args):
    src = open(args.source, "rb").read()
    patch = open(args.patch, "rb").read()
    out = bps_apply(src, patch)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "wb") as f:
        f.write(out)
    print(f"[OK] Applied {args.patch} -> {args.output} ({len(out):,} bytes, SHA-256={sha256_bytes(out)})")


def main():
    p = argparse.ArgumentParser(description="Alien Front Arcade Nokia N-Gage ROM patcher & BPS v1 builder")
    sub = p.add_subparsers(dest="cmd", required=True)

    pb = sub.add_parser("build", help="Compile ARMv4 patch, bake AFO.cfl, emit BPS v1 patches & MMC")
    pb.add_argument("--canonical-dir", default="assets/canonical")
    pb.add_argument("--out-dir", default="dist/ngage")
    pb.add_argument("--mmc-dir", default="build/ngage_mmc")

    pa = sub.add_parser("apply", help="Apply & verify a BPS v1 patch")
    pa.add_argument("--source", required=True)
    pa.add_argument("--patch", required=True)
    pa.add_argument("--output", required=True)

    args = p.parse_args()
    if args.cmd == "build":
        cmd_build(args)
    elif args.cmd == "apply":
        cmd_apply(args)


if __name__ == "__main__":
    main()
