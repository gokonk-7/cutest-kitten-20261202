#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown — make.fun entry.

Produces one AI-generated kitten picture at /output/entry.png.

The picture itself is bundled with this repository as kitten.jpg
(AI-generated with Muse's image tools). This program does no network
access and needs no downloads at runtime: it copies the bundled asset
to the output location after validating it against the competition gate
(whole PNG or JPEG, at most 1 MiB, at most 1024x1024 pixels).

Usage:
    python3 main.py

The output directory defaults to /output. For local testing it can be
overridden with the OUTPUT_DIR environment variable, e.g.:

    OUTPUT_DIR=/tmp/out python3 main.py
"""

import os
import shutil
import struct
import sys
import zlib

# Competition gate limits (see kit/RULES.txt, "The gate").
MAX_BYTES = 1_048_576          # 1 MiB
MAX_WIDTH = 1024
MAX_HEIGHT = 1024

# The bundled picture, shipped next to this file in the repository.
ASSET_NAME = "kitten.jpg"

# Default output location required by the competition.
DEFAULT_OUTPUT_DIR = "/output"
OUTPUT_NAME = "entry.png"


def fail(message):
    """Print an error and exit non-zero."""
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def read_png_dimensions(data):
    """Return (width, height) of a PNG byte string, or None if not a PNG."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def read_jpeg_dimensions(data):
    """Return (width, height) of a JPEG byte string, or None if not a JPEG."""
    if len(data) < 2 or data[:2] != b"\xff\xd8":
        return None
    pos = 2
    while pos + 9 < len(data):
        if data[pos] != 0xFF:
            return None
        marker = data[pos + 1]
        # Markers without a length field: standalone / restart markers.
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        seg_len = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if seg_len < 2 or pos + 2 + seg_len > len(data):
            return None
        # SOF0/SOF2 (baseline/progressive) carry the dimensions.
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + seg_len
    return None


def validate_image(data):
    """Check the asset against the competition gate.

    Returns (format, width, height) on success, exits non-zero otherwise.
    """
    if len(data) > MAX_BYTES:
        fail(f"asset is {len(data)} bytes, over the 1 MiB limit "
             f"({MAX_BYTES} bytes)")

    dims = read_png_dimensions(data)
    fmt = "PNG"
    if dims is None:
        dims = read_jpeg_dimensions(data)
        fmt = "JPEG"
    if dims is None:
        fail("asset is neither a whole PNG nor a whole JPEG image")

    width, height = dims
    if width > MAX_WIDTH or height > MAX_HEIGHT:
        fail(f"asset is {width}x{height}, over the 1024x1024 limit")

    # A truncated file would pass the header checks above but is not a
    # whole image. Verify the full payload ends the way it should:
    # a PNG ends with its 12-byte IEND chunk, a JPEG with the EOI marker.
    if fmt == "PNG":
        iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))
        if not data.rstrip(b"\x00").endswith(iend):
            fail("PNG asset looks truncated (no IEND chunk at the end)")
    else:
        if not data.rstrip(b"\x00").endswith(b"\xff\xd9"):
            fail("JPEG asset looks truncated (no end-of-image marker)")

    return fmt, width, height


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    asset_path = os.path.join(here, ASSET_NAME)
    if not os.path.isfile(asset_path):
        fail(f"bundled asset not found: {asset_path}")

    with open(asset_path, "rb") as fh:
        data = fh.read()

    fmt, width, height = validate_image(data)

    out_dir = os.environ.get("OUTPUT_DIR") or DEFAULT_OUTPUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, OUTPUT_NAME)

    # Write via a temporary file so a failed run never leaves a
    # half-written entry behind, then move it into place.
    tmp_path = out_path + ".tmp"
    with open(tmp_path, "wb") as fh:
        fh.write(data)
    shutil.move(tmp_path, out_path)

    size = os.path.getsize(out_path)
    print(f"wrote {out_path}")
    print(f"format: {fmt}, dimensions: {width}x{height}, size: {size} bytes")


if __name__ == "__main__":
    main()
