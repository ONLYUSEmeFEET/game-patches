#!/usr/bin/env python3
"""Build & verify Gojira: Kaijuu Dairantou Advance (English) – clean 4 MB, 0-ASM localization."""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

from PIL import Image

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from patchkit import (
    assert_and_patch,
    check_version_sync,
    format_checksums,
    load_clean_rom,
    validate_palette_pixels,
    verify_diff,
    write_bps,
)

VERSION = "1.0"
EXPECTED_JPN_CRC32 = "3157A4FC"
EXPECTED_JPN_SIZE = 0x400000
EXPECTED_USA_CRC32 = "EADE083F"
EXPECTED_USA_SIZE = 0x400000

JPN_ARCHIVE_BASE = 0x111A18
USA_ARCHIVE_BASE = 0x111D38
CAVE_BASE = 0x3D2D00
CAVE_END = 0x400000

# Verified 1-to-1 localized UI sprites (JPN archive idx -> USA English archive idx)
UI_SPRITE_REDIRECTS: list[tuple[int, int, str]] = [
    (115, 128, "ui_115_from_usa_128"),
    (214, 133, "ui_hud_banners_ready_pause"),
    (215, 131, "ui_monster_select_stat_bars_215"),
    (219, 146, "ui_219_from_usa_146"),
    (220, 93,  "ui_custom_mode_title_220"),
    (221, 204, "ui_custom_mode_header"),
    (222, 48,  "ui_monster_select_header"),
    (223, 57,  "ui_results_total_score_223"),
    (224, 122, "ui_224_from_usa_122"),
    (225, 98,  "ui_225_from_usa_98"),
    (226, 56,  "ui_226_from_usa_56"),
    (227, 97,  "ui_227_from_usa_97"),
    (232, 129, "ui_232_from_usa_129"),
    (233, 126, "ui_stage_names_233"),
    (235, 198, "ui_235_from_usa_198"),
    (241, 207, "ui_rage_attacks_level_241"),
    (390, 364, "ui_press_start_390"),
    (391, 366, "ui_licensed_by_nintendo_391"),
]

# Crisp 5x7 uppercase bitmap font for JPN-exclusive Rule Select pill buttons
_PILL_FONT_5X7: dict[str, list[str]] = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}

# Condensed 3x7 font for Custom Mode & 3P/4P VS KIRYU label
_CUSTOM_FONT_3X7: dict[str, list[str]] = {
    "I": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "K": ["#.#", "#.#", "##.", "##.", "#.#", "#.#", "#.#"],
    "R": ["##.", "#.#", "#.#", "##.", "#.#", "#.#", "#.#"],
    "U": ["#.#", "#.#", "#.#", "#.#", "#.#", "#.#", "###"],
    "Y": ["#.#", "#.#", "#.#", ".#.", ".#.", ".#.", ".#."],
    " ": ["..", "..", "..", "..", "..", "..", ".."],
}

# Vanilla 3x5 WayForward Battle HUD font (matches GODZILLA/RODAN/MOTHRA/KING GHIDORAH/MEGALON in USA[12])
_HUD_FONT_3X5: dict[str, list[str]] = {
    "K": ["#.#", "##.", "#..", "##.", "#.#"],
    "I": ["#", "#", "#", "#", "#"],
    "R": ["##.", "#.#", "##.", "##.", "#.#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."],
    "U": ["#.#", "#.#", "#.#", "#.#", ".#."],
}

OAM_DIMS: dict[tuple[int, int], tuple[int, int]] = {
    (0, 0): (8, 8),   (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8),  (1, 1): (32, 8),  (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16),  (2, 1): (8, 32),  (2, 2): (16, 32), (2, 3): (32, 64),
}


def get_archive_entry(data: bytes, base: int, idx: int) -> bytes:
    first_off = struct.unpack_from("<I", data, base + 4)[0]
    count = first_off // 4
    off = struct.unpack_from("<I", data, base + idx * 4)[0]
    end_off = len(data) - base
    for j in range(idx + 1, count):
        o2 = struct.unpack_from("<I", data, base + j * 4)[0]
        if o2 > off:
            end_off = o2
            break
    return data[base + off : base + end_off]


def _rewrite_story_dialogue_table(base_table: bytes) -> bytes:
    """Replace MECHAGODZILLA/MECHAGODZILA -> KIRYU in Kiryu's 7 Story Mode sections and fix
    repeating USA localization typos ('OH THE MOON' -> 'ON THE MOON', 'AFFECTS OF' -> 'EFFECTS OF'),
    preserving the exact 493-line layout, '#' marker indices, and <= 24-char Connie Matsu box width.
    """
    n_lines = len(base_table) // 32
    lines = [base_table[i * 32 : (i + 1) * 32].rstrip(b"\x00").decode("ascii") for i in range(n_lines)]

    # Fix obvious USA typos in-place (exact same character lengths!)
    for idx, ln in enumerate(lines):
        if "OH THE MOON" in ln:
            lines[idx] = ln.replace("OH THE MOON", "ON THE MOON")
        if "THE AFFECTS OF" in ln:
            lines[idx] = ln.replace("THE AFFECTS OF", "THE EFFECTS OF")

    # Locate '#' section spans
    sec_starts = [i for i, ln in enumerate(lines) if ln.startswith("#")]
    sec_spans = [
        (st, sec_starts[si + 1] if si + 1 < len(sec_starts) else n_lines - 1)
        for si, st in enumerate(sec_starts)
    ]

    def wrap_paragraph(text: str, max_w: int, max_lines: int) -> list[str]:
        words = text.split()
        out_l: list[str] = []
        cur = ""
        for w in words:
            if not cur:
                cur = w
            elif len(cur) + 1 + len(w) <= max_w:
                cur += " " + w
            else:
                out_l.append(cur)
                cur = w
        if cur:
            out_l.append(cur)
        if len(out_l) > max_lines and max_w < 26:
            return wrap_paragraph(text, 26, max_lines)
        while len(out_l) > max_lines:
            tail = out_l.pop()
            if len(out_l[-1]) + 1 + len(tail) <= 28:
                out_l[-1] = out_l[-1] + " " + tail
            else:
                out_l[-1] = (out_l[-1] + " " + tail)[:28]
        while len(out_l) < max_lines:
            out_l.append("")
        return out_l

    # Kiryu Story sections: 5, 12, 18, 24, 30, 37, 44
    for sec_idx in (5, 12, 18, 24, 30, 37, 44):
        st, en = sec_spans[sec_idx]
        i = st + 1
        while i < en:
            if not lines[i]:
                i += 1
                continue
            j = i
            while j < en and lines[j]:
                j += 1
            para = " ".join(lines[i:j])
            if "MECHAGODZILLA" in para or "MECHAGODZILA" in para:
                updated = para.replace("MECHAGODZILLA", "KIRYU").replace("MECHAGODZILA", "KIRYU")
                lines[i:j] = wrap_paragraph(updated, 24, j - i)
            i = j

    out = bytearray()
    for ln in lines:
        raw = ln.encode("ascii")[:31]
        out.extend(raw.ljust(32, b"\x00"))
    assert len(out) == len(base_table)
    return bytes(out)


def build_english_text_table(usa_bytes: bytes) -> bytes:
    """Build AG4J's 493 x 32-byte English text table from USA slot 0 + 9 JPN Rule Select lines."""
    header_lines = [
        "NORMAL RULE:",
        "STANDARD GAMEPLAY",
        "RULES.",
        "SURVIVAL RULE:",
        "NO HEALTH RECOVERY",
        "OR CONTINUES!",
        "ADRENALINE RULE:",
        "SPECIAL GAUGE FILLS",
        "FASTER THAN NORMAL!",
    ]
    out = bytearray()
    for line in header_lines:
        raw = line.encode("ascii")
        if len(raw) > 31:
            raise ValueError(f"Line too long (>31 chars): {line!r}")
        out.extend(raw.ljust(32, b"\x00"))

    # Copy all 484 lines from USA slot 0 (0x032854..0x0364D4, ending with '~'), preserving vanilla Options text
    usa_slot0 = usa_bytes[0x032854:0x0364D4]
    assert usa_slot0[:11] == b"STORY MODE:", "USA text table anchor mismatch!"
    assert usa_slot0[-32] == 0x7E, "USA text table '~' terminator mismatch!"
    out.extend(usa_slot0)

    table = _rewrite_story_dialogue_table(bytes(out))

    # Strict audit: 0 non-ASCII / '@' bytes, 0 leftover MECHAGODZILLA/MECHAGODZILA/typos
    bad = [b for b in table if b >= 0x80 or b == 0x40]
    assert not bad, f"Unexpected non-ASCII/@ bytes in English text table: {len(bad)}"
    text_blob = table.decode("ascii")
    for forbidden in ("MECHAGODZILLA", "MECHAGODZILA", "OH THE MOON", "AFFECTS OF"):
        assert forbidden not in text_blob, f"Forbidden string {forbidden!r} still present in text table!"
    return table


def _render_rule_pill_tiles(template_frame: bytes, text: str) -> bytes:
    """Take a 0x400-byte (32-tile) USA[124] pill frame and draw English text on OBJs 0..2 (80x16)."""
    tiles = bytearray(template_frame)
    grid = [[0] * 80 for _ in range(16)]

    def _read_tile(tidx: int, ox: int, oy: int) -> None:
        tb = tidx * 32
        for py in range(8):
            for pxx in range(4):
                b = tiles[tb + py * 4 + pxx]
                grid[oy + py][ox + pxx * 2] = b & 0xF
                grid[oy + py][ox + pxx * 2 + 1] = b >> 4

    def _write_tile(tidx: int, ox: int, oy: int) -> None:
        tb = tidx * 32
        for py in range(8):
            for pxx in range(4):
                c0 = grid[oy + py][ox + pxx * 2] & 0xF
                c1 = grid[oy + py][ox + pxx * 2 + 1] & 0xF
                tiles[tb + py * 4 + pxx] = c0 | (c1 << 4)

    for obj, ox_base, w_tiles in ((0, 0, 4), (8, 32, 4), (16, 64, 2)):
        for ty in range(2):
            for tx in range(w_tiles):
                _read_tile(obj + ty * w_tiles + tx, ox_base + tx * 8, ty * 8)

    for y in range(2, 14):
        for x in range(0, 70):
            if grid[y][x] != 0:
                grid[y][x] = 7

    cx = 2
    for ch in text.upper():
        glyph = _PILL_FONT_5X7.get(ch, _PILL_FONT_5X7[" "])
        w = 3 if ch == " " else 5
        for gy, row in enumerate(glyph):
            for gx in range(w):
                if row[gx] == "#" and (cx + gx) < 70:
                    grid[5 + gy][cx + gx] = 1
        cx += w + 1

    for obj, ox_base, w_tiles in ((0, 0, 4), (8, 32, 4), (16, 64, 2)):
        for ty in range(2):
            for tx in range(w_tiles):
                _write_tile(obj + ty * w_tiles + tx, ox_base + tx * 8, ty * 8)

    for tidx in (23, 27):
        tb = tidx * 32
        for py in range(8):
            for pxx in range(4):
                b = tiles[tb + py * 4 + pxx]
                c0, c1 = b & 0xF, b >> 4
                if c0 in (1, 2, 3, 4, 5, 6, 14):
                    c0 = 7
                if c1 in (1, 2, 3, 4, 5, 6, 14):
                    c1 = 7
                tiles[tb + py * 4 + pxx] = c0 | (c1 << 4)
    return bytes(tiles)


def build_english_mode_pills_22f(usa124: bytes) -> bytes:
    """Build 22-frame English Mode/Rule pill pack from USA[124] (19f) + 3 Rule Select pills."""
    bpp, max_oam, max_tile, n_usa = struct.unpack_from("<4H", usa124, 0)
    assert n_usa == 19
    u_tile_off, u_tile_sz = struct.unpack_from("<2I", usa124, 8)
    oam0_off = struct.unpack_from("<I", usa124, 16)[0]
    oam_stride = struct.unpack_from("<I", usa124, 28)[0] - oam0_off
    assert oam_stride == 56

    extra_labels = ("NORMAL RULE", "SURVIVAL", "ADRENALINE")
    n_new = n_usa + len(extra_labels)  # 22
    new_oam_base = 16 + n_new * 12
    new_tile_off = (new_oam_base + n_new * oam_stride + 3) & ~3
    new_tile_sz = n_new * 0x400

    out = bytearray()
    out.extend(struct.pack("<4H2I", bpp, max_oam, max_tile, n_new, new_tile_off, new_tile_sz))
    for f in range(n_new):
        out.extend(struct.pack("<3I", new_oam_base + f * oam_stride, f * 0x400, 0x400))

    out.extend(usa124[oam0_off : oam0_off + n_usa * oam_stride])
    oam_template = usa124[oam0_off : oam0_off + oam_stride]
    for _ in extra_labels:
        out.extend(oam_template)
    while len(out) < new_tile_off:
        out.append(0)

    out.extend(usa124[u_tile_off : u_tile_off + u_tile_sz])
    tmpl_tiles = usa124[u_tile_off : u_tile_off + 0x400]
    for label in extra_labels:
        out.extend(_render_rule_pill_tiles(tmpl_tiles, label))
    return bytes(out)


def build_english_mode_headers_4f(usa95: bytes) -> bytes:
    """Build 4-frame English Mode & Rule Headers (JPN[234]) from USA[95] (3f) + frame 0."""
    bpp, mo, mt, nf, toff, _ = struct.unpack_from("<4H2I", usa95, 0)
    assert nf == 3
    oam_blocks: list[bytes] = []
    tile_blocks: list[bytes] = []
    for f in range(nf):
        oam_off, fto, ftl = struct.unpack_from("<3I", usa95, 16 + f * 12)
        cnt = struct.unpack_from("<H", usa95, oam_off + 24)[0]
        oam_blocks.append(usa95[oam_off : oam_off + 26 + cnt * 6])
        tile_blocks.append(usa95[toff + fto : toff + fto + ftl])
    oam_blocks.append(oam_blocks[0])
    tile_blocks.append(tile_blocks[0])
    return _pack_sprite_blob(bpp, mo, mt, oam_blocks, tile_blocks)


def _pack_sprite_blob(
    bpp: int, max_oam: int, max_tile: int, oam_blocks: list[bytes], tile_blocks: list[bytes]
) -> bytes:
    nf = len(oam_blocks)
    cur = 16 + nf * 12
    oam_offs: list[int] = []
    for ob in oam_blocks:
        oam_offs.append(cur)
        cur += len(ob)
    while cur % 4 != 0:
        cur += 1
    toff = cur

    tile_offs: list[int] = []
    tcur = 0
    for tb in tile_blocks:
        tile_offs.append(tcur)
        tcur += len(tb)

    out = bytearray()
    out.extend(struct.pack("<4H2I", bpp, max_oam, max_tile, nf, toff, tcur))
    for f in range(nf):
        out.extend(struct.pack("<3I", oam_offs[f], tile_offs[f], len(tile_blocks[f])))
    for ob in oam_blocks:
        out.extend(ob)
    while len(out) < toff:
        out.append(0)
    for tb in tile_blocks:
        out.extend(tb)
    return bytes(out)


def build_big_nameplate_229_9f(usa147: bytes) -> bytes:
    """Build 9-frame 4bpp Monster Select / 2P VS / Winner Nameplates (JPN[229]) from USA[147],
    preserving all 8 other vanilla WayForward logos verbatim and replacing f3 with KIRYU™.
    """
    bpp, mo, mt, nf, toff, _ = struct.unpack_from("<4H2I", usa147, 0)
    assert bpp == 0x0F00 and nf == 9

    oam_blocks: list[bytes] = []
    tile_blocks: list[bytes] = []
    for f in range(nf):
        oam_off, fto, ftl = struct.unpack_from("<3I", usa147, 16 + f * 12)
        cnt = struct.unpack_from("<H", usa147, oam_off + 24)[0]
        oam_blocks.append(usa147[oam_off : oam_off + 26 + cnt * 6])
        tile_blocks.append(usa147[toff + fto : toff + fto + ftl])

    hdr24 = oam_blocks[2][:24]

    def dec_u147(f_idx: int, ox_c: int) -> list[list[int]]:
        oam_o, fto_u, ftl_u = struct.unpack_from("<3I", usa147, 16 + f_idx * 12)
        cnt_u = struct.unpack_from("<H", usa147, oam_o + 24)[0]
        xs_u = struct.unpack_from(f"<{cnt_u}h", usa147, oam_o + 26)
        ys_u = struct.unpack_from(f"<{cnt_u}h", usa147, oam_o + 26 + cnt_u * 2)
        at_u = struct.unpack_from(f"<{cnt_u}H", usa147, oam_o + 26 + cnt_u * 4)
        t_u = usa147[toff + fto_u : toff + fto_u + ftl_u]
        g_u = [[0] * 200 for _ in range(24)]
        for i in reversed(range(cnt_u)):
            x, y, a = xs_u[i], ys_u[i], at_u[i]
            w, h = OAM_DIMS[((a >> 10) & 3, (a >> 12) & 3)]
            tid = a & 0x3FF
            for ty in range(h // 8):
                for tx in range(w // 8):
                    tb = t_u[(tid + ty * (w // 8) + tx) * 32 : (tid + ty * (w // 8) + tx + 1) * 32]
                    for py in range(8):
                        for px in range(8):
                            b = tb[py * 4 + (px >> 1)]
                            v = (b >> 4) if (px & 1) else (b & 0xF)
                            gx, gy = ox_c + x + tx * 8 + px, 12 + y + ty * 8 + py
                            if v and 0 <= gx < 200 and 0 <= gy < 24:
                                g_u[gy][gx] = v
        return g_u

    g1 = dec_u147(1, 60)  # KING GHIDORAH™
    g2 = dec_u147(2, 40)  # RODAN™

    def blit(dst: list[list[int]], src: list[list[int]], sx0: int, sx1: int, dx: int) -> int:
        for y in range(2, 22):
            for sx in range(sx0, sx1 + 1):
                v = src[y][sx]
                if v and 0 <= dx + (sx - sx0) < len(dst[0]):
                    dst[y][dx + (sx - sx0)] = v
        return dx + (sx1 - sx0 + 1)

    bmp_y = (
        "FFFFFFFFF", "FDBFFFDBF", "F116F611F", "F116F611F",
        "F118F811F", "F4118114F", "FF11111FF", "FF61116FF",
        "FFF111FFF", "FFF111FFF", "FFF111FFF", "FFF111FFF",
        "FFF111FFF", "FFF111FFF", "FFF111FFF", "FFF848FFF",
        "FFFFFFFFF", ".FFFFFFF.",
    )

    gr_k = [[0] * 96 for _ in range(24)]
    cx = blit(gr_k, g1, 13, 22, 0)
    cx = blit(gr_k, g1, 23, 27, cx)
    cx = blit(gr_k, g2, 17, 25, cx)
    for dy, row in enumerate(bmp_y):
        for lx, ch in enumerate(row):
            if ch != ".":
                gr_k[3 + dy][cx + lx] = int(ch, 16)
    cx += len(bmp_y[0])
    u_x = cx
    for y in range(3, 21):
        for sx in range(26, 35):
            lx = sx - 26
            v = g2[y][sx]
            if 3 <= lx <= 5 and y <= 8:
                v = 0
            if v:
                gr_k[y][u_x + lx] = v
    for y in range(3, 10):
        gr_k[y][u_x + 4] = 0xF if y == 9 else 0
    for y in range(3, 9):
        gr_k[y][u_x + 3] = 0xF if y >= 5 else 0
        gr_k[y][u_x + 5] = 0xF if y >= 5 else 0
    cx = u_x + 11
    for y in range(3, 6):
        for sx in range(66, 73):
            if g2[y][sx]:
                gr_k[y][cx + (sx - 66)] = g2[y][sx]

    cols = [x for x in range(96) if any(gr_k[y][x] for y in range(24))]
    x0, x1 = min(cols), max(cols)
    shift = max(0, (112 - (x1 - x0 + 1)) // 2)
    cgrid = [[0] * 112 for _ in range(24)]
    for y in range(24):
        for x in range(x0, x1 + 1):
            cgrid[y][shift + (x - x0)] = gr_k[y][x]

    tiles = bytearray(42 * 32)
    for ox_px, oy_px, tw, th, base_t in (
        (0,  0, 4, 2,  0), (32, 0, 4, 2,  8), (64, 0, 4, 2, 16), (96, 0, 2, 2, 24),
        (0, 16, 4, 1, 28), (32,16, 4, 1, 32), (64,16, 4, 1, 36), (96,16, 2, 1, 40),
    ):
        for ty in range(th):
            for tx in range(tw):
                tb = (base_t + ty * tw + tx) * 32
                for py in range(8):
                    for px in range(4):
                        c0 = cgrid[oy_px + ty * 8 + py][ox_px + tx * 8 + px * 2] & 0xF
                        c1 = cgrid[oy_px + ty * 8 + py][ox_px + tx * 8 + px * 2 + 1] & 0xF
                        tiles[tb + py * 4 + px] = c0 | (c1 << 4)
    kiryu_oam = hdr24 + struct.pack(
        "<H8h8h8H",
        8,
        -56, -24, 8, 40, -56, -24, 8, 40,
        -12, -12, -12, -12, 4, 4, 4, 4,
        0x2400, 0x2408, 0x2410, 0x1018, 0x141C, 0x1420, 0x1424, 0x0428,
    )
    oam_blocks[3] = kiryu_oam
    tile_blocks[3] = bytes(tiles)
    return _pack_sprite_blob(bpp, max(mo, 8), max(mt, len(tiles)), oam_blocks, tile_blocks)


def build_custom_mode_names_19f(usa67: bytes) -> bytes:
    """Keep all 18 other USA[67] Custom Mode labels verbatim and replace f3 with KIRYU."""
    bpp, mo, mt, nf, toff, _ = struct.unpack_from("<4H2I", usa67, 0)
    assert nf == 19
    oam_blocks: list[bytes] = []
    tile_blocks: list[bytes] = []
    for f in range(nf):
        oam_off, fto, ftl = struct.unpack_from("<3I", usa67, 16 + f * 12)
        cnt = struct.unpack_from("<H", usa67, oam_off + 24)[0]
        oam_blocks.append(usa67[oam_off : oam_off + 26 + cnt * 6])
        tile_blocks.append(usa67[toff + fto : toff + fto + ftl])

    grid = [[0] * 48 for _ in range(8)]
    cx = 1
    for ch in "KIRYU":
        glyph = _CUSTOM_FONT_3X7[ch]
        w = len(glyph[0])
        for gy, row in enumerate(glyph):
            for gx in range(w):
                if row[gx] == "#":
                    grid[gy][cx + gx] = 1
        cx += w + 1
    tiles = bytearray(6 * 32)
    for t in range(6):
        tb = t * 32
        for py in range(8):
            for px in range(4):
                c0 = grid[py][t * 8 + px * 2] & 0xF
                c1 = grid[py][t * 8 + px * 2 + 1] & 0xF
                tiles[tb + py * 4 + px] = c0 | (c1 << 4)
    tile_blocks[3] = bytes(tiles)
    return _pack_sprite_blob(bpp, mo, mt, oam_blocks, tile_blocks)


def build_vs_3p4p_names_6f(usa119: bytes) -> bytes:
    """Keep USA[119]'s 5 other vanilla 3P/4P VS nameplates verbatim and replace f3 with KIRYU."""
    bpp, mo, mt, nf, toff, _ = struct.unpack_from("<4H2I", usa119, 0)
    assert bpp == 0xFF00 and nf == 6
    oam_blocks: list[bytes] = []
    tile_blocks: list[bytes] = []
    for f in range(nf):
        oam_off, fto, ftl = struct.unpack_from("<3I", usa119, 16 + f * 12)
        cnt = struct.unpack_from("<H", usa119, oam_off + 24)[0]
        oam_blocks.append(usa119[oam_off : oam_off + 26 + cnt * 6])
        tile_blocks.append(usa119[toff + fto : toff + fto + ftl])

    hdr24 = oam_blocks[3][:24]
    oam_blocks[3] = hdr24 + struct.pack("<H3h3h3H", 3, -18, 14, 30, -6, -6, -6, 0x9400, 0x8408, 0x800C)

    grid = [[0] * 56 for _ in range(8)]
    tw = sum(len(_CUSTOM_FONT_3X7[ch][0]) + 1 for ch in "KIRYU") - 1
    cx = (56 - tw) // 2
    for ch in "KIRYU":
        g = _CUSTOM_FONT_3X7[ch]
        w = len(g[0])
        for gy, row in enumerate(g):
            for gx in range(w):
                if row[gx] == "#":
                    grid[gy + 1][cx + gx] = 22 if gy >= 5 else 17
        cx += w + 1
    outlined = [row[:] for row in grid]
    for y in range(8):
        for x in range(56):
            if grid[y][x] == 0:
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < 8 and 0 <= nx < 56 and grid[ny][nx] in (17, 22):
                        outlined[y][x] = 31
                        break
    tbytes = bytearray(7 * 64)
    for t in range(7):
        tb = t * 64
        for py in range(8):
            for px in range(8):
                tbytes[tb + py * 8 + px] = outlined[py][t * 8 + px]
    tile_blocks[3] = bytes(tbytes)
    return _pack_sprite_blob(bpp, max(mo, 3), max(mt, len(tbytes)), oam_blocks, tile_blocks)


def build_battle_hud_kiryu(usa12: bytes, usa_hud_tbl: bytes) -> tuple[bytes, bytes]:
    """Preserve USA[12]'s 5 other vanilla Battle HUD names verbatim, overwrite MechaGodzilla's
    exclusive tile slots 0x3E..0x40 with KIRYU in the exact 3x5 WayForward HUD font, and update
    Row 5 (Left) & Row 11 (Right) of the 96-byte Battle HUD monster name tile table.
    """
    out = bytearray(usa12)
    orig_ntiles = struct.unpack_from("<H", out, 4)[0]
    assert orig_ntiles == 0x77 and len(out) == 496 + orig_ntiles * 32
    assert len(usa_hud_tbl) == 96

    # Render KIRYU in exact 3x5 outlined HUD font (0xF = white fill, 0xE = 1px black outline)
    grid = [[0] * 24 for _ in range(8)]
    cx = 2
    for ch in "KIRYU":
        g = _HUD_FONT_3X5[ch]
        w = len(g[0])
        for gy, row in enumerate(g):
            for gx in range(w):
                if row[gx] == "#":
                    grid[2 + gy][cx + gx] = 0xF
        cx += w + 1
    outlined = [row[:] for row in grid]
    for y in range(8):
        for x in range(24):
            if grid[y][x] == 0:
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < 8 and 0 <= nx < 24 and grid[ny][nx] == 0xF:
                        outlined[y][x] = 0xE
                        break

    for t in range(3):
        tb = bytearray(32)
        for py in range(8):
            for px in range(4):
                c0 = outlined[py][t * 8 + px * 2] & 0xF
                c1 = outlined[py][t * 8 + px * 2 + 1] & 0xF
                tb[py * 4 + px] = c0 | (c1 << 4)
        off = 494 + (0x3E + t) * 32
        out[off : off + 32] = tb

    hud_tbl = bytearray(usa_hud_tbl)
    hud_tbl[5 * 8 : 6 * 8] = bytes([0x3E, 0x3F, 0x40, 0, 0, 0, 0, 0])       # Row 5: Left P1/P3 KIRYU
    hud_tbl[11 * 8 : 12 * 8] = bytes([0, 0, 0, 0, 0x3E, 0x3F, 0x40, 0])     # Row 11: Right P2/P4 KIRYU
    return bytes(out), bytes(hud_tbl)


def build_title_logo_with_godzilla(jpn236: bytes, jpn338: bytes, png_path: Path) -> bytes:
    """Keep vanilla JPN[236] Japanese title logo untouched and prepend 3x (32x16) 8bpp OBJs
    imported deterministically from assets/title_godzilla_1x.png (96x16) using JPN[338]'s OBJ palette.
    """
    bpp, max_oam, max_tile, nframes = struct.unpack_from("<4H", jpn236, 0)
    tile_off, tile_sz = struct.unpack_from("<2I", jpn236, 8)
    oam_off, f_toff, f_tlen = struct.unpack_from("<3I", jpn236, 16)
    oam_cnt = struct.unpack_from("<H", jpn236, oam_off + 24)[0]
    assert bpp == 0xFF00 and nframes == 1

    # Extract JPN[338] 256-color OBJ palette (RGB888) and validate 1x PNG pixels loudly!
    pal_rgb = [
        ((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8)
        for c in struct.unpack_from("<256H", jpn338, 512)
    ]
    # Build RGB -> palette index map (preferring exact non-zero indices; index 0 is transparent)
    rgb_to_idx: dict[tuple[int, int, int], int] = {}
    for idx in range(1, 256):
        rgb_to_idx.setdefault(pal_rgb[idx], idx)

    img = Image.open(png_path).convert("RGBA")
    assert img.size == (96, 16), f"Expected 96x16 title subtitle PNG, got {img.size}"
    # Validate all opaque pixels against JPN[338]'s exact OBJ palette via patchkit!
    opaque_rgb = Image.new("RGB", img.size, pal_rgb[1])
    for y in range(16):
        for x in range(96):
            r, g, b, a = img.getpixel((x, y))
            if a > 0:
                opaque_rgb.putpixel((x, y), (r, g, b))
    validate_palette_pixels(opaque_rgb, rgb_to_idx, label="title_godzilla_1x.png")

    grid = [[0] * 96 for _ in range(16)]
    for y in range(16):
        for x in range(96):
            r, g, b, a = img.getpixel((x, y))
            if a > 0:
                grid[y][x] = rgb_to_idx[(r, g, b)]

    # Encode 3 adjacent 32x16 8bpp OBJs (each 32x16 = 8 tiles * 64 B = 512 B; 24 tiles = 1,536 B)
    new_tiles = bytearray()
    for obj_i in range(3):
        ox = obj_i * 32
        for ty in range(2):
            for tx in range(4):
                for py in range(8):
                    for px in range(8):
                        new_tiles.append(grid[ty * 8 + py][ox + tx * 8 + px])

    xs = list(struct.unpack_from(f"<{oam_cnt}h", jpn236, oam_off + 26))
    ys = list(struct.unpack_from(f"<{oam_cnt}h", jpn236, oam_off + 26 + oam_cnt * 2))
    attrs = list(struct.unpack_from(f"<{oam_cnt}H", jpn236, oam_off + 26 + oam_cnt * 4))

    base_tid = tile_sz // 32  # 4bpp tile units in GBA OAM
    # Prepend 3x 32x16 8bpp OBJs (0xA400 | tid) tucked under アドバンス on the lower silver plate (y=+2)
    for i in range(2, -1, -1):
        xs.insert(0, -48 + i * 32)
        ys.insert(0, 2)
        attrs.insert(0, 0xA400 | (base_tid + i * 16))
    new_cnt = oam_cnt + 3

    hdr24 = jpn236[oam_off : oam_off + 24]
    new_oam = (
        hdr24
        + struct.pack("<H", new_cnt)
        + struct.pack(f"<{new_cnt}h", *xs)
        + struct.pack(f"<{new_cnt}h", *ys)
        + struct.pack(f"<{new_cnt}H", *attrs)
    )
    new_tiles_all = jpn236[tile_off : tile_off + tile_sz] + bytes(new_tiles)
    return _pack_sprite_blob(bpp, max(max_oam, new_cnt), max(max_tile, len(new_tiles_all)), [new_oam], [new_tiles_all])


def remap_8bpp_sprite_palette(blob: bytes, src_scene: bytes, dst_scene: bytes) -> bytes:
    """Remap all non-zero 8bpp pixel indices in a sprite pack from src_scene's 256-color OBJ palette
    to their nearest RGB matches in dst_scene's 256-color OBJ palette (preserving index 0 = transparent).
    """
    bpp, _, _, _, toff, tsz = struct.unpack_from("<4H2I", blob, 0)
    assert bpp == 0xFF00, f"Expected 8bpp sprite pack, got 0x{bpp:04X}"
    src_pal = [
        ((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8)
        for c in struct.unpack_from("<256H", src_scene, 512)
    ]
    dst_pal = [
        ((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8)
        for c in struct.unpack_from("<256H", dst_scene, 512)
    ]
    lut = [0] * 256
    for si in range(1, 256):
        sr, sg, sb = src_pal[si]
        best_di = 1
        best_d = 10**9
        for di in range(1, 256):
            dr, dg, db = dst_pal[di]
            d = (sr - dr) ** 2 + (sg - dg) ** 2 + (sb - db) ** 2
            if d < best_d:
                best_d = d
                best_di = di
        lut[si] = best_di

    out = bytearray(blob)
    for p in range(toff, toff + tsz):
        v = out[p]
        if v != 0:
            out[p] = lut[v]
    return bytes(out)


def shift_sprite_pack_y(blob: bytes, dy: int) -> bytes:
    """Shift all OAM Y coordinates in a sprite pack by dy pixels."""
    out = bytearray(blob)
    _, _, _, nf, _, _ = struct.unpack_from("<4H2I", out, 0)
    for f in range(nf):
        oam_off = struct.unpack_from("<I", out, 16 + f * 12)[0]
        cnt = struct.unpack_from("<H", out, oam_off + 24)[0]
        y_off = oam_off + 26 + cnt * 2
        ys = [y + dy for y in struct.unpack_from(f"<{cnt}h", out, y_off)]
        struct.pack_into(f"<{cnt}h", out, y_off, *ys)
    return bytes(out)


def render_previews(rom: bytes, out_dir: Path) -> None:
    """Decode patched ROM graphics back into 4x previews for visual verification."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Title screen (JPN[237] grid + patched JPN[236] logo + GODZILLA subtitle) using JPN[338] pal
    scn338 = get_archive_entry(rom, JPN_ARCHIVE_BASE, 338)
    pal338 = [((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8, 0 if i == 0 else 255)
              for i, c in enumerate(struct.unpack_from("<256H", scn338, 512))]

    def draw_8bpp(blob: bytes, canvas: Image.Image, ox: int, oy: int, pal: list[tuple[int, int, int, int]], f: int = 0) -> None:
        _, _, _, _, toff, _ = struct.unpack_from("<4H2I", blob, 0)
        oam_off, fto, _ = struct.unpack_from("<3I", blob, 16 + f * 12)
        cnt = struct.unpack_from("<H", blob, oam_off + 24)[0]
        xs = struct.unpack_from(f"<{cnt}h", blob, oam_off + 26)
        ys = struct.unpack_from(f"<{cnt}h", blob, oam_off + 26 + cnt * 2)
        attrs = struct.unpack_from(f"<{cnt}H", blob, oam_off + 26 + cnt * 4)
        for i in range(cnt - 1, -1, -1):
            a = attrs[i]
            w, h = OAM_DIMS[((a >> 10) & 3, (a >> 12) & 3)]
            tid = a & 0x3FF
            for ty in range(h // 8):
                for tx in range(w // 8):
                    tb = toff + fto + tid * 32 + (ty * (w // 8) + tx) * 64
                    for py in range(8):
                        for px in range(8):
                            ci = blob[tb + py * 8 + px]
                            if ci != 0:
                                dx, dy = ox + xs[i] + tx * 8 + px, oy + ys[i] + ty * 8 + py
                                if 0 <= dx < canvas.width and 0 <= dy < canvas.height:
                                    canvas.putpixel((dx, dy), pal[ci])

    t_img = Image.new("RGBA", (240, 160), (20, 20, 30, 255))
    draw_8bpp(get_archive_entry(rom, JPN_ARCHIVE_BASE, 237), t_img, 120, 80, pal338)
    draw_8bpp(get_archive_entry(rom, JPN_ARCHIVE_BASE, 236), t_img, 120, 74, pal338)
    t_img.resize((480, 320), Image.NEAREST).save(out_dir / "preview_title_236.png")

    # 2. Patched Battle HUD KIRYU (Row 5 Left + Row 11 Right) + JPN[216] f3 KIRYU + JPN[229] f3 KIRYU™
    u12_patched = get_archive_entry(rom, JPN_ARCHIVE_BASE, 25)
    hud_img = Image.new("RGBA", (128, 32), (24, 28, 40, 255))
    for row_i, oy in ((5, 4), (11, 18)):
        tids = rom[0x0334B8 + row_i * 8 : 0x0334B8 + (row_i + 1) * 8]
        for col, tid in enumerate(tids):
            if tid == 0:
                continue
            tb = 494 + tid * 32
            for py in range(8):
                for px in range(8):
                    b = u12_patched[tb + py * 4 + px // 2]
                    ci = (b & 0xF) if (px % 2 == 0) else (b >> 4)
                    if ci == 0xF:
                        hud_img.putpixel((4 + col * 8 + px, oy + py), (255, 255, 255, 255))
                    elif ci == 0xE:
                        hud_img.putpixel((4 + col * 8 + px, oy + py), (0, 0, 0, 255))
    hud_img.resize((512, 128), Image.NEAREST).save(out_dir / "preview_hud_kiryu.png")

    # 3. Patched JPN[216] f3 (3P/4P VS KIRYU) using JPN[335] VS palette
    scn335 = get_archive_entry(rom, JPN_ARCHIVE_BASE, 335)
    pal335 = [((c & 31) * 8, ((c >> 5) & 31) * 8, ((c >> 10) & 31) * 8, 0 if i == 0 else 255)
              for i, c in enumerate(struct.unpack_from("<256H", scn335, 512))]
    vs_img = Image.new("RGBA", (80, 24), (24, 28, 40, 255))
    draw_8bpp(get_archive_entry(rom, JPN_ARCHIVE_BASE, 216), vs_img, 30, 14, pal335, f=3)
    vs_img.resize((320, 96), Image.NEAREST).save(out_dir / "preview_vs_kiryu_216.png")
    print(f"Wrote decoded 4x previews to {out_dir}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Gojira Advance (English) 4 MB translation patch")
    ap.add_argument("--src", type=Path, required=True, help="Clean Gojira Advance (Japan) GBA ROM")
    ap.add_argument("--usa", type=Path, required=True, help="Clean Godzilla: Domination! (USA) GBA ROM")
    ap.add_argument("--out-rom", type=Path, required=True, help="Output patched GBA ROM")
    ap.add_argument("--out-bps", type=Path, required=True, help="Output BPS patch file")
    ap.add_argument("--preview", action="store_true", help="Decode patched ROM graphics to work/ 4x previews")
    args = ap.parse_args()

    jpn_bytes = load_clean_rom(args.src, expected_size=EXPECTED_JPN_SIZE, expected_crc32=EXPECTED_JPN_CRC32)
    usa_bytes = load_clean_rom(args.usa, expected_size=EXPECTED_USA_SIZE, expected_crc32=EXPECTED_USA_CRC32)

    # Confirm credits are already pure ASCII in vanilla AG4J
    assert not [b for b in jpn_bytes[0x048E00:0x049A00] if b >= 0x80 or b == 0x40], "Unexpected non-ASCII in credits!"

    rom = bytearray(jpn_bytes)
    cursor = CAVE_BASE

    def alloc_cave(blob: bytes, label: str) -> int:
        nonlocal cursor
        while cursor % 4 != 0:
            cursor += 1
        if cursor + len(blob) > CAVE_END:
            raise RuntimeError(f"4 MB cave overflow at {label}: 0x{cursor + len(blob):06X} > 0x{CAVE_END:06X}")
        assert_and_patch(rom, cursor, b"\x00" * len(blob), blob, label=f"cave_{label}")
        cpu_addr = 0x08000000 + cursor
        cursor += len(blob)
        return cpu_addr

    def redirect_archive(jpn_idx: int, blob: bytes, label: str) -> None:
        cpu_addr = alloc_cave(blob, label)
        new_rel_off = (cpu_addr - 0x08000000) - JPN_ARCHIVE_BASE
        t_off = JPN_ARCHIVE_BASE + jpn_idx * 4
        assert_and_patch(
            rom,
            t_off,
            jpn_bytes[t_off : t_off + 4],
            struct.pack("<I", new_rel_off),
            label=f"arch_{jpn_idx}_{label}",
        )

    # 1. English 493-line text table (KIRYU + typo fixes + vanilla Options)
    eng_text = build_english_text_table(usa_bytes)
    eng_text_addr = alloc_cave(eng_text, "english_text_table")
    orig_txt_ptr = struct.pack("<I", 0x08033530)
    new_txt_ptr = struct.pack("<I", eng_text_addr)
    for off, label in [
        (0x0036D4, "ptr_text_slot0_lang_switch"),
        (0x006ABC, "ptr_text_slot0_game_init"),
        (0x006F64, "ptr_text_slot0_menu_a"),
        (0x008274, "ptr_text_slot0_menu_b"),
        (0x00C920, "ptr_text_slot0_menu_c"),
    ]:
        assert_and_patch(rom, off, orig_txt_ptr, new_txt_ptr, label=label)

    # 2. Direct 1-to-1 localized English UI sprite packs (20 packs)
    for jpn_idx, usa_idx, label in UI_SPRITE_REDIRECTS:
        redirect_archive(jpn_idx, get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, usa_idx), label)

    # 3. JPN-exclusive Mode/Rule Pills (22f) & Headers (4f)
    redirect_archive(228, build_english_mode_pills_22f(get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 124)), "mode_rule_pills_22f")
    redirect_archive(234, build_english_mode_headers_4f(get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 95)), "mode_rule_headers_4f")

    # 4. KIRYU Nameplates (JPN[229] Big, JPN[240] Custom Small, JPN[216] 3P/4P VS)
    redirect_archive(229, build_big_nameplate_229_9f(get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 147)), "big_nameplates_kiryu_9f")
    redirect_archive(240, build_custom_mode_names_19f(get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 67)), "custom_names_kiryu_19f")
    redirect_archive(216, build_vs_3p4p_names_6f(get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 119)), "vs_3p4p_names_kiryu_6f")

    # 5. Battle HUD Tileset (JPN[25]) + 96-byte Monster Name Tile Table (0x0334B8) with KIRYU
    hud_blob, hud_tbl = build_battle_hud_kiryu(
        get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 12),
        usa_bytes[0x0327DC:0x03283C],
    )
    redirect_archive(25, hud_blob, "battle_hud_kiryu_25")
    assert_and_patch(rom, 0x0334B8, jpn_bytes[0x0334B8:0x033518], hud_tbl, label="battle_hud_name_table")

    # 6. Original Japanese Title Logo (JPN[236]) + English GODZILLA subtitle from 1x PNG,
    #    plus Licensed by Nintendo (JPN[238] <- USA[197]) & Press Start (JPN[239] <- USA[137])
    #    palette-remapped from USA[332] -> JPN[338] so colors are 100% authentic!
    jpn_scn338 = get_archive_entry(jpn_bytes, JPN_ARCHIVE_BASE, 338)
    usa_scn332 = get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 332)
    title_blob = build_title_logo_with_godzilla(
        get_archive_entry(jpn_bytes, JPN_ARCHIVE_BASE, 236),
        jpn_scn338,
        PROJECT_DIR / "assets" / "title_godzilla_1x.png",
    )
    redirect_archive(236, title_blob, "title_logo_jpn_godzilla_236")
    licensed_blob = remap_8bpp_sprite_palette(
        get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 197), usa_scn332, jpn_scn338
    )
    redirect_archive(238, licensed_blob, "ui_title_licensed_by_nintendo_238")
    press_start_blob = shift_sprite_pack_y(
        remap_8bpp_sprite_palette(
            get_archive_entry(usa_bytes, USA_ARCHIVE_BASE, 137), usa_scn332, jpn_scn338
        ),
        6,
    )
    redirect_archive(239, press_start_blob, "ui_title_press_start_239")

    used = cursor - CAVE_BASE
    cap = CAVE_END - CAVE_BASE
    print(f"4 MB Cave usage: {used:,} B ({used / 1024:.1f} KB) / {cap:,} B ({cap / 1024:.1f} KB) – {cap - used:,} B free")

    # 7. Strict Diff Gate on entire 4 MB ROM
    assert len(rom) == EXPECTED_JPN_SIZE
    verify_diff(jpn_bytes, bytes(rom), PROJECT_DIR / "allowed_ranges.json")

    args.out_rom.parent.mkdir(parents=True, exist_ok=True)
    args.out_rom.write_bytes(rom)
    bps_info = write_bps(jpn_bytes, bytes(rom), args.out_bps)
    print(format_checksums(jpn_bytes, bytes(rom), bps_info))

    if args.preview:
        render_previews(bytes(rom), PROJECT_DIR / "work")

    for warning in check_version_sync(VERSION, [REPO_ROOT / "README.md"]):
        print(f"WARNING: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
