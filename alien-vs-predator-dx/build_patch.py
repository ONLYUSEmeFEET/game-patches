#!/usr/bin/env python3
"""Build & verify Alien vs. Predator DX (Atari Jaguar, 4 MiB -> 6 MiB flat, BPS-only)."""

from __future__ import annotations

import argparse
import sys
import zlib
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_DIR / "src"))

from jag_cry import encode_rgba_png_to_jag_rgb16
from jag_sign import JAG_SIG_LENGTH, JAG_SIG_OFFSET, sign_jaguar_rom, verify_jaguar_signature
from m68k_asm import verify_with_capstone
from patchkit import (
    assert_and_patch,
    format_checksums,
    load_clean_rom,
    verify_diff,
    write_bps,
)
from phase1_cave import (
    CAVE_CPU_BASE,
    SLOT_ACID_TICK,
    SLOT_BOOT_INIT,
    SLOT_CRY_LUTS,
    SLOT_PREDATOR_HONOR,
    SLOT_VISION_CYCLE,
    SLOT_WEAPON_CYCLE,
    assemble_dx_acid_tick,
    assemble_dx_predator_honor,
    assemble_dx_predator_vision_cycle,
    assemble_dx_weapon_cycle,
)
from phase2a_cave import (
    SLOT_INIT_EE,
    SLOT_INIT_SEED,
    SLOT_MENU_STRINGS,
    SLOT_SAFE_SPAWN,
    SLOT_SAVE_SEED,
    SLOT_SEED_LEVEL,
    assemble_dx_init_active_seed,
    assemble_dx_init_ee,
    assemble_dx_safe_spawn,
    assemble_dx_save_slot_seed,
    assemble_dx_seed_level_rng,
)
from phase2b_cave import (
    SLOT_ALIEN_KEEP_MAP,
    SLOT_AUTOMAP_HOOK,
    SLOT_FLOOR_TINT_12A,
    SLOT_FLOOR_TINT_12B,
    SLOT_FLOOR_TINT_12C,
    SLOT_FLOOR_TINT_FN,
    SLOT_OPTIONS_V2,
    SLOT_PATCH_TABLE,
    SLOT_TITLE_LOGO,
    SLOT_TITLE_LOGO_DATA,
    TITLE_LOGO_H,
    TITLE_LOGO_W,
    assemble_dx_alien_keep_map,
    assemble_dx_automap_hook,
    assemble_dx_boot_init_v3,
    assemble_dx_floor_tint_12a,
    assemble_dx_floor_tint_12b,
    assemble_dx_floor_tint_12c,
    assemble_dx_tint_wall_panel,
    assemble_dx_title_logo_hook,
)
from phase2c_cave import (
    SLOT_COMPACT_OP,
    SLOT_RAND_CORPSES,
    SLOT_RAND_FLOOR,
    SLOT_ROGUELIKE_DEATH,
    assemble_dx_compact_op_hook,
    assemble_dx_randomizer_corpses,
    assemble_dx_randomizer_floor,
    assemble_dx_roguelike_death,
)
from phase3_cave import (
    ALL_DRAM_HOOKS_V3,
    SLOT_MM_DISPATCH,
    SLOT_MM_DOWN_LIM,
    SLOT_MM_OPTIONS,
    SLOT_MM_STRINGS,
    SLOT_PAUSE_LATCH_CONSUME,
    SLOT_PAUSE_LATCH_POLL,
    assemble_dx_main_menu_dispatch,
    assemble_dx_main_menu_down_lim,
    assemble_dx_main_menu_options,
    assemble_dx_options_menu_v3,
    assemble_dx_pause_latch_consume,
    assemble_dx_pause_latch_poll,
    build_ingame_strings_v3,
    build_main_menu_strings_v3,
    build_patch_table_v3,
)

VERSION = "1.1"
EXPECTED_SRC_CRC32 = "DC187F82"
EXPECTED_SRC_SIZE = 0x400000  # 4 MiB headered .j64
EXPANDED_ROM_SIZE = 0x600000  # 6 MiB flat ($800000-$DFFFFF)
CAVE_FILE_OFFSET = 0x400000   # Maps to Jaguar CPU address $00C00000
BOOT_JMP_OFFSET = 0x0020A6    # $8020A6: jmp $00008000.l
GZIP_CHUNK1_OFFSET = 0x003804
GZIP_CHUNK2_OFFSET = 0x00E840
DRAM_BASE_ADDR = 0x00008000

# Sublevel CRY chroma deltas: (delta_c, delta_r)
SUBLEVEL_DELTAS: tuple[tuple[int, int], ...] = (
    (0, 0),    # Sublevel 1: Standard Steel (Vanilla)
    (-2, +2),  # Sublevel 2: Cold Industrial Blue
    (-2, -2),  # Sublevel 3: Bio-Lab Sickly Green
    (+2, -2),  # Sublevel 4: Reactor Amber / Rust
    (+3, +1),  # Sublevel 5: Deep Hive Crimson
    (-3, 0),   # Airducts:   Damp Teal / Cyan
)


def generate_cry_luts() -> bytes:
    """Generate 6 x 256-byte saturation-protected CRY chroma LUTs (1,536 bytes total).

    Only neutral/low-saturation steel wall pixels (|C-8| <= 3 and |R-8| <= 3) are tinted;
    saturated wall signs (CAFETERIA, ELEVATOR, etc.), hazard stripes, and lights pass through
    unchanged so their original retail colors stay crisp.
    """
    data = bytearray()
    for delta_c, delta_r in SUBLEVEL_DELTAS:
        for old_cr in range(256):
            c = (old_cr >> 4) & 0x0F
            r = old_cr & 0x0F
            if abs(c - 8) <= 3 and abs(r - 8) <= 3:
                new_c = max(0, min(15, c + delta_c))
                new_r = max(0, min(15, r + delta_r))
                data.append((new_c << 4) | new_r)
            else:
                data.append(old_cr)
    return bytes(data)


def verify_unpacked_dram_hooks(base_rom: bytes) -> None:
    """Decompress the retail gzip chunks and assert exact original DRAM bytes for all hooks."""
    c1 = zlib.decompressobj(-15).decompress(base_rom[GZIP_CHUNK1_OFFSET + 10 :])
    c2 = zlib.decompressobj(-15).decompress(base_rom[GZIP_CHUNK2_OFFSET + 10 :])
    dram = bytearray(c1 + c2)
    for hook in ALL_DRAM_HOOKS_V3:
        dram_off = hook.dram_addr - DRAM_BASE_ADDR
        assert_and_patch(
            dram,
            dram_off,
            expected=hook.expected,
            replacement=hook.replacement,
            label=hook.label,
        )


def build_dx_cave(*, dump_asm: bool = False) -> bytes:
    """Assemble all Phase 1 + 2A + 2B + 2C + 3 routines, strings, patch table, and assets."""
    boot_code = assemble_dx_boot_init_v3()
    patch_table = build_patch_table_v3()
    menu_strings_blob, str_addrs = build_ingame_strings_v3()
    mm_strings_blob, mm_addrs = build_main_menu_strings_v3()
    automap_code = assemble_dx_automap_hook()
    options_v3_code = assemble_dx_options_menu_v3(str_addrs)
    mm_options_code = assemble_dx_main_menu_options(mm_addrs)

    code_routines: list[tuple[str, int, bytes]] = [
        ("dx_boot_init_v3", SLOT_BOOT_INIT, boot_code),
        ("dx_acid_tick", SLOT_ACID_TICK, assemble_dx_acid_tick()),
        ("dx_predator_honor", SLOT_PREDATOR_HONOR, assemble_dx_predator_honor()),
        ("dx_weapon_cycle", SLOT_WEAPON_CYCLE, assemble_dx_weapon_cycle()),
        ("dx_predator_vision_cycle", SLOT_VISION_CYCLE, assemble_dx_predator_vision_cycle()),
        ("dx_init_ee", SLOT_INIT_EE, assemble_dx_init_ee()),
        ("dx_save_slot_seed", SLOT_SAVE_SEED, assemble_dx_save_slot_seed()),
        ("dx_init_active_seed", SLOT_INIT_SEED, assemble_dx_init_active_seed()),
        ("dx_seed_level_rng", SLOT_SEED_LEVEL, assemble_dx_seed_level_rng()),
        ("dx_safe_spawn", SLOT_SAFE_SPAWN, assemble_dx_safe_spawn()),
        ("dx_alien_keep_map", SLOT_ALIEN_KEEP_MAP, assemble_dx_alien_keep_map()),
        ("dx_floor_tint_12a", SLOT_FLOOR_TINT_12A, assemble_dx_floor_tint_12a()),
        ("dx_floor_tint_12b", SLOT_FLOOR_TINT_12B, assemble_dx_floor_tint_12b()),
        ("dx_floor_tint_12c", SLOT_FLOOR_TINT_12C, assemble_dx_floor_tint_12c()),
        ("dx_tint_wall_panel", SLOT_FLOOR_TINT_FN, assemble_dx_tint_wall_panel()),
        ("dx_automap_hook", SLOT_AUTOMAP_HOOK, automap_code),
        ("dx_title_logo_hook", SLOT_TITLE_LOGO, assemble_dx_title_logo_hook()),
        ("dx_roguelike_death", SLOT_ROGUELIKE_DEATH, assemble_dx_roguelike_death()),
        ("dx_randomizer_corpses", SLOT_RAND_CORPSES, assemble_dx_randomizer_corpses()),
        ("dx_randomizer_floor", SLOT_RAND_FLOOR, assemble_dx_randomizer_floor()),
        ("dx_compact_op_hook", SLOT_COMPACT_OP, assemble_dx_compact_op_hook()),
        ("dx_pause_latch_poll", SLOT_PAUSE_LATCH_POLL, assemble_dx_pause_latch_poll()),
        ("dx_pause_latch_consume", SLOT_PAUSE_LATCH_CONSUME, assemble_dx_pause_latch_consume()),
        ("dx_options_menu_v3", SLOT_OPTIONS_V2, options_v3_code),
        ("dx_main_menu_down_lim", SLOT_MM_DOWN_LIM, assemble_dx_main_menu_down_lim()),
        ("dx_main_menu_dispatch", SLOT_MM_DISPATCH, assemble_dx_main_menu_dispatch()),
        ("dx_main_menu_options", SLOT_MM_OPTIONS, mm_options_code),
    ]
    verify_with_capstone(code_routines)

    cry_luts = generate_cry_luts()
    title_logo_rgb16, _ = encode_rgba_png_to_jag_rgb16(
        PROJECT_DIR / "assets" / "dx_logo.png", TITLE_LOGO_W, TITLE_LOGO_H
    )
    assert len(title_logo_rgb16) == TITLE_LOGO_W * TITLE_LOGO_H * 2
    cave_end = (SLOT_MM_OPTIONS - CAVE_CPU_BASE) + len(mm_options_code)
    cave = bytearray(b"\xFF" * cave_end)

    for name, cpu_addr, code in code_routines:
        off = cpu_addr - CAVE_CPU_BASE
        cave[off : off + len(code)] = code
        if dump_asm:
            from capstone import CS_ARCH_M68K, CS_MODE_M68K_000, Cs

            md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
            print(f"\n=== {name} (${cpu_addr:06X}, {len(code)} B) ===")
            for ins in md.disasm(code, cpu_addr):
                print(f"  {ins.address:06X}: {ins.bytes.hex():16s} {ins.mnemonic} {ins.op_str}")

    # Write relocated patch table, menu strings, and CRY LUTs
    tbl_off = SLOT_PATCH_TABLE - CAVE_CPU_BASE
    cave[tbl_off : tbl_off + len(patch_table)] = patch_table

    str_off = SLOT_MENU_STRINGS - CAVE_CPU_BASE
    cave[str_off : str_off + len(menu_strings_blob)] = menu_strings_blob

    lut_off = SLOT_CRY_LUTS - CAVE_CPU_BASE
    cave[lut_off : lut_off + len(cry_luts)] = cry_luts

    logo_off = SLOT_TITLE_LOGO_DATA - CAVE_CPU_BASE
    cave[logo_off : logo_off + len(title_logo_rgb16)] = title_logo_rgb16

    mm_str_off = SLOT_MM_STRINGS - CAVE_CPU_BASE
    cave[mm_str_off : mm_str_off + len(mm_strings_blob)] = mm_strings_blob
    return bytes(cave)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Alien vs. Predator DX ROM & BPS patch.")
    parser.add_argument(
        "--src",
        type=Path,
        default=REPO_ROOT / "roms" / "Alien vs Predator (World).j64",
        help="Clean 4 MiB .j64 base ROM path",
    )
    parser.add_argument(
        "--out-rom",
        type=Path,
        default=REPO_ROOT / "roms" / "Alien vs Predator DX.j64",
        help="Patched 6 MiB .j64 output path",
    )
    parser.add_argument(
        "--out-bps",
        type=Path,
        default=PROJECT_DIR / f"Alien vs Predator DX v{VERSION}.bps",
        help="Output .bps patch path",
    )
    parser.add_argument(
        "--dump-asm",
        action="store_true",
        help="Print Capstone 68000 disassembly of all emitted cave routines",
    )
    args = parser.parse_args()

    base = load_clean_rom(
        args.src,
        expected_crc32=EXPECTED_SRC_CRC32,
        expected_size=EXPECTED_SRC_SIZE,
    )

    # 0. Assert original DRAM bytes inside unpacked retail gzip chunks before patching
    verify_unpacked_dram_hooks(base)
    verify_jaguar_signature(base)

    base_padded = base + (b"\xFF" * (EXPANDED_ROM_SIZE - len(base)))
    rom = bytearray(base_padded)

    # 1. Redirect boot stub after gzip DRAM decompression: jmp $00008000.l -> jmp $00C00000.l
    assert_and_patch(
        rom,
        BOOT_JMP_OFFSET,
        expected=bytes.fromhex("4EF900008000"),
        replacement=bytes.fromhex("4EF900C00000"),
        label="hook_boot_jmp_to_dx_cave",
    )

    # 2. Inject DX expansion cave at $C00000 (file offset 0x400000)
    cave = build_dx_cave(dump_asm=args.dump_asm)
    rom[CAVE_FILE_OFFSET : CAVE_FILE_OFFSET + len(cave)] = cave

    # 2b. Re-sign 0x0000..0x028A with Atari Jaguar RSA-519 / big-endian MD5 for real-hardware BIOS.
    #     Use the retail 4 MiB window ($008002C0..$00C00000) so the GPU MD5 loop matches retail AvP's
    #     exact boot timing and never exceeds the Jaguar Boot ROM timeout or 4 MiB boot-time mapping.
    sig = sign_jaguar_rom(rom, hash_end_offset=EXPECTED_SRC_SIZE)
    rom[JAG_SIG_OFFSET : JAG_SIG_OFFSET + JAG_SIG_LENGTH] = sig
    sig_start, sig_end = verify_jaguar_signature(rom)
    print(f"Jaguar Boot Signature: VALID (${sig_start:08X}..${sig_end:08X}, 651 B RSA/MD5)")

    # 3. Diff gate against allowed_ranges.json
    report = verify_diff(
        base_padded,
        rom,
        PROJECT_DIR / "allowed_ranges.json",
    )
    if not report.passed:
        return 1

    # 4. Write 6 MiB patched ROM & verified BPS patch (against original 4 MiB base)
    args.out_rom.parent.mkdir(parents=True, exist_ok=True)
    args.out_rom.write_bytes(rom)
    write_bps(base, rom, args.out_bps)

    print(f"\n[OK] Built Alien vs. Predator DX v{VERSION}")
    print(f"  ROM: {args.out_rom} ({len(rom)} bytes)")
    print(f"  BPS: {args.out_bps}")
    print(format_checksums(base, bytes(rom)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
