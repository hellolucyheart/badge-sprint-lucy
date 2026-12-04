#!/usr/bin/env python3
"""FIRST NOTE: Badge Presentation Sprint — entry program.

Reads a screenshot of the FIRST NOTE stamp from the Detail Passport
(assets/badge-screenshot.png in this repo), composes it into a clean
1024x1024 presentation frame, and writes /output/entry.png.

Standard library only (zlib / struct for PNG I/O). No network, no
third-party packages, fully deterministic: the same input always
produces byte-identical output.

Usage:
    python3 main.py [input [output]]

    input   PNG screenshot to present. Default: assets/badge-screenshot.png
            next to this file (falls back to /input/badge-screenshot.png).
            "-" reads PNG bytes from stdin.
    output  Destination PNG. Default: /output/entry.png

The frame is deliberately plain: a dark backdrop with a thin muted-gold
border around the screenshot. A plain, sharp capture of the stamp can
outrank a busy frame, and annotation only helps when it points at the
name, the Pass number or the melody — so this program adds no text or
decoration of its own. It only trims empty outer margins (rows/columns
that are ~all background) so the stamp and its details fill the frame,
and scales the result to fit without distortion.
"""

import os
import struct
import sys
import zlib

MAX_BYTES = 1_048_576          # gate: at most 1 MiB
MAX_SIDE = 1024                # gate: at most 1024 x 1024
CANVAS_SIZES = (1024, 960, 896, 832, 768, 704, 640, 576, 512)

MARGIN = 24                    # backdrop margin around the image
BORDER = 3                     # gold frame thickness (px)
BACKDROP = (15, 22, 34)        # deep navy
FRAME = (185, 151, 91)         # muted gold

# ---------------------------------------------------------------- PNG decode

_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _paeth(left, up, up_left):
    p = left + up - up_left
    pa, pb, pc = abs(p - left), abs(p - up), abs(p - up_left)
    if pa <= pb and pa <= pc:
        return left
    if pb <= pc:
        return up
    return up_left


def decode_png(data):
    """Decode a non-interlaced PNG (bit depth 8 or 16) to RGB rows.

    Returns (width, height, rows) where rows is a list of rows, each a
    list of (r, g, b) tuples. Raises ValueError on unsupported input.
    """
    if not data.startswith(_PNG_SIG):
        raise ValueError("not a PNG file (bad signature)")
    pos = 8
    width = height = bit_depth = color_type = None
    interlace = None
    palette = None
    idat = bytearray()
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated PNG chunk header")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        pos += 8
        chunk = data[pos:pos + length]
        if len(chunk) != length:
            raise ValueError("truncated PNG chunk")
        pos += length + 4  # skip chunk data + CRC
        if ctype == b"IHDR":
            (width, height, bit_depth, color_type, _comp, _filt,
             interlace) = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = [tuple(chunk[i:i + 3]) for i in range(0, len(chunk), 3)]
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    if width is None:
        raise ValueError("PNG has no IHDR")
    if interlace != 0:
        raise ValueError("interlaced PNG not supported; re-export as "
                         "non-interlaced")
    if color_type not in _CHANNELS:
        raise ValueError("unsupported PNG color type %d" % color_type)
    if bit_depth not in (8, 16):
        raise ValueError("unsupported PNG bit depth %d (need 8 or 16)"
                         % bit_depth)
    if color_type == 3 and palette is None:
        raise ValueError("palette PNG has no PLTE chunk")

    channels = _CHANNELS[color_type]
    # Bytes per pixel used by the filters (1 for sub-byte, else full).
    bpp = max(1, (channels * bit_depth + 7) // 8)
    stride = (width * channels * bit_depth + 7) // 8
    raw = zlib.decompress(bytes(idat))
    expected = (stride + 1) * height
    if len(raw) < expected:
        raise ValueError("truncated PNG image data")

    # Unfilter scanlines.
    scanlines = []
    prev = bytearray(stride)
    off = 0
    for _ in range(height):
        ftype = raw[off]
        line = bytearray(raw[off + 1:off + 1 + stride])
        off += stride + 1
        if ftype == 0:
            pass
        elif ftype == 1:  # Sub
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) // 2)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up_left = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, prev[i], up_left)) & 0xFF
        else:
            raise ValueError("unknown PNG filter type %d" % ftype)
        scanlines.append(line)
        prev = line

    # Convert samples to RGB rows.
    rows = []
    if bit_depth == 16:
        def sample(line, x, c):
            return line[(x * channels + c) * 2]  # high byte
    else:
        def sample(line, x, c):
            return line[x * channels + c]

    for line in scanlines:
        row = []
        for x in range(width):
            if color_type == 0:      # grey
                v = sample(line, x, 0)
                row.append((v, v, v))
            elif color_type == 2:    # RGB
                row.append((sample(line, x, 0), sample(line, x, 1),
                            sample(line, x, 2)))
            elif color_type == 3:    # palette
                idx = sample(line, x, 0)
                if idx >= len(palette):
                    raise ValueError("palette index out of range")
                row.append(palette[idx])
            elif color_type == 4:    # grey + alpha: ignore alpha
                v = sample(line, x, 0)
                row.append((v, v, v))
            else:                    # RGBA: composite over white
                r, g, b = (sample(line, x, 0), sample(line, x, 1),
                           sample(line, x, 2))
                a = sample(line, x, 3)
                row.append(((r * a + 255 * (255 - a)) // 255,
                            (g * a + 255 * (255 - a)) // 255,
                            (b * a + 255 * (255 - a)) // 255))
        rows.append(row)
    return width, height, rows


def encode_png(width, height, rows):
    """Encode RGB rows as a PNG (filter 0, zlib level 9). Deterministic."""
    out = bytearray(_PNG_SIG)
    out += struct.pack(">I4s", 13, b"IHDR")
    out += struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    out += struct.pack(">I", zlib.crc32(b"IHDR" + struct.pack(
        ">IIBBBBB", width, height, 8, 2, 0, 0, 0)) & 0xFFFFFFFF)
    raw = bytearray()
    for row in rows:
        raw.append(0)
        for r, g, b in row:
            raw += bytes((r, g, b))
    comp = zlib.compress(bytes(raw), 9)
    out += struct.pack(">I4s", len(comp), b"IDAT")
    out += comp
    out += struct.pack(">I", zlib.crc32(b"IDAT" + comp) & 0xFFFFFFFF)
    out += struct.pack(">I4sI", 0, b"IEND",
                       zlib.crc32(b"IEND") & 0xFFFFFFFF)
    return bytes(out)


# ---------------------------------------------------------------- image ops

def _colour_distance(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def trim_margins(width, height, rows):
    """Trim outer rows/columns that are ~all background colour.

    Background is the most common of the four corner pixels. A row or
    column counts as empty when under 1% of its pixels differ from the
    background by more than 28 levels. Keeps a 6px padding. If trimming
    would remove more than 85% of the area, the original is kept.
    """
    corners = [rows[0][0], rows[0][width - 1],
               rows[height - 1][0], rows[height - 1][width - 1]]
    bg = max(set(corners), key=corners.count)

    def row_ink(y):
        return sum(1 for px in rows[y]
                   if _colour_distance(px, bg) > 28) / width

    def col_ink(x):
        return sum(1 for y in range(height)
                   if _colour_distance(rows[y][x], bg) > 28) / height

    top, bottom = 0, height - 1
    while top < bottom and row_ink(top) < 0.01:
        top += 1
    while bottom > top and row_ink(bottom) < 0.01:
        bottom -= 1
    left, right = 0, width - 1
    while left < right and col_ink(left) < 0.01:
        left += 1
    while right > left and col_ink(right) < 0.01:
        right -= 1

    pad = 6
    top = max(0, top - pad)
    left = max(0, left - pad)
    bottom = min(height - 1, bottom + pad)
    right = min(width - 1, right + pad)
    tw, th = right - left + 1, bottom - top + 1
    if tw * th < 0.15 * width * height:
        return width, height, rows
    return tw, th, [row[left:right + 1] for row in rows[top:bottom + 1]]


def scale_bilinear(width, height, rows, tw, th):
    """Scale RGB rows to (tw, th) with bilinear sampling."""
    out = []
    for y in range(th):
        sy = (y + 0.5) * height / th - 0.5
        y0 = max(0, int(sy))
        y1 = min(height - 1, y0 + 1)
        fy = min(max(sy - y0, 0.0), 1.0)
        row = []
        for x in range(tw):
            sx = (x + 0.5) * width / tw - 0.5
            x0 = max(0, int(sx))
            x1 = min(width - 1, x0 + 1)
            fx = min(max(sx - x0, 0.0), 1.0)
            p00 = rows[y0][x0]
            p10 = rows[y0][x1]
            p01 = rows[y1][x0]
            p11 = rows[y1][x1]
            row.append(tuple(
                round((p00[c] * (1 - fx) * (1 - fy)
                       + p10[c] * fx * (1 - fy)
                       + p01[c] * (1 - fx) * fy
                       + p11[c] * fx * fy))
                for c in range(3)))
        out.append(row)
    return out


def compose(width, height, rows, canvas):
    """Place the image on a canvas with a thin gold frame.

    Returns (canvas, canvas, rows). The image is scaled to fit the
    inner area (canvas minus margin) preserving aspect ratio, centred,
    and framed by a 3px muted-gold border around the image itself.
    """
    inner = canvas - 2 * MARGIN
    scale = min(inner / width, inner / height)
    tw = max(1, round(width * scale))
    th = max(1, round(height * scale))
    scaled = scale_bilinear(width, height, rows, tw, th)

    ox = MARGIN + (inner - tw) // 2
    oy = MARGIN + (inner - th) // 2

    canvas_rows = [[BACKDROP] * canvas for _ in range(canvas)]
    for y in range(th):
        canvas_rows[oy + y][ox:ox + tw] = scaled[y]
    # Gold frame around the image rectangle.
    for x in range(ox - BORDER, ox + tw + BORDER):
        for dy in range(BORDER):
            for yy in (oy - BORDER + dy, oy + th + dy):
                if 0 <= yy < canvas and 0 <= x < canvas:
                    canvas_rows[yy][x] = FRAME
    for y in range(oy - BORDER, oy + th + BORDER):
        for dx in range(BORDER):
            for xx in (ox - BORDER + dx, ox + tw + dx):
                if 0 <= y < canvas and 0 <= xx < canvas:
                    canvas_rows[y][xx] = FRAME
    return canvas, canvas, canvas_rows


# ---------------------------------------------------------------- entry point

def default_input():
    here = os.path.dirname(os.path.abspath(__file__))
    repo_asset = os.path.join(here, "assets", "badge-screenshot.png")
    if os.path.exists(repo_asset):
        return repo_asset
    handed = "/input/badge-screenshot.png"
    if os.path.exists(handed):
        return handed
    return repo_asset


def main(argv):
    if len(argv) > 3:
        print("usage: python3 main.py [input [output]]", file=sys.stderr)
        return 2
    in_path = argv[1] if len(argv) > 1 else default_input()
    out_path = argv[2] if len(argv) > 2 else "/output/entry.png"

    try:
        if in_path == "-":
            data = sys.stdin.buffer.read()
        else:
            with open(in_path, "rb") as fh:
                data = fh.read()
    except OSError as exc:
        print("error: cannot read input %s: %s" % (in_path, exc),
              file=sys.stderr)
        return 2
    try:
        width, height, rows = decode_png(data)
    except (ValueError, zlib.error) as exc:
        print("error: invalid PNG input: %s" % exc, file=sys.stderr)
        return 2

    tw, th, trimmed = trim_margins(width, height, rows)

    encoded = None
    used_canvas = None
    for canvas in CANVAS_SIZES:
        cw, ch, composed = compose(tw, th, trimmed, canvas)
        blob = encode_png(cw, ch, composed)
        if len(blob) <= MAX_BYTES:
            encoded, used_canvas = blob, canvas
            break
    if encoded is None:  # smallest canvas still too big; take it anyway
        cw, ch, composed = compose(tw, th, trimmed, CANVAS_SIZES[-1])
        encoded, used_canvas = encode_png(cw, ch, composed), CANVAS_SIZES[-1]

    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "wb") as fh:
        fh.write(encoded)

    print("input: %s (%dx%d)" % (in_path, width, height))
    print("trimmed: %dx%d" % (tw, th))
    print("canvas: %dx%d" % (used_canvas, used_canvas))
    print("output: %s (%d bytes)" % (out_path, len(encoded)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
