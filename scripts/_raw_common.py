#!/usr/bin/env python3
"""Shared pure-stdlib constants and TIFF/EXIF parsing helpers for photo-darkroom."""

from __future__ import annotations

import struct

TIFF_RAW_EXTS = {".nef", ".arw", ".cr2", ".dng", ".orf", ".pef", ".srw", ".iiq"}
OTHER_RAW_EXTS = {".cr3", ".raf", ".rw2"}
RAW_EXTS = TIFF_RAW_EXTS | OTHER_RAW_EXTS
IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
ALL_EXTS = RAW_EXTS | IMG_EXTS
# Standard TIFF magic (42) plus Olympus .ORF ("RO" 0x4F52 / "RS" 0x5352)
TIFF_MAGICS = (42, 0x4F52, 0x5352)


def safe_float(val: object) -> float | None:
    if val is None:
        return None
    if isinstance(val, (list, tuple)):
        if not val:
            return None
        val = val[0]
    try:
        return float(val)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def safe_int(val: object) -> int | None:
    if val is None:
        return None
    if isinstance(val, (list, tuple)):
        for item in val:
            try:
                iv = int(item)
                if iv != 0:
                    return iv
            except (TypeError, ValueError):
                continue
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def clean_str(val: object) -> str | None:
    if val is None:
        return None
    if isinstance(val, (bytes, bytearray)):
        text = bytes(val).split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
    else:
        text = str(val).replace("\x00", "").strip()
    return text or None


def format_shutter(shutter_s: float | None) -> str | None:
    if shutter_s is None or shutter_s <= 0:
        return None
    if shutter_s < 0.5:
        return f"1/{round(1.0 / shutter_s)}s"
    return f"{shutter_s:g}s"


def read_tiff_ifd(data: bytes, offset: int, endian: str) -> tuple[dict[int, object], int]:
    """Read one TIFF IFD and return (tag_dict, next_ifd_offset)."""
    if offset <= 0 or offset + 2 > len(data):
        return {}, 0
    count = struct.unpack_from(endian + "H", data, offset)[0]
    entries: dict[int, object] = {}
    type_sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}
    pos = offset + 2
    for _ in range(count):
        if pos + 12 > len(data):
            break
        tag, kind, num = struct.unpack_from(endian + "HHI", data, pos)
        size = type_sizes.get(kind, 0)
        total = size * num
        if total > 0 and num < 65536:
            if total <= 4:
                val_pos = pos + 8
            else:
                val_pos = struct.unpack_from(endian + "I", data, pos + 8)[0]
            if 0 <= val_pos and val_pos + total <= len(data):
                raw = data[val_pos:val_pos + total]
                if kind == 2:
                    entries[tag] = clean_str(raw)
                elif kind == 3:
                    vals = struct.unpack(endian + f"{num}H", raw)
                    entries[tag] = vals[0] if num == 1 else list(vals)
                elif kind == 4:
                    vals = struct.unpack(endian + f"{num}I", raw)
                    entries[tag] = vals[0] if num == 1 else list(vals)
                elif kind == 5:
                    out = []
                    for i in range(num):
                        n, d = struct.unpack_from(endian + "II", raw, i * 8)
                        out.append((n / d) if d else None)
                    entries[tag] = out[0] if num == 1 else out
                elif kind == 10:
                    out = []
                    for i in range(num):
                        n, d = struct.unpack_from(endian + "ii", raw, i * 8)
                        out.append((n / d) if d else None)
                    entries[tag] = out[0] if num == 1 else out
                elif kind == 9:
                    vals = struct.unpack(endian + f"{num}i", raw)
                    entries[tag] = vals[0] if num == 1 else list(vals)
                else:
                    entries[tag] = raw
        pos += 12
    next_ifd = struct.unpack_from(endian + "I", data, pos)[0] if pos + 4 <= len(data) else 0
    return entries, next_ifd
