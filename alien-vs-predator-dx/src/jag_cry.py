"""Atari Jaguar 16-bit CRY <-> RGB conversion using the exact Tom Hardware Manual table.

Jaguar 16-bit CRY pixel layout (big-endian u16):
    bits 15..12 = C (cyan-red chroma, 0..15)
    bits 11..8  = R (green-blue chroma, 0..15)
    bits 7..0   = Y (intensity/luminance, 0..255)

Hardware conversion:
    R = (RED_LUT[CR]   * Y) >> 8
    G = (GREEN_LUT[CR] * Y) >> 8
    B = (BLUE_LUT[CR]  * Y) >> 8
"""

from __future__ import annotations

import struct
from pathlib import Path
from PIL import Image

# Exact 256-entry Atari Jaguar Tom Hardware Reference Manual CRY chroma tables
# Indexed by cr = (C << 4) | R (0..255).
RED_LUT: tuple[int, ...] = (
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 19, 0,
    68, 68, 68, 68, 68, 68, 68, 68, 68, 68, 68, 68, 64, 43, 21, 0,
    102, 102, 102, 102, 102, 102, 102, 102, 102, 102, 102, 95, 71, 47, 23, 0,
    135, 135, 135, 135, 135, 135, 135, 135, 135, 135, 130, 104, 78, 52, 26, 0,
    169, 169, 169, 169, 169, 169, 169, 169, 169, 170, 141, 113, 85, 56, 28, 0,
    203, 203, 203, 203, 203, 203, 203, 203, 203, 183, 153, 122, 91, 61, 30, 0,
    237, 237, 237, 237, 237, 237, 237, 237, 230, 197, 164, 131, 98, 65, 32, 0,
    255, 255, 255, 255, 255, 255, 255, 255, 247, 214, 181, 148, 115, 82, 49, 17,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 235, 204, 173, 143, 112, 81, 51,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 227, 198, 170, 141, 113, 85,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 249, 223, 197, 171, 145, 119,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 248, 224, 200, 177, 153,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 251, 229, 208, 187,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 240, 221,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
)

GREEN_LUT: tuple[int, ...] = (
    0, 17, 34, 51, 68, 85, 102, 119, 136, 153, 170, 187, 204, 221, 238, 255,
    0, 19, 38, 57, 77, 96, 115, 134, 154, 173, 192, 211, 231, 250, 255, 255,
    0, 21, 43, 64, 86, 107, 129, 150, 172, 193, 215, 236, 255, 255, 255, 255,
    0, 23, 47, 71, 95, 119, 142, 166, 190, 214, 238, 255, 255, 255, 255, 255,
    0, 26, 52, 78, 104, 130, 156, 182, 208, 234, 255, 255, 255, 255, 255, 255,
    0, 28, 56, 85, 113, 141, 170, 198, 226, 255, 255, 255, 255, 255, 255, 255,
    0, 30, 61, 91, 122, 153, 183, 214, 244, 255, 255, 255, 255, 255, 255, 255,
    0, 32, 65, 98, 131, 164, 197, 230, 255, 255, 255, 255, 255, 255, 255, 255,
    0, 32, 65, 98, 131, 164, 197, 230, 247, 255, 255, 255, 255, 255, 255, 255,
    0, 30, 61, 91, 122, 153, 183, 214, 235, 255, 255, 255, 255, 255, 255, 255,
    0, 28, 56, 85, 113, 141, 170, 198, 227, 255, 255, 255, 255, 255, 255, 255,
    0, 26, 52, 78, 104, 130, 156, 182, 208, 234, 249, 255, 255, 255, 255, 255,
    0, 23, 47, 71, 95, 119, 142, 166, 190, 214, 238, 248, 255, 255, 255, 255,
    0, 21, 43, 64, 86, 107, 129, 150, 172, 193, 215, 236, 251, 255, 255, 255,
    0, 19, 38, 57, 77, 96, 115, 134, 154, 173, 192, 211, 231, 250, 240, 255,
    0, 17, 34, 51, 68, 85, 102, 119, 136, 153, 170, 187, 204, 221, 238, 255,
)

BLUE_LUT: tuple[int, ...] = (
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 240, 221,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 251, 229, 208, 187,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 248, 224, 200, 177, 153,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 249, 223, 197, 171, 145, 119,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 227, 198, 170, 141, 113, 85,
    255, 255, 255, 255, 255, 255, 255, 255, 255, 235, 204, 173, 143, 112, 81, 51,
    255, 255, 255, 255, 255, 255, 255, 255, 247, 214, 181, 148, 115, 82, 49, 17,
    237, 237, 237, 237, 237, 237, 237, 237, 230, 197, 164, 131, 98, 65, 32, 0,
    203, 203, 203, 203, 203, 203, 203, 203, 203, 183, 153, 122, 91, 61, 30, 0,
    169, 169, 169, 169, 169, 169, 169, 169, 169, 170, 141, 113, 85, 56, 28, 0,
    135, 135, 135, 135, 135, 135, 135, 135, 135, 135, 130, 104, 78, 52, 26, 0,
    102, 102, 102, 102, 102, 102, 102, 102, 102, 102, 102, 95, 71, 47, 23, 0,
    68, 68, 68, 68, 68, 68, 68, 68, 68, 68, 68, 68, 64, 43, 21, 0,
    34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 19, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
)


def cry_to_rgb(cry: int) -> tuple[int, int, int]:
    cr = (cry >> 8) & 0xFF
    y = cry & 0xFF
    return (
        (RED_LUT[cr] * y) >> 8,
        (GREEN_LUT[cr] * y) >> 8,
        (BLUE_LUT[cr] * y) >> 8,
    )


def rgb_to_cry(r: int, g: int, b: int) -> int:
    """Find the exact nearest Jaguar 16-bit CRY word (non-zero for opaque pixels)."""
    y = max(r, g, b)
    if y == 0:
        return 0x8801  # neutral gray, Y=1 (opaque black, distinct from $0000 transparent)
    # Normalize target RGB to Y=255 scale to match against the 256 chroma entries
    nr = (r * 255) / y
    ng = (g * 255) / y
    nb = (b * 255) / y
    best_cr = 0x88
    best_err = 1e18
    for cr in range(256):
        dr = RED_LUT[cr] - nr
        dg = GREEN_LUT[cr] - ng
        db = BLUE_LUT[cr] - nb
        err = dr * dr + dg * dg + db * db
        if err < best_err:
            best_err = err
            best_cr = cr
    # Fine-tune Y to minimize final quantized RGB error
    best_y = y
    best_qerr = 1e18
    for cand_y in range(max(1, y - 2), min(255, y + 3) + 1):
        qr = (RED_LUT[best_cr] * cand_y) >> 8
        qg = (GREEN_LUT[best_cr] * cand_y) >> 8
        qb = (BLUE_LUT[best_cr] * cand_y) >> 8
        qerr = (qr - r) ** 2 + (qg - g) ** 2 + (qb - b) ** 2
        if qerr < best_qerr:
            best_qerr = qerr
            best_y = cand_y
    return (best_cr << 8) | best_y


def encode_rgba_png_to_cry(
    png_path: Path, width: int = 48, height: int = 56, alpha_thresh: int = 64
) -> tuple[bytes, Image.Image]:
    """Crop RGBA PNG to non-empty bbox, resize to (width, height), and encode to big-endian 16-bit CRY."""
    im = Image.open(png_path).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    resized = im.resize((width, height), Image.Resampling.LANCZOS)
    out = bytearray()
    for py in range(height):
        for px in range(width):
            r, g, b, a = resized.getpixel((px, py))
            if a < alpha_thresh:
                out.extend(b"\x00\x00")
            else:
                # Pre-multiply semi-transparent edge pixels against black for smooth compositing
                if a < 224:
                    r = (r * a) // 255
                    g = (g * a) // 255
                    b = (b * a) // 255
                out.extend(struct.pack(">H", rgb_to_cry(r, g, b)))
    return bytes(out), resized


def decode_cry_to_rgba(cry_bytes: bytes, width: int, height: int) -> Image.Image:
    """Decode big-endian 16-bit CRY ($0000 = transparent) back to an RGBA PIL Image."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for py in range(height):
        for px in range(width):
            val = struct.unpack_from(">H", cry_bytes, (py * width + px) * 2)[0]
            if val != 0:
                r, g, b = cry_to_rgb(val)
                img.putpixel((px, py), (r, g, b, 255))
    return img


def rgb_to_jag_rgb16(r: int, g: int, b: int) -> int:
    """Encode 8-bit RGB to Atari Jaguar 16-bit RGB16 (VMODE MODE=11: R5 B5 G6, non-zero if opaque)."""
    val = ((r >> 3) << 11) | ((b >> 3) << 6) | (g >> 2)
    return val if val != 0 else 0x0001  # avoid $0000 transparent sentinel


def jag_rgb16_to_rgb(val: int) -> tuple[int, int, int]:
    """Decode Atari Jaguar 16-bit RGB16 (R5 B5 G6) back to 8-bit RGB."""
    r5 = (val >> 11) & 0x1F
    b5 = (val >> 6) & 0x1F
    g6 = val & 0x3F
    return (
        (r5 << 3) | (r5 >> 2),
        (g6 << 2) | (g6 >> 4),
        (b5 << 3) | (b5 >> 2),
    )


def encode_rgba_png_to_jag_rgb16(
    png_path: Path, width: int = 48, height: int = 56, alpha_thresh: int = 64
) -> tuple[bytes, Image.Image]:
    """Crop RGBA PNG to non-empty bbox, resize to (width, height), encode to big-endian Jaguar R5B5G6."""
    im = Image.open(png_path).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    resized = im.resize((width, height), Image.Resampling.LANCZOS)
    out = bytearray()
    for py in range(height):
        for px in range(width):
            r, g, b, a = resized.getpixel((px, py))
            if a < alpha_thresh:
                out.extend(b"\x00\x00")
            else:
                if a < 224:
                    r = (r * a) // 255
                    g = (g * a) // 255
                    b = (b * a) // 255
                out.extend(struct.pack(">H", rgb_to_jag_rgb16(r, g, b)))
    return bytes(out), resized


def decode_jag_rgb16_to_rgba(rgb16_bytes: bytes, width: int, height: int) -> Image.Image:
    """Decode big-endian Jaguar 16-bit RGB16 (R5B5G6, $0000 = transparent) back to RGBA."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for py in range(height):
        for px in range(width):
            val = struct.unpack_from(">H", rgb16_bytes, (py * width + px) * 2)[0]
            if val != 0:
                r, g, b = jag_rgb16_to_rgb(val)
                img.putpixel((px, py), (r, g, b, 255))
    return img
