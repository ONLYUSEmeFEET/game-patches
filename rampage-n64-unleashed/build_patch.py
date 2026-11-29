"""Build script for Rampage: World Tour Unleashed (N64).

Reads the unmodified clean USA ROM, verifies CRC32 and size, assembles the
MIPS R4300i Specs 1–4 payloads (verified via Capstone), applies guarded
hooks with `assert_and_patch`, recalculates CIC-6102 CRC1/CRC2, enforces the
diff gate against `allowed_ranges.json`, writes the patched ROM (gitignored)
and BPS patch, and verifies the BPS round-trip.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_DIR = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from tools.patchkit import (
    assert_and_patch,
    format_checksums,
    load_clean_rom,
    verify_diff,
    write_bps,
)
from src import symbols as S
from src.mips_asm import MipsAsm
from src.sram_payload import assemble_boot_trampoline, emit_sram_routines
from src.menu_payload import emit_menu_and_city_routines
from src.gameplay_payload import emit_gameplay_modifier_routines
from src.palette_data import emit_palette_routines

CLEAN_ROM_PATH = REPO_ROOT / "roms" / "Rampage - World Tour (USA).z64"
OUT_ROM_PATH = REPO_ROOT / "roms" / "Rampage - World Tour Unleashed 64.z64"
OUT_BPS_PATH = PROJECT_DIR / "Rampage - World Tour Unleashed 64 v1.1.bps"
ALLOWED_RANGES_PATH = PROJECT_DIR / "allowed_ranges.json"


def _rol32(val: int, bits: int) -> int:
    val &= 0xFFFFFFFF
    return ((val << bits) | (val >> (32 - bits))) & 0xFFFFFFFF


def compute_n64_crc_6102(rom: bytes | bytearray) -> tuple[int, int]:
    """Compute N64 CIC-6102 header CRC1 and CRC2 over ROM 0x001000..0x101000."""
    seed = 0xF8CA4DDC
    t1 = t2 = t3 = t4 = t5 = t6 = seed
    for off in range(0x001000, 0x101000, 4):
        d = struct.unpack_from(">I", rom, off)[0]
        if ((t6 + d) & 0xFFFFFFFF) < t6:
            t4 = (t4 + 1) & 0xFFFFFFFF
        t6 = (t6 + d) & 0xFFFFFFFF
        t3 = (t3 ^ d) & 0xFFFFFFFF
        r = _rol32(d, d & 0x1F)
        t5 = (t5 + r) & 0xFFFFFFFF
        if t2 > d:
            t2 = (t2 ^ r) & 0xFFFFFFFF
        else:
            t2 = (t2 ^ t6 ^ d) & 0xFFFFFFFF
        t1 = (t1 + (t5 ^ d)) & 0xFFFFFFFF
    crc1 = (t6 ^ t4 ^ t3) & 0xFFFFFFFF
    crc2 = (t5 ^ t2 ^ t1) & 0xFFFFFFFF
    return crc1, crc2


def _assemble_single(org: int, emit_fn) -> bytes:
    a = MipsAsm(org=org)
    emit_fn(a)
    code, _ = a.assemble(verify_capstone=True)
    return code


def build() -> None:
    clean = load_clean_rom(
        CLEAN_ROM_PATH,
        expected_crc32=S.CLEAN_ROM_CRC32,
        expected_size=S.CLEAN_ROM_SIZE,
    )

    # Self-test CIC-6102 CRC calculation against the unmodified clean ROM
    clean_crc1, clean_crc2 = compute_n64_crc_6102(clean)
    hdr_crc1, hdr_crc2 = struct.unpack_from(">II", clean, 0x10)
    assert (clean_crc1, clean_crc2) == (hdr_crc1, hdr_crc2), (
        f"CIC-6102 self-test failed: computed {clean_crc1:08X}/{clean_crc2:08X}, "
        f"header has {hdr_crc1:08X}/{hdr_crc2:08X}"
    )

    rom = bytearray(clean)

    # 1. Assemble combined Specs 1–4 cave payload @ CPU 0x803F0000 (ROM 0xBC8000..0xBCBFFF)
    cave_asm = MipsAsm(org=S.RAM_CAVE_CODE)
    emit_sram_routines(cave_asm)
    emit_menu_and_city_routines(cave_asm, clean)
    emit_gameplay_modifier_routines(cave_asm)
    emit_palette_routines(cave_asm, clean)
    cave_bytes, labels = cave_asm.assemble(verify_capstone=True)
    assert labels["Sram_Load"] == S.RAM_CAVE_CODE
    assert len(cave_bytes) <= S.ROM_CAVE_SIZE, (
        f"Cave payload too large: {len(cave_bytes)} > {S.ROM_CAVE_SIZE}"
    )

    print(
        f"Assembled Specs 1-6 cave: {len(cave_bytes)} / {S.ROM_CAVE_SIZE} bytes "
        f"({len(cave_bytes) * 100.0 / S.ROM_CAVE_SIZE:.1f}%)"
    )
    for name in (
        "Sram_Load", "Sram_Save", "Sram_Dma", "Cave_BootInitAndAutoLoad",
        "Cave_AutoSaveOptionsIfEnabled", "g_sram_pi_handle",
        "Cave_DrawMainItems", "Cave_CleanupMainItems", "Cave_TitleDrawUnleashed",
        "Cave_CtrlConfigExitAutoSave",
        "Cave_MenuStateDispatch", "Cave_MainMenuState0", "Cave_UnleashedEnter",
        "Cave_UnleashedLoop", "Cave_UnleashedExit",
        "Cave_EraseHighScores", "Cave_HighScoresEnter", "Cave_HighScoresLoop",
        "Cave_HighScoresExit", "Cave_ApplyCitySelect",
        "g_main_menu_7",
        "Cave_DamageScalingCurve", "Cave_CityStartDmgReset",
        "Cave_PvpGround", "Cave_PvpAir", "Cave_PvpStomp",
        "Cave_PvpProjectile", "Cave_PvpGrabEat", "Cave_PvpSpecial",
        "Cave_GetMonsterPalette", "Cave_HudBarColor1", "Cave_HudBarColor2",
        "g_custom_monster_pals",
    ):
        print(f"  {name:24s} = CPU 0x{labels[name]:08X}")

    assert_and_patch(
        rom,
        S.ROM_CAVE_START,
        b"\x00" * len(cave_bytes),
        cave_bytes,
        label="cave_rom_payload",
    )

    # === Spec 1 Hooks ===
    assert_and_patch(
        rom,
        0x065960,
        bytes.fromhex("35 EF FE 00"),
        _assemble_single(0x80064D60, lambda a: a.ori("$t7", "$t7", 0x0000)),
        label="hook_init_heap_reserve_cave",
    )
    assert_and_patch(
        rom,
        0x06237C,
        bytes.fromhex("0C 01 80 EB 00 00 00 00"),
        _assemble_single(0x8006177C, lambda a: (a.jal(S.FN_BOOT_TRAMPOLINE), a.nop())),
        label="hook_boot_load_payload",
    )

    trampoline = assemble_boot_trampoline(labels["Sram_Load"])
    expected_hook4 = bytes(clean[0x016ED0 : 0x016ED0 + len(trampoline)])
    assert expected_hook4[:16] == bytes.fromhex("27 BD FF D0 AF B2 00 1C 3C 12 80 0E 26 52 BD 64")
    assert_and_patch(
        rom,
        0x016ED0,
        expected_hook4,
        trampoline,
        label="hook_cpak_load_and_boot_trampoline",
    )
    assert_and_patch(
        rom,
        0x017354,
        bytes.fromhex("3C 0E 80 0E 95 CE BD 64"),
        _assemble_single(S.FN_CPAK_SAVE, lambda a: (a.j(labels["Sram_Save"]), a.nop())),
        label="hook_cpak_save_to_sram",
    )

    # === Spec 2 Hooks ===
    assert_and_patch(
        rom,
        0x0138C8,
        bytes.fromhex("01 D0 98 21 26 31 96 D4"),
        _assemble_single(0x80012CC8, lambda a: (a.j(labels["Cave_DrawMainItems"]), a.nop())),
        label="hook_main_menu_draw_7items",
    )
    assert_and_patch(
        rom,
        0x013AB0,
        bytes.fromhex("96 04 00 0E 0C 00 BD 9D"),
        _assemble_single(0x80012EB0, lambda a: (a.j(labels["Cave_CleanupMainItems"]), a.nop())),
        label="hook_main_menu_cleanup_7items",
    )
    assert_and_patch(
        rom,
        0x015778,
        bytes.fromhex("95 8C F7 C4 00 00 00 00"),
        _assemble_single(0x80014B78, lambda a: (a.j(labels["Cave_MenuStateDispatch"]), a.nop())),
        label="hook_menu_state_dispatch",
    )

    # === Spec 3 PvP Friendly-Fire Hooks (H2, H3, H5..H8) ===
    for rom_off, cpu_addr, orig_hex, target_lbl, hook_lbl in (
        (0x049B98, 0x80048F98, "96 2F 00 00 00 02 C0 C0", "Cave_PvpGround", "hook_pvp_ground_friendly_fire"),
        (0x04A52C, 0x8004992C, "3C 12 80 0E 26 52 BB 00", "Cave_PvpAir", "hook_pvp_air_friendly_fire"),
        (0x04D230, 0x8004C630, "3C 0E 80 0E 95 CE B7 88", "Cave_PvpStomp", "hook_pvp_stomp_friendly_fire"),
        (0x0563F4, 0x800557F4, "27 BD FF D0 AF B4 00 28", "Cave_PvpProjectile", "hook_pvp_projectile_friendly_fire"),
        (0x058AE8, 0x80057EE8, "27 BD FF B8 3C 0E 80 0E", "Cave_PvpGrabEat", "hook_pvp_grab_eat_friendly_fire"),
        (0x05A2D4, 0x800596D4, "27 BD FF C8 AF B3 00 20", "Cave_PvpSpecial", "hook_pvp_special_friendly_fire"),
    ):
        assert_and_patch(
            rom,
            rom_off,
            bytes.fromhex(orig_hex),
            _assemble_single(cpu_addr, lambda a, t=labels[target_lbl]: (a.j(t), a.nop())),
            label=hook_lbl,
        )

    # === Spec 4 Hooks (S4-H1..S4-H8) ===
    assert_and_patch(
        rom,
        0x062438,
        bytes.fromhex("0C 05 3D 92"),
        bytes.fromhex("00 00 00 00"),
        label="hook_skip_boot_warning_init",
    )
    assert_and_patch(
        rom,
        0x062440,
        bytes.fromhex("0C 05 3C A0"),
        bytes.fromhex("00 00 00 00"),
        label="hook_skip_boot_warning_loop",
    )
    assert_and_patch(
        rom,
        0x069228,
        bytes.fromhex("24 03 00 03"),
        bytes.fromhex("24 03 00 08"),
        label="hook_monster_color_wrap_underflow",
    )
    assert_and_patch(
        rom,
        0x069230,
        bytes.fromhex("28 61 00 04"),
        bytes.fromhex("28 61 00 09"),
        label="hook_monster_color_wrap_overflow",
    )
    for rom_off, cpu_addr, orig_hex, target_lbl, hook_lbl in (
        (0x06934C, 0x8006874C, "00 0F 78 80 00 03 C0 80", "Cave_GetMonsterPalette", "hook_monster_palette_lookup"),
        (0x031810, 0x80030C10, "8D 0B FF FC 00 03 50 C0", "Cave_HudBarColor1", "hook_hud_bar_color1"),
        (0x031888, 0x80030C88, "8D 0F FF FC 00 0D 70 C0", "Cave_HudBarColor2", "hook_hud_bar_color2"),
    ):
        assert_and_patch(
            rom,
            rom_off,
            bytes.fromhex(orig_hex),
            _assemble_single(cpu_addr, lambda a, t=labels[target_lbl]: (a.j(t), a.nop())),
            label=hook_lbl,
        )

    # === Spec 5 Hooks (S5-H1..S5-H5) ===
    assert_and_patch(
        rom,
        0x03900C,
        bytes.fromhex("10 41 00 10"),
        bytes.fromhex("10 00 00 10"),
        label="hook_skip_day1_rumble_msg",
    )
    assert_and_patch(
        rom,
        0x018468,
        bytes.fromhex("11 40 00 0C"),
        bytes.fromhex("10 00 00 0C"),
        label="hook_skip_autosave_rumble_msg",
    )
    for rom_off, cpu_addr, orig_hex, target_lbl, hook_lbl in (
        (0x0127F8, 0x80011BF8, "24 0F 00 01 3C 01 80 0C", "Cave_TitleDrawUnleashed", "hook_title_draw_unleashed"),
        (0x04C3C8, 0x8004B7C8, "10 20 00 03 34 01 80 00", "Cave_DamageScalingCurve", "hook_damage_scaling_curve"),
        (0x039C58, 0x80039058, "27 BD 00 18 03 E0 00 08", "Cave_CityStartDmgReset", "hook_city_start_dmg_reset"),
    ):
        assert_and_patch(
            rom,
            rom_off,
            bytes.fromhex(orig_hex),
            _assemble_single(cpu_addr, lambda a, t=labels[target_lbl]: (a.j(t), a.nop())),
            label=hook_lbl,
        )

    # === Boot Defaults (Max SFX/Music Volume + Auto-Save Enabled) & Save Menu +1 Row Up ===
    assert_and_patch(
        rom,
        0x002FB0,
        bytes.fromhex("24 0E 00 55"),
        bytes.fromhex("24 0E 00 7F"),
        label="boot_default_sfx_vol_max",
    )
    assert_and_patch(
        rom,
        0x002FC4,
        bytes.fromhex("24 0F 00 2E"),
        bytes.fromhex("24 0F 00 7F"),
        label="boot_default_music_vol_max",
    )
    assert_and_patch(
        rom,
        0x002FDC,
        bytes.fromhex("3C 01 80 0C A4 20 F7 D4 3C 01 80 08 AC 20 CE FC"),
        bytes.fromhex("24 0E 00 01 A4 2E F7 D4 3C 01 80 08 AC 2E CE FC"),
        label="boot_default_autosave_enabled",
    )
    for y_off, old_y, new_y in (
        (0x0B0652, 199, 179),  # RETURN TO MAIN MENU (unsel) — matches Unleashed Submenu Y=179
        (0x0B067E, 199, 179),  # RETURN TO MAIN MENU (sel)
        (0x0B06AA, 127, 95),   # AUTO SAVE (unsel) — matches Unleashed Submenu top Y=95
        (0x0B06CE, 127, 95),   # AUTO SAVE (sel)
        (0x0B06F2, 127, 95),   # ENABLED
        (0x0B0712, 127, 95),   # DISABLED
        (0x0B0736, 145, 115),  # RESTORE OPTIONS (unsel)
        (0x0B075E, 145, 115),  # RESTORE OPTIONS (sel)
        (0x0B0786, 163, 135),  # SAVE OPTIONS (unsel)
        (0x0B07AE, 163, 135),  # SAVE OPTIONS (sel)
        (0x0B07D6, 181, 155),  # RESTORE GAME (unsel)
        (0x0B07FE, 181, 155),  # RESTORE GAME (sel)
    ):
        assert_and_patch(
            rom,
            y_off,
            struct.pack(">H", old_y),
            struct.pack(">H", new_y),
            label=f"save_menu_y_{y_off:06X}",
        )

    assert_and_patch(
        rom,
        0x062488,
        bytes.fromhex("0C 00 08 EC 00 00 00 00"),
        _assemble_single(0x80061888, lambda a: (a.jal(labels["Cave_BootInitAndAutoLoad"]), a.nop())),
        label="hook_boot_autoload_sram",
    )

    # === Spec 6 Hooks (S6-H1, S6-H2) ===
    assert_and_patch(
        rom,
        0x0150AC,
        bytes.fromhex("0C 00 4B F0"),
        _assemble_single(0x800144AC, lambda a: a.jal(labels["Cave_CtrlConfigExitAutoSave"])),
        label="hook_ctrl_config_exit_autosave",
    )
    assert_and_patch(
        rom,
        0x038B6C,
        bytes.fromhex("24 0E 00 05"),
        bytes.fromhex("24 0E 00 78"),
        label="hook_restore_game_city_intro_timer",
    )

    # === N64 Advanced Homebrew Header & CIC-6102 CRC1/CRC2 ===
    assert_and_patch(
        rom,
        0x000034,
        bytes.fromhex("00 00 00 00"),
        bytes.fromhex("01 01 01 FF"),
        label="n64_homebrew_controllers_header",
    )
    assert_and_patch(
        rom,
        0x00003C,
        bytes.fromhex("52 50 45 00"),
        bytes.fromhex("45 44 45 30"),
        label="n64_homebrew_sram_header",
    )
    new_crc1, new_crc2 = compute_n64_crc_6102(rom)
    assert_and_patch(
        rom,
        0x000010,
        bytes.fromhex("C2 9F F9 E4 26 4B FE 7D"),
        struct.pack(">II", new_crc1, new_crc2),
        label="n64_header_crc1_crc2",
    )
    print(f"Recomputed CIC-6102 CRC1/CRC2: {new_crc1:08X} / {new_crc2:08X}")

    # Diff gate against allowed_ranges.json
    verify_diff(clean, rom, ALLOWED_RANGES_PATH)

    # Write patched ROM + BPS patch (auto round-trip verified)
    OUT_ROM_PATH.write_bytes(rom)
    bps_info = write_bps(clean, rom, OUT_BPS_PATH)
    print(format_checksums(clean, rom, bps_info))


if __name__ == "__main__":
    build()
