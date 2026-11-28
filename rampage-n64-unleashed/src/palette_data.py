"""Spec 4 + Spec 5 monster palette generator, 4x swatch preview, and MIPS palette/HUD hooks.

Reads the 9 uncompressed 512-byte RGBA5551 monster palettes directly from the
clean USA ROM (ROM 0x0FFCC0..0x100EBF), preserves all invariant eye/teeth/claw
indices verbatim, and synthesizes 5 unique media-inspired palettes per monster
(15 total, zero gold repeats):
  George (Apes — vanilla has brown, green, purple, black):
    4 = Cobalt Ape   (deep royal navy + electric cobalt blue + icy cyan muzzle)
    5 = Yeti/Albino  (frost-white fur + icy blue-grey skin, Rampage film George)
    6 = Mecha-Kong   (gunmetal steel + bright chrome highlights)
    7 = Infernal Ape (charcoal fur + molten magma orange/red)
    8 = Scarlet Ape  (deep burgundy + vivid ruby-crimson + rose highlights)
  Lizzie (Kaiju / Dinosaurs — vanilla has green, pink, blue, grey):
    4 = Classic Godzilla (deep charcoal scales + glowing electric-blue highlights)
    5 = Burning Godzilla (obsidian black + molten magma orange/red)
    6 = Reptar           (emerald-teal dinosaur + bright chartreuse-lime crest)
    7 = Mecha-Lizzie     (titanium silver + steel blue)
    8 = Crimson Rex      (deep burgundy + vivid ruby-red scales + coral highlights)
  Ralph (Werewolves / Canines — vanilla has blue, red, green, black):
    4 = Silver Werewolf  (classic horror moonlight silver-white)
    5 = Blood Moon       (deep crimson fur + obsidian shadows)
    6 = Jon Talbain      (Darkstalkers midnight blue + ice-cyan highlights)
    7 = Dire Wolf        (ash-grey + dark charcoal)
    8 = Amaterasu        (Okami arctic white + vermilion-crimson accents)
"""

from __future__ import annotations

import struct
from pathlib import Path
from .mips_asm import MipsAsm

# Verified clean ROM offsets for the 9 vanilla 512-byte RGBA5551 .pal files
VANILLA_PAL_OFFSETS: dict[str, tuple[int, int, int]] = {
    "George": (0x0FFCC0, 0x0FFEC0, 0x1000C0),
    "Lizzie": (0x1002C0, 0x1004C0, 0x1006C0),
    "Ralph":  (0x1008C0, 0x100AC0, 0x100CC0),
}

# 5 unique media-inspired 3-stop RGB color ramps per monster: (dark_rgb, mid_rgb, light_rgb)
MONSTER_THEMES: dict[
    str,
    list[tuple[str, tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]],
] = {
    "George": [
        ("CobaltApe",   (14, 34, 96),   (36, 118, 224), (148, 236, 255)),
        ("YetiAlbino",  (56, 74, 96),   (168, 192, 214),(248, 252, 255)),
        ("MechaKong",   (20, 24, 34),   (94, 108, 128), (224, 234, 244)),
        ("InfernalApe", (22, 10, 12),   (164, 36, 14),  (255, 168, 48)),
        ("ScarletApe",  (58, 8, 26),    (196, 28, 88),  (255, 168, 198)),
    ],
    "Lizzie": [
        ("Godzilla",    (14, 18, 26),   (56, 72, 92),   (96, 218, 255)),
        ("BurningGoji", (18, 8, 10),    (168, 32, 12),  (255, 174, 42)),
        ("Reptar",      (10, 56, 48),   (28, 152, 114), (186, 255, 76)),
        ("MechaLizzie", (26, 36, 52),   (114, 140, 168),(236, 244, 252)),
        ("CrimsonRex",  (54, 6, 10),    (198, 24, 32),  (255, 148, 124)),
    ],
    "Ralph": [
        ("SilverWolf",  (28, 32, 42),   (132, 144, 162),(244, 248, 255)),
        ("BloodMoon",   (24, 6, 10),    (148, 18, 28),  (246, 116, 112)),
        ("JonTalbain",  (14, 22, 68),   (44, 82, 188),  (184, 238, 255)),
        ("DireWolf",    (18, 20, 24),   (78, 82, 88),   (192, 196, 202)),
        ("Amaterasu",   (64, 16, 18),   (218, 62, 54),  (252, 248, 244)),
    ],
}


def _rgba5551_to_rgb(c: int) -> tuple[int, int, int]:
    r = ((c >> 11) & 0x1F) * 255 // 31
    g = ((c >> 6) & 0x1F) * 255 // 31
    b = ((c >> 1) & 0x1F) * 255 // 31
    return r, g, b


def _rgb_to_rgb555(r: int, g: int, b: int) -> int:
    """Pack 8-bit RGB into RWT HUD health-bar 15-bit RGB555 format (0RRRRRGGGGGBBBBB)."""
    r5 = max(0, min(31, (r * 31 + 127) // 255))
    g5 = max(0, min(31, (g * 31 + 127) // 255))
    b5 = max(0, min(31, (b * 31 + 127) // 255))
    return (r5 << 10) | (g5 << 5) | b5


# Matching HUD health-bar (fill_rgb, border_rgb) for the 15 custom palettes (indices 4..8)
HUD_BAR_COLORS: dict[str, list[tuple[tuple[int, int, int], tuple[int, int, int]]]] = {
    "George": [
        ((36, 124, 232), (0, 0, 0)),       # 4: Cobalt Ape (electric cobalt blue)
        ((216, 232, 248),(48, 64, 88)),    # 5: Yeti / Albino (ice-white + slate border)
        ((108, 124, 148),(0, 0, 0)),       # 6: Mecha-Kong (gunmetal steel)
        ((216, 64, 16),  (0, 0, 0)),       # 7: Infernal Ape (molten magma)
        ((208, 36, 96),  (0, 0, 0)),       # 8: Scarlet Ape (vivid ruby-crimson)
    ],
    "Lizzie": [
        ((56, 176, 240), (24, 32, 40)),    # 4: Classic Godzilla (atomic blue + charcoal)
        ((232, 80, 16),  (0, 0, 0)),       # 5: Burning Godzilla (magma orange)
        ((24, 176, 124), (0, 0, 0)),       # 6: Reptar (emerald-teal)
        ((176, 196, 220),(40, 56, 72)),    # 7: Mecha-Lizzie (titanium silver + steel)
        ((208, 28, 36),  (0, 0, 0)),       # 8: Crimson Rex (vivid ruby-red)
    ],
    "Ralph": [
        ((196, 208, 224),(32, 40, 56)),    # 4: Silver Werewolf (moonlight silver)
        ((184, 24, 36),  (0, 0, 0)),       # 5: Blood Moon (deep crimson)
        ((48, 96, 216),  (0, 0, 0)),       # 6: Jon Talbain (midnight sapphire)
        ((112, 118, 126),(0, 0, 0)),       # 7: Dire Wolf (ash grey)
        ((224, 64, 56),  (232, 224, 216)), # 8: Amaterasu (vermilion + ivory border)
    ],
}


def _rgb_to_rgba5551(r: int, g: int, b: int) -> int:
    r5 = max(0, min(31, (r * 31 + 127) // 255))
    g5 = max(0, min(31, (g * 31 + 127) // 255))
    b5 = max(0, min(31, (b * 31 + 127) // 255))
    return (r5 << 11) | (g5 << 6) | (b5 << 1) | 1


def _sample_ramp(
    t: float,
    c0: tuple[int, int, int],
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        u = t * 2.0
        return (
            int(c0[0] + (c1[0] - c0[0]) * u),
            int(c0[1] + (c1[1] - c0[1]) * u),
            int(c0[2] + (c1[2] - c0[2]) * u),
        )
    u = (t - 0.5) * 2.0
    return (
        int(c1[0] + (c2[0] - c1[0]) * u),
        int(c1[1] + (c2[1] - c1[1]) * u),
        int(c1[2] + (c2[2] - c1[2]) * u),
    )


def build_custom_monster_palettes(clean_rom: bytes | bytearray) -> bytes:
    """Generate 15 × 512-byte RGBA5551 palettes (George[5], Lizzie[5], Ralph[5])."""
    out = bytearray()
    for monster in ("George", "Lizzie", "Ralph"):
        o1, o2, o3 = VANILLA_PAL_OFFSETS[monster]
        p1 = struct.unpack_from(">256H", clean_rom, o1)
        p2 = struct.unpack_from(">256H", clean_rom, o2)
        p3 = struct.unpack_from(">256H", clean_rom, o3)

        # Compute min/max luminance of varying (body) entries for full ramp contrast
        body_lums: list[float] = []
        is_body = [False] * 256
        for i in range(1, 256):
            c1, c2, c3 = p1[i], p2[i], p3[i]
            if c1 == c2 == c3:
                continue
            r1, g1, b1 = (c1 >> 11) & 31, (c1 >> 6) & 31, (c1 >> 1) & 31
            r2, g2, b2 = (c2 >> 11) & 31, (c2 >> 6) & 31, (c2 >> 1) & 31
            r3, g3, b3 = (c3 >> 11) & 31, (c3 >> 6) & 31, (c3 >> 1) & 31
            lum5 = (0.299 * r1 + 0.587 * g1 + 0.114 * b1) / 31.0
            if (
                i < 64
                and lum5 > 0.25
                and max(abs(r1 - r2), abs(r1 - r3), abs(g1 - g2), abs(g1 - g3), abs(b1 - b2), abs(b1 - b3)) <= 3
            ):
                continue  # preserve near-invariant bright accents (e.g. George's amber eyes)
            is_body[i] = True
            r, g, b = _rgba5551_to_rgb(c1)
            body_lums.append(0.299 * r + 0.587 * g + 0.114 * b)
        lo_lum = min(body_lums) if body_lums else 0.0
        hi_lum = max(body_lums) if body_lums else 255.0
        span = max(1.0, hi_lum - lo_lum)

        for _name, c0, c1, c2 in MONSTER_THEMES[monster]:
            pal = [0] * 256  # index 0 = transparent 0x0000
            for i in range(1, 256):
                if not is_body[i]:
                    pal[i] = p1[i]  # preserve eyes, teeth, claws, highlights verbatim
                else:
                    r, g, b = _rgba5551_to_rgb(p1[i])
                    lum = 0.299 * r + 0.587 * g + 0.114 * b
                    t = (lum - lo_lum) / span
                    nr, ng, nb = _sample_ramp(t, c0, c1, c2)
                    pal[i] = _rgb_to_rgba5551(nr, ng, nb)
            out.extend(struct.pack(">256H", *pal))

    assert len(out) == 15 * 512
    return bytes(out)


def render_palette_preview_png(clean_rom: bytes | bytearray, custom_pals: bytes, out_path: Path) -> None:
    """Render a 4x visual swatch sheet of all 9 vanilla + 15 custom monster palettes."""
    from PIL import Image

    # 3 monsters × 8 rows (3 vanilla alts + 5 custom) × 64 first colors (4x4 px per swatch)
    swatch = 6
    cols = 64
    rows = 3 * 8
    pad_y = 8
    w = cols * swatch
    h = rows * swatch + 2 * pad_y
    img = Image.new("RGB", (w, h), (16, 16, 20))
    px = img.load()

    y_off = 0
    for m_idx, monster in enumerate(("George", "Lizzie", "Ralph")):
        o1, o2, o3 = VANILLA_PAL_OFFSETS[monster]
        pal_rows = [
            struct.unpack_from(">256H", clean_rom, o1),
            struct.unpack_from(">256H", clean_rom, o2),
            struct.unpack_from(">256H", clean_rom, o3),
        ]
        for t_idx in range(5):
            off = (m_idx * 5 + t_idx) * 512
            pal_rows.append(struct.unpack_from(">256H", custom_pals, off))

        for r_idx, pal in enumerate(pal_rows):
            py0 = y_off + r_idx * swatch
            for c_idx in range(cols):
                rgb = _rgba5551_to_rgb(pal[c_idx]) if c_idx > 0 else (24, 24, 28)
                for dy in range(swatch - 1):
                    for dx in range(swatch - 1):
                        px[c_idx * swatch + dx, py0 + dy] = rgb
        y_off += 8 * swatch + pad_y

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def emit_palette_routines(a: MipsAsm, clean_rom: bytes | bytearray) -> bytes:
    """Emit Spec 4 monster palette & HUD bar routines + 15 custom palettes into `a`."""
    custom_pals = build_custom_monster_palettes(clean_rom)

    # =========================================================================
    # S4-H6 Target: Cave_GetMonsterPalette (hooked @ 0x8006874C in FUN_80068714)
    #   Leaf routine. Entry: $a0 = default_pal, $a2 = monster_id (0..2),
    #   $v1 = color_idx (!= 0), $t7 = $a2 * 3.
    #   Returns palette pointer in $v0 (or resumes vanilla @ 0x80068754 for 1..3).
    # =========================================================================
    a.align(16)
    a.label("Cave_GetMonsterPalette")
    a.sltiu("$at", "$v1", 4)
    a.beqz("$at", "gmp_custom")
    a.nop()
    # Vanilla 1..3: execute displaced instructions and resume 0x80068754
    a.sll("$t7", "$t7", 2)
    a.sll("$t8", "$v1", 2)
    a.j(0x80068754)
    a.nop()

    a.label("gmp_custom")
    # Defensive bounds check: require $v1 < 9 and $a2 < 3
    a.sltiu("$at", "$v1", 9)
    a.beqz("$at", "gmp_default")
    a.nop()
    a.sltiu("$at", "$a2", 3)
    a.beqz("$at", "gmp_default")
    a.nop()

    # slot = $a2 * 5 + ($v1 - 4), byte_off = slot << 9 (512 bytes each)
    a.sll("$t0", "$a2", 2)
    a.addu("$t0", "$t0", "$a2")
    a.addiu("$t1", "$v1", -4)
    a.addu("$t0", "$t0", "$t1")
    a.sll("$t0", "$t0", 9)
    a.la("$v0", "g_custom_monster_pals")
    a.addu("$v0", "$v0", "$t0")
    a.jr("$ra")
    a.nop()

    a.label("gmp_default")
    a.jr("$ra")
    a.move("$v0", "$a0")

    # =========================================================================
    # S4-H7 Target: Cave_HudBarColor1 (hooked @ 0x80030C10 in FUN_80030b90)
    #   Serves matching RGB555 health-bar fill color in $t6 for custom palettes 4..8,
    #   or resumes vanilla @ 0x80030C18 for 0..3. Preserves $t0, $v1, $s0, $sp, $ra.
    # =========================================================================
    a.align(16)
    a.label("Cave_HudBarColor1")
    a.lw("$t3", -4, "$t0")
    a.sltiu("$at", "$t3", 4)
    a.beqz("$at", "hbc1_custom")
    a.nop()
    a.label("hbc1_vanilla")
    a.sll("$t2", "$v1", 3)
    a.j(0x80030C18)
    a.nop()

    a.label("hbc1_custom")
    a.sltiu("$at", "$t3", 9)
    a.beqz("$at", "hbc1_fallback")
    a.nop()
    a.addiu("$t4", "$v1", -1)
    a.sltiu("$at", "$t4", 3)
    a.beqz("$at", "hbc1_fallback")
    a.nop()
    # slot = ($v1 - 1) * 5 + ($t3 - 4), byte_off = slot * 2
    a.sll("$t5", "$t4", 2)
    a.addu("$t4", "$t5", "$t4")
    a.addiu("$t5", "$t3", -4)
    a.addu("$t4", "$t4", "$t5")
    a.sll("$t4", "$t4", 1)
    a.la("$t5", "g_hud_bar_fill_custom")
    a.addu("$t5", "$t5", "$t4")
    a.lhu("$t6", 0, "$t5")
    a.j(0x80030C2C)
    a.nop()

    a.label("hbc1_fallback")
    a.move("$t3", "$zero")
    a.b("hbc1_vanilla")
    a.nop()

    # =========================================================================
    # S4-H8 Target: Cave_HudBarColor2 (hooked @ 0x80030C88 in FUN_80030b90)
    #   Serves matching RGB555 health-bar border color in $t1 for custom palettes 4..8,
    #   or resumes vanilla @ 0x80030C90 for 0..3. Preserves $t0, $t5, $s0, $sp, $ra.
    # =========================================================================
    a.align(16)
    a.label("Cave_HudBarColor2")
    a.lw("$t7", -4, "$t0")
    a.sltiu("$at", "$t7", 4)
    a.beqz("$at", "hbc2_custom")
    a.nop()
    a.sll("$t6", "$t5", 3)
    a.j(0x80030C90)
    a.nop()

    a.label("hbc2_custom")
    a.sltiu("$at", "$t7", 9)
    a.beqz("$at", "hbc2_fallback")
    a.nop()
    a.addiu("$t8", "$t5", -1)
    a.sltiu("$at", "$t8", 3)
    a.beqz("$at", "hbc2_fallback")
    a.nop()
    # slot = ($t5 - 1) * 5 + ($t7 - 4), byte_off = slot * 2
    a.sll("$t9", "$t8", 2)
    a.addu("$t8", "$t9", "$t8")
    a.addiu("$t9", "$t7", -4)
    a.addu("$t8", "$t8", "$t9")
    a.sll("$t8", "$t8", 1)
    a.la("$t9", "g_hud_bar_border_custom")
    a.addu("$t9", "$t9", "$t8")
    a.lhu("$t1", 0, "$t9")
    a.j(0x80030CA0)
    a.nop()

    a.label("hbc2_fallback")
    a.move("$t1", "$zero")
    a.j(0x80030CA0)
    a.nop()

    # =========================================================================
    # Custom HUD Health-Bar RGB555 Tables (15 × u16 fill + 15 × u16 border)
    # =========================================================================
    fill_vals = [
        _rgb_to_rgb555(*fill_rgb)
        for m in ("George", "Lizzie", "Ralph")
        for fill_rgb, _border_rgb in HUD_BAR_COLORS[m]
    ]
    border_vals = [
        _rgb_to_rgb555(*border_rgb)
        for m in ("George", "Lizzie", "Ralph")
        for _fill_rgb, border_rgb in HUD_BAR_COLORS[m]
    ]
    a.align(4)
    a.label("g_hud_bar_fill_custom")
    a.bytes_data(struct.pack(">15H", *fill_vals) + b"\x00\x00")
    a.label("g_hud_bar_border_custom")
    a.bytes_data(struct.pack(">15H", *border_vals) + b"\x00\x00")

    # =========================================================================
    # 15 × 512-byte RGBA5551 Custom Monster Palettes (7,680 bytes, 16-byte aligned)
    # =========================================================================
    a.align(16)
    a.label("g_custom_monster_pals")
    a.bytes_data(custom_pals)

    return custom_pals
