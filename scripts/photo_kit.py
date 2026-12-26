#!/usr/bin/env python3
"""Cross-platform deterministic visual helper for the photo-darkroom skill.

Subcommands:
  preview  Extract embedded camera JPEG previews from RAW files (stdlib-first).
  inspect  Build 1:1 sharpness, exposure, shadow-cast & Before/After cards.
  sheet    Build contact sheets, comparisons (strip/grid), 10% grids, or level guides.
  deliver  Export color-managed sRGB, GPS-stripped, QA-checked delivery files.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Iterable

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from _raw_common import (  # noqa: E402
    IMG_EXTS,
    RAW_EXTS,
    TIFF_MAGICS,
    format_shutter,
    read_tiff_ifd,
    safe_float,
    safe_int,
)

# TIFF IFD0 structural tags that must not leak into JPEG/WebP EXIF APP1.
TIFF_STRUCTURAL_TAGS = {
    254, 255, 256, 257, 258, 259, 262, 266, 273, 277, 278,
    279, 284, 317, 322, 323, 324, 325, 330, 513, 514,
}


# ---------------------------------------------------------------------------
# RAW embedded JPEG extraction (pure stdlib primary, exiftool optional)
# ---------------------------------------------------------------------------

def _extract_tiff_largest_jpeg(data: bytes) -> tuple[bytes | None, int, dict[int, object]]:
    """Parse TIFF IFDs & SubIFDs to locate the largest embedded JPEG preview."""
    if len(data) < 8 or data[:2] not in (b"II", b"MM"):
        return None, 1, {}
    endian = "<" if data[:2] == b"II" else ">"
    magic = struct.unpack_from(endian + "H", data, 2)[0]
    if magic not in TIFF_MAGICS:
        return None, 1, {}

    first_ifd = struct.unpack_from(endian + "I", data, 4)[0]
    queue = [first_ifd]
    visited: set[int] = set()
    best: bytes | None = None
    orientation = 1
    exif_tags: dict[int, object] = {}

    while queue:
        off = queue.pop(0)
        if off <= 0 or off in visited or off >= len(data):
            continue
        visited.add(off)
        tags, next_ifd = read_tiff_ifd(data, off, endian)
        if off == first_ifd:
            if isinstance(tags.get(274), int):
                orientation = int(tags[274])
            exif_off = tags.get(34665)
            if isinstance(exif_off, int) and exif_off > 0:
                exif_tags, _ = read_tiff_ifd(data, exif_off, endian)

        # Check both JPEGInterchangeFormat (513/514) and Canon .CR2-style JPEG strips (Compression=6, 273/279).
        candidates: list[tuple[object, object]] = [(tags.get(513), tags.get(514))]
        if tags.get(259) == 6:
            candidates.append((tags.get(273), tags.get(279)))
        for start, length in candidates:
            if isinstance(start, int) and isinstance(length, int) and length > 4096:
                end = start + length
                if 0 <= start and end <= len(data) and data[start:start + 2] == b"\xff\xd8":
                    if best is None or length > len(best):
                        best = data[start:end]

        sub_ifds = tags.get(330)
        if isinstance(sub_ifds, int):
            queue.append(sub_ifds)
        elif isinstance(sub_ifds, list):
            for s in sub_ifds:
                if isinstance(s, int):
                    queue.append(s)

        if next_ifd:
            queue.append(next_ifd)

    return best, orientation, exif_tags


def _scan_largest_jpeg_stream(data: bytes) -> bytes | None:
    """Fallback JPEG SOI..EOI scanner for non-TIFF RAWs (e.g. CR3, RAF, RW2)."""
    best: bytes | None = None
    pos = 0
    n = len(data)
    while True:
        soi = data.find(b"\xff\xd8\xff", pos)
        if soi < 0:
            break
        # Walk markers until SOS (0xDA), then find EOI (0xD9)
        cur = soi + 2
        valid = False
        while cur + 4 <= n and data[cur] == 0xFF:
            while cur < n and data[cur] == 0xFF:
                cur += 1
            if cur >= n:
                break
            marker = data[cur]
            cur += 1
            if marker == 0xD9:  # EOI
                break
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                continue
            if cur + 2 > n:
                break
            seg_len = struct.unpack_from(">H", data, cur)[0]
            if seg_len < 2 or cur + seg_len > n:
                break
            if marker in (0xC0, 0xC1, 0xC2):
                valid = True
            cur += seg_len
            if marker == 0xDA:  # Start of Scan -> jump to next EOI
                eoi = data.find(b"\xff\xd9", cur)
                if eoi > 0 and valid:
                    cand = data[soi:eoi + 2]
                    if len(cand) > 16384 and (best is None or len(cand) > len(best)):
                        best = cand
                    pos = eoi + 2
                    break
                else:
                    pos = soi + 3
                    break
        else:
            pos = soi + 3
        if pos <= soi:
            pos = soi + 3
    return best


def extract_raw_preview_bytes(raw_path: Path) -> tuple[bytes, int, dict[int, object]]:
    """Return (jpeg_bytes, tiff_orientation, exif_tags) for a camera RAW file."""
    data = raw_path.read_bytes()
    jpeg, orientation, exif_tags = _extract_tiff_largest_jpeg(data)
    if jpeg is not None:
        return jpeg, orientation, exif_tags

    # Try exiftool if available (best for CR3/RAF/ORF edge cases)
    exiftool = shutil.which("exiftool")
    if exiftool:
        for tag in ("-PreviewImage", "-JpgFromRaw"):
            proc = subprocess.run(
                [exiftool, "-b", tag, str(raw_path)],
                capture_output=True,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.startswith(b"\xff\xd8"):
                return proc.stdout, 1, {}

    jpeg = _scan_largest_jpeg_stream(data)
    if jpeg is not None:
        return jpeg, 1, {}

    raise RuntimeError(f"Could not locate embedded JPEG preview in {raw_path.name}")


# ---------------------------------------------------------------------------
# Pillow / NumPy lazy helpers
# ---------------------------------------------------------------------------

def _require_pil():
    try:
        from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps
        return Image, ImageCms, ImageDraw, ImageFont, ImageOps
    except ImportError as exc:
        sys.exit(f"[ERROR] Pillow is required for this subcommand (pip install pillow): {exc}")


def _require_numpy():
    try:
        import numpy as np
        return np
    except ImportError as exc:
        sys.exit(f"[ERROR] numpy is required for this subcommand (pip install numpy): {exc}")


def _apply_orientation(im, orientation: int):
    Image, _, _, _, ImageOps = _require_pil()
    # Apply embedded EXIF first; if missing, honor TIFF IFD0 orientation.
    exif_ori = im.getexif().get(274, 1)
    if exif_ori != 1:
        return ImageOps.exif_transpose(im)
    ops = {
        2: lambda i: i.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        3: lambda i: i.transpose(Image.Transpose.ROTATE_180),
        4: lambda i: i.transpose(Image.Transpose.FLIP_TOP_BOTTOM),
        5: lambda i: i.transpose(Image.Transpose.TRANSPOSE),
        6: lambda i: i.transpose(Image.Transpose.ROTATE_270),
        7: lambda i: i.transpose(Image.Transpose.TRANSVERSE),
        8: lambda i: i.transpose(Image.Transpose.ROTATE_90),
    }
    fn = ops.get(orientation)
    return fn(im) if fn else im


def _normalize_16bit_gray(im):
    """Scale 16-bit/32-bit integer grayscale modes down to 8-bit 'L' without white clipping."""
    icc = im.info.get("icc_profile")
    if im.mode in ("I;16", "I;16L", "I;16B", "I;16N"):
        out = im.convert("I").point(lambda v: v * (1.0 / 256.0), "L")
    elif im.mode == "I":
        out = im.point(lambda v: v * (1.0 / 256.0), "L")
    else:
        return im
    if icc:
        out.info["icc_profile"] = icc
    return out


def _convert_to_srgb(im):
    Image, ImageCms, _, _, _ = _require_pil()
    im = _normalize_16bit_gray(im)
    src_icc = im.info.get("icc_profile")
    if src_icc:
        try:
            src_profile = ImageCms.ImageCmsProfile(io.BytesIO(src_icc))
            dst_profile = ImageCms.createProfile("sRGB")
            base = im.convert("RGB") if im.mode not in ("RGB", "RGBA", "CMYK", "L") else im
            converted = ImageCms.profileToProfile(
                base,
                src_profile,
                dst_profile,
                renderingIntent=ImageCms.Intent.PERCEPTUAL,
                outputMode="RGB",
            )
            if converted is not None:
                return converted
        except Exception:
            pass
    return im.convert("RGB")


def _open_image_any(path: Path):
    """Open either a standard raster image or a camera RAW (via embedded preview), converted to sRGB."""
    Image, _, _, _, _ = _require_pil()
    if path.suffix.lower() in RAW_EXTS:
        jpeg, ori, raw_exif = extract_raw_preview_bytes(path)
        im = Image.open(io.BytesIO(jpeg))
        im.load()
        icc = im.info.get("icc_profile")
        exif = raw_exif or im.getexif()
        im = _apply_orientation(im, ori)
        if icc:
            im.info["icc_profile"] = icc
        return _convert_to_srgb(im), exif
    with Image.open(path) as raw_im:
        raw_im.load()
        icc = raw_im.info.get("icc_profile")
        exif = raw_im.getexif()
        ori = safe_int(exif.get(274)) or 1
        im = _apply_orientation(raw_im.copy(), ori)
        if icc:
            im.info["icc_profile"] = icc
        return _convert_to_srgb(im), exif


def _load_font(size: int):
    _, _, _, ImageFont, _ = _require_pil()
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for font_path in candidates:
        if Path(font_path).exists():
            try:
                return ImageFont.truetype(font_path, size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _srgb_icc() -> bytes:
    _, ImageCms, _, _, _ = _require_pil()
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _collect_files(inputs: Iterable[Path], allowed_exts: set[str]) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()
    for item in inputs:
        if item.is_dir():
            for child in sorted(item.iterdir()):
                if child.is_file() and child.suffix.lower() in allowed_exts:
                    resolved = child.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(child)
        elif item.is_file():
            resolved = item.resolve()
            if resolved not in seen:
                seen.add(resolved)
                found.append(item)
        else:
            print(f"[WARN] Path not found: {item}", file=sys.stderr)
    return found


def _unique_stem(path: Path, used: set[str]) -> str:
    """Return a collision-free output stem for a batch of input paths."""
    base = path.stem
    if base.lower() not in used:
        used.add(base.lower())
        return base
    ext_tag = path.suffix.lstrip(".").lower()
    cand = f"{base}_{ext_tag}" if ext_tag else f"{base}_2"
    if cand.lower() not in used:
        used.add(cand.lower())
        return cand
    idx = 2
    while f"{cand}_{idx}".lower() in used:
        idx += 1
    unique = f"{cand}_{idx}"
    used.add(unique.lower())
    return unique


def _format_exif_brief(exif) -> str:
    if not exif:
        return ""
    ifd = exif if isinstance(exif, dict) else (exif.get_ifd(0x8769) if hasattr(exif, "get_ifd") else {})
    parts: list[str] = []
    fl = safe_float(ifd.get(37386))  # FocalLength
    if fl is not None and fl > 0:
        parts.append(f"{fl:.0f}mm")
    fn = safe_float(ifd.get(33437))  # FNumber
    if fn is not None and fn > 0:
        parts.append(f"f/{fn:.1f}")
    et = safe_float(ifd.get(33434))  # ExposureTime
    shutter = format_shutter(et)
    if shutter:
        parts.append(shutter)
    iso = safe_int(ifd.get(34855))  # ISOSpeedRatings
    if iso is not None and iso > 0:
        parts.append(f"ISO{iso}")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Subcommand 1: preview
# ---------------------------------------------------------------------------

def cmd_preview(args: argparse.Namespace) -> int:
    files = _collect_files([Path(p) for p in args.inputs], RAW_EXTS)
    if not files:
        print("[WARN] No RAW files found.", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    used_stems: set[str] = set()

    for raw_path in files:
        out_stem = _unique_stem(raw_path, used_stems)
        dst = out_dir / f"{out_stem}.jpg"
        if dst.exists() and not args.overwrite:
            results.append({"source": raw_path.name, "output": str(dst), "status": "skipped"})
            continue
        try:
            jpeg, ori, _ = extract_raw_preview_bytes(raw_path)
            size_wh = None
            try:
                Image, _, _, _, _ = _require_pil()
                im = Image.open(io.BytesIO(jpeg))
                im.load()
                icc = im.info.get("icc_profile")
                needs_reencode = args.max_size > 0 or ori != 1 or bool(icc)
                if needs_reencode:
                    im = _apply_orientation(im, ori)
                    if icc:
                        im.info["icc_profile"] = icc
                    im = _convert_to_srgb(im)
                    if args.max_size > 0:
                        im.thumbnail((args.max_size, args.max_size), Image.Resampling.LANCZOS)
                    im.save(dst, quality=92, icc_profile=_srgb_icc())
                    size_wh = list(im.size)
                else:
                    dst.write_bytes(jpeg)
            except SystemExit:
                dst.write_bytes(jpeg)
            results.append({
                "source": raw_path.name,
                "output": str(dst),
                "size": size_wh,
                "status": "ok",
            })
        except Exception as exc:
            results.append({"source": raw_path.name, "error": str(exc), "status": "error"})

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if any(r["status"] in ("ok", "skipped") for r in results) else 1


# ---------------------------------------------------------------------------
# Subcommand 2: inspect (1:1 sharpness & exposure verification cards)
# ---------------------------------------------------------------------------

def _laplacian_var(gray_f32) -> float:
    np = _require_numpy()
    if gray_f32.shape[0] < 3 or gray_f32.shape[1] < 3:
        return 0.0
    lap = (
        -4.0 * gray_f32[1:-1, 1:-1]
        + gray_f32[:-2, 1:-1]
        + gray_f32[2:, 1:-1]
        + gray_f32[1:-1, :-2]
        + gray_f32[1:-1, 2:]
    )
    return float(np.var(lap))


def _pick_auto_points(arr) -> list[tuple[float, float]]:
    """Select 3 high-signal normalized (x, y) crop centers via detail energy."""
    np = _require_numpy()
    h, w = arr.shape[:2]
    step = max(1, max(h, w) // 320)
    small = arr[::step, ::step].astype(np.float32)
    gray = small @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lap = np.abs(
        -4.0 * gray[1:-1, 1:-1]
        + gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
    )
    gh, gw = 8, 8
    lh, lw = lap.shape
    scores: list[tuple[float, float, float]] = []
    for r in range(gh):
        for c in range(gw):
            cy = (r + 0.5) / gh
            cx = (c + 0.5) / gw
            if cx < 0.08 or cx > 0.92 or cy < 0.08 or cy > 0.92:
                continue
            y0, y1 = int(r * lh / gh), max(int((r + 1) * lh / gh), int(r * lh / gh) + 1)
            x0, x1 = int(c * lw / gw), max(int((c + 1) * lw / gw), int(c * lw / gw) + 1)
            scores.append((float(lap[y0:y1, x0:x1].mean()), cx, cy))
    scores.sort(reverse=True)

    chosen: list[tuple[float, float]] = []
    for _, cx, cy in scores:
        if all(math.hypot(cx - ox, cy - oy) >= 0.25 for ox, oy in chosen):
            chosen.append((round(cx, 3), round(cy, 3)))
        if len(chosen) == 2:
            break
    if all(math.hypot(0.5 - ox, 0.5 - oy) >= 0.18 for ox, oy in chosen):
        chosen.append((0.5, 0.5))
    else:
        for _, cx, cy in scores:
            if all(math.hypot(cx - ox, cy - oy) >= 0.20 for ox, oy in chosen):
                chosen.append((round(cx, 3), round(cy, 3)))
                break
    while len(chosen) < 3:
        chosen.append((0.5, 0.5))
    return chosen[:3]


def _check_corner_black(arr) -> dict[str, object]:
    """Detect accidental dead-black corner triangles left after rotation/straightening."""
    h, w = arr.shape[:2]
    patch = max(8, min(24, min(w, h) // 80))
    coords = {
        "TL": arr[:patch, :patch],
        "TR": arr[:patch, w - patch:],
        "BL": arr[h - patch:, :patch],
        "BR": arr[h - patch:, w - patch:],
    }
    ratios: dict[str, object] = {}
    flagged: list[str] = []
    for name, region in coords.items():
        frac = round(float((region.max(axis=2) <= 2).mean()), 3)
        ratios[name] = frac
        if frac >= 0.25:
            flagged.append(name)
    ratios["flagged"] = flagged
    return ratios


def _parse_points(spec: str) -> list[tuple[float, float]]:
    pts = []
    for token in spec.split(";"):
        token = token.strip()
        if not token:
            continue
        parts = token.split(",")
        if len(parts) != 2:
            sys.exit(f"[ERROR] Invalid --points entry (expected 'x,y'): {token}")
        xs, ys = parts
        pts.append((max(0.0, min(1.0, float(xs))), max(0.0, min(1.0, float(ys)))))
    if not pts:
        sys.exit("[ERROR] --points must contain at least one 'x,y' pair (or 'auto').")
    return pts[:3]


def _exposure_and_cast_stats(arr) -> dict[str, object]:
    """Compute fast tonal percentiles, clipping, corner-black, and Zone I-III shadow cast."""
    np = _require_numpy()
    h, w = arr.shape[:2]
    corner_black = _check_corner_black(arr)
    stride = max(1, max(w, h) // 1600)
    sample = arr[::stride, ::stride]
    luma = (
        0.2126 * sample[:, :, 0]
        + 0.7152 * sample[:, :, 1]
        + 0.0722 * sample[:, :, 2]
    )
    p05, p50, p995 = [round(float(v), 1) for v in np.percentile(luma, [0.5, 50.0, 99.5])]
    hi_pct = round(float((sample.max(axis=2) >= 253).mean() * 100.0), 2)
    lo_pct = round(float((sample.max(axis=2) <= 2).mean() * 100.0), 2)

    shadow_mask = (luma >= 5.0) & (luma <= 55.0)
    shadow_rgb: list[float] | None = None
    shadow_b_minus_r: float | None = None
    if int(shadow_mask.sum()) >= 32:
        smean = sample[shadow_mask].mean(axis=0)
        shadow_rgb = [round(float(v), 1) for v in smean]
        shadow_b_minus_r = round(float(smean[2] - smean[0]), 1)

    return {
        "p0.5": p05,
        "p50": p50,
        "p99.5": p995,
        "hi_pct": hi_pct,
        "lo_pct": lo_pct,
        "corner_black": corner_black,
        "shadow_rgb": shadow_rgb,
        "shadow_b_minus_r": shadow_b_minus_r,
    }


def _extract_crop_metrics(im, cx: float, cy: float, crop_sz: int):
    """Extract a 1:1 square crop centered near normalized (cx, cy) with sharpness & RGB mean."""
    np = _require_numpy()
    w, h = im.size
    half = crop_sz // 2
    x0 = max(0, min(w - crop_sz, int(cx * w) - half)) if w > crop_sz else 0
    y0 = max(0, min(h - crop_sz, int(cy * h) - half)) if h > crop_sz else 0
    x1 = min(w, x0 + crop_sz)
    y1 = min(h, y0 + crop_sz)
    sub = im.crop((x0, y0, x1, y1))
    sub_arr = np.asarray(sub, dtype=np.float32)
    sub_gray = sub_arr @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lap_v = round(_laplacian_var(sub_gray), 1)
    rgb_mean = [round(float(v), 1) for v in sub_arr.mean(axis=(0, 1))]
    return sub, (x0, y0, x1, y1), lap_v, rgb_mean


def cmd_inspect(args: argparse.Namespace) -> int:
    Image, _, ImageDraw, _, _ = _require_pil()
    np = _require_numpy()

    files = _collect_files([Path(p) for p in args.inputs], IMG_EXTS | RAW_EXTS)
    if not files:
        print("[WARN] No supported image or RAW files found.", file=sys.stderr)
        return 1

    before_path = Path(args.compare) if args.compare else None
    before_im = None
    if before_path is not None:
        if not before_path.is_file():
            sys.exit(f"[ERROR] --compare file not found: {before_path}")
        before_im, _ = _open_image_any(before_path)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    crop_sz = max(32, args.crop_size)
    colors = ["#ff5c5c", "#4cc9f0", "#ffd166"]
    font_md = _load_font(18)
    font_sm = _load_font(15)
    summary = []
    used_stems: set[str] = set()

    for path in files:
        out_stem = _unique_stem(path, used_stems)
        im, exif = _open_image_any(path)
        w, h = im.size
        arr = np.asarray(im, dtype=np.uint8)
        stats = _exposure_and_cast_stats(arr)
        p05, p50, p995 = stats["p0.5"], stats["p50"], stats["p99.5"]
        hi_pct, lo_pct = stats["hi_pct"], stats["lo_pct"]
        corner_black = stats["corner_black"]
        shadow_rgb = stats["shadow_rgb"]
        shadow_br = stats["shadow_b_minus_r"]

        if max(w, h) < 2000:
            if path.suffix.lower() in RAW_EXTS:
                low_res_warning = (
                    f"Embedded RAW preview is {w}x{h} (<2000px, common on Sony ARW / some mirrorless RAWs); "
                    "export a full-res render via your RAW engine for true 1:1 sharpness check."
                )
            else:
                low_res_warning = (
                    f"Input is {w}x{h} (<2000px); pass original RAW or full-res file for true 1:1 sharpness check."
                )
        else:
            low_res_warning = None
        compare_mismatch_warning = None
        if before_im is not None:
            bw, bh = before_im.size
            ar_diff = abs((w / max(h, 1)) - (bw / max(bh, 1))) / max(bw / max(bh, 1), 1e-6)
            sz_diff = max(abs(w - bw) / max(w, bw, 1), abs(h - bh) / max(h, bh, 1))
            if ar_diff > 0.005 or sz_diff > 0.02:
                compare_mismatch_warning = (
                    f"Compare size/aspect mismatch: candidate is {w}x{h} vs compare {bw}x{bh}; "
                    "normalized 1:1 crops may not align to identical scene pixels."
                )

        pts = _pick_auto_points(arr) if args.points == "auto" else _parse_points(args.points)
        crops, boxes, sharpness, crop_rgbs = [], [], [], []
        before_crops, before_sharpness, before_rgbs = [], [], []

        for cx, cy in pts:
            sub, box, lap_v, rgb_m = _extract_crop_metrics(im, cx, cy, crop_sz)
            crops.append(sub)
            boxes.append(box)
            sharpness.append(lap_v)
            crop_rgbs.append(rgb_m)
            if before_im is not None:
                b_sub, _, b_lap, b_rgb = _extract_crop_metrics(before_im, cx, cy, crop_sz)
                before_crops.append(b_sub)
                before_sharpness.append(b_lap)
                before_rgbs.append(b_rgb)

        # Compose inspection card: left overview + right 1:1 crops (or Before | After pairs)
        pad = 16
        pair_gap = 8
        panel_h = len(crops) * crop_sz + (len(crops) - 1) * pad
        ov_max_w = 880
        scale = min(ov_max_w / w, panel_h / h, 1.0)
        ov_w, ov_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        overview = im.resize((ov_w, ov_h), Image.Resampling.LANCZOS)

        ov_draw = ImageDraw.Draw(overview)
        for idx, (x0, y0, x1, y1) in enumerate(boxes):
            col = colors[idx % len(colors)]
            rx0, ry0, rx1, ry1 = [int(round(v * scale)) for v in (x0, y0, x1, y1)]
            ov_draw.rectangle((rx0, ry0, rx1, ry1), outline=col, width=3)
            ov_draw.rectangle((rx0, max(0, ry0 - 22), rx0 + 24, max(22, ry0)), fill=col)
            ov_draw.text((rx0 + 6, max(1, ry0 - 21)), str(idx + 1), fill="#111111", font=font_sm)

        right_w = (crop_sz * 2 + pair_gap) if before_im is not None else crop_sz
        card_w = pad * 3 + ov_w + right_w
        exif_str = _format_exif_brief(exif)
        res_tag = " [LOW-RES]" if low_res_warning else ""
        mismatch_tag = " [DIFF-SIZE]" if compare_mismatch_warning else ""
        cmp_tag = f" vs {before_path.name}" if before_path is not None else ""
        line_meta = f"{path.name}{cmp_tag}  ({w}x{h}){res_tag}{mismatch_tag}" + (f"  |  {exif_str}" if exif_str else "")
        line_stats = f"p0.5={p05}  p50={p50}  p99.5={p995}  |  HI={hi_pct}%  LO={lo_pct}%"
        if shadow_br is not None and abs(shadow_br) >= 4.0:
            line_stats += f"  |  SH_B-R={shadow_br:+.1f}"
        if corner_black["flagged"]:
            line_stats += f"  |  BLACK_CORNER={','.join(corner_black['flagged'])}"
        single_line = f"{line_meta}  |  {line_stats}"

        measure_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        single_w = measure_draw.textbbox((0, 0), single_line, font=font_md)[2]
        use_two_lines = single_w > (card_w - pad * 2)
        header_h = 72 if use_two_lines else 46

        card_h = header_h + pad * 2 + max(ov_h, panel_h)
        card = Image.new("RGB", (card_w, card_h), "#1b1c1e")
        draw = ImageDraw.Draw(card)

        if use_two_lines:
            draw.text((pad, 10), line_meta, fill="#f0f0f0", font=font_md)
            draw.text((pad, 38), line_stats, fill="#cfcfcf", font=font_md)
        else:
            draw.text((pad, 13), single_line, fill="#f0f0f0", font=font_md)

        ov_y = header_h + pad + (max(ov_h, panel_h) - ov_h) // 2
        card.paste(overview, (pad, ov_y))

        right_x = pad * 2 + ov_w
        for idx, (crop_im, lap_v) in enumerate(zip(crops, sharpness)):
            cy_top = header_h + pad + idx * (crop_sz + pad)
            col = colors[idx % len(colors)]

            def _paste_labeled(tile_im, x_pos, tag_text):
                card.paste(tile_im, (x_pos, cy_top))
                draw.rectangle(
                    (x_pos, cy_top, x_pos + tile_im.width - 1, cy_top + tile_im.height - 1),
                    outline=col,
                    width=3,
                )
                tb = draw.textbbox((0, 0), tag_text, font=font_sm)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
                draw.rectangle((x_pos + 3, cy_top + 3, x_pos + tw + 16, cy_top + th + 13), fill="#111111")
                draw.text((x_pos + 9, cy_top + 7), tag_text, fill=col, font=font_sm)

            if before_im is not None:
                _paste_labeled(before_crops[idx], right_x, f"#{idx + 1} BEFORE  L={before_sharpness[idx]}")
                _paste_labeled(crop_im, right_x + crop_sz + pair_gap, f"#{idx + 1} AFTER  L={lap_v}")
            else:
                _paste_labeled(crop_im, right_x, f"#{idx + 1}  1:1  L={lap_v}")

        suffix = "_compare_inspect.jpg" if before_im is not None else "_inspect.jpg"
        out_path = out_dir / f"{out_stem}{suffix}"
        card.save(out_path, quality=92, icc_profile=_srgb_icc())
        entry: dict[str, object] = {
            "file": path.name,
            "size": [w, h],
            "exif": exif_str,
            "p0.5": p05,
            "p50": p50,
            "p99.5": p995,
            "hi_pct": hi_pct,
            "lo_pct": lo_pct,
            "shadow_rgb": shadow_rgb,
            "shadow_b_minus_r": shadow_br,
            "corner_black": corner_black,
            "sharpness_L": sharpness,
            "crop_rgb": crop_rgbs,
            "points": pts,
            "card": str(out_path),
        }
        if before_path is not None and before_im is not None:
            entry["compare_source"] = before_path.name
            entry["compare_size"] = list(before_im.size)
            entry["before_sharpness_L"] = before_sharpness
            entry["before_crop_rgb"] = before_rgbs
            if compare_mismatch_warning:
                entry["compare_mismatch_warning"] = compare_mismatch_warning
        if low_res_warning:
            entry["low_res_warning"] = low_res_warning
        summary.append(entry)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Subcommand 3: sheet (contact / compare / grid / level)
# ---------------------------------------------------------------------------

def _build_contact_sheets(files: list[Path], out: Path, cols: int, tile: int, max_per_sheet: int) -> list[str]:
    Image, _, ImageDraw, _, _ = _require_pil()
    font = _load_font(16)
    pad = 14
    label_h = 28
    saved: list[str] = []
    out.parent.mkdir(parents=True, exist_ok=True)
    pages = [files[i:i + max_per_sheet] for i in range(0, len(files), max_per_sheet)]

    for page_idx, batch in enumerate(pages, start=1):
        rows = math.ceil(len(batch) / cols)
        cell_w = tile
        cell_h = int(tile * 0.72) + label_h
        sheet_w = pad + cols * (cell_w + pad)
        sheet_h = pad + rows * (cell_h + pad)
        canvas = Image.new("RGB", (sheet_w, sheet_h), "#1b1c1e")
        draw = ImageDraw.Draw(canvas)

        for local_i, path in enumerate(batch):
            global_i = (page_idx - 1) * max_per_sheet + local_i + 1
            r, c = divmod(local_i, cols)
            x = pad + c * (cell_w + pad)
            y = pad + r * (cell_h + pad)
            im, _ = _open_image_any(path)
            max_h = cell_h - label_h
            im.thumbnail((cell_w, max_h), Image.Resampling.LANCZOS)
            ox = x + (cell_w - im.width) // 2
            oy = y + (max_h - im.height) // 2
            canvas.paste(im, (ox, oy))
            label = f"#{global_i:02d} {path.stem}"
            draw.text((x + 2, y + max_h + 5), label[:36], fill="#e6e6e6", font=font)

        if len(pages) == 1:
            target = out
        else:
            target = out.with_name(f"{out.stem}_{page_idx:02d}{out.suffix or '.jpg'}")
        canvas.save(target, quality=90, icc_profile=_srgb_icc())
        saved.append(str(target))
    return saved


def _build_compare_sheet(files: list[Path], out: Path, tile: int, labels: list[str], cols: int) -> str:
    Image, _, ImageDraw, _, _ = _require_pil()
    font = _load_font(20)
    pad = 14
    header_h = 34

    if cols <= 0:
        # Classic single horizontal strip matched by height
        resized = []
        for path in files:
            im, _ = _open_image_any(path)
            scale = tile / im.height
            new_w = max(1, int(round(im.width * scale)))
            resized.append(im.resize((new_w, tile), Image.Resampling.LANCZOS))

        total_w = pad + sum(im.width + pad for im in resized)
        total_h = header_h + tile + pad * 2
        canvas = Image.new("RGB", (total_w, total_h), "#1b1c1e")
        draw = ImageDraw.Draw(canvas)

        cur_x = pad
        for idx, (im, path) in enumerate(zip(resized, files)):
            lbl = labels[idx] if idx < len(labels) and labels[idx] else path.stem
            draw.text((cur_x + 4, 8), lbl, fill="#f2f2f2", font=font)
            canvas.paste(im, (cur_x, header_h + pad))
            cur_x += im.width + pad
    else:
        # Multi-column labeled moodboard / comparison grid (e.g. --cols 2 for 2x2)
        rows = math.ceil(len(files) / cols)
        cell_w = tile
        cell_h = int(round(tile * 0.68))
        total_w = pad + cols * (cell_w + pad)
        total_h = pad + rows * (header_h + cell_h + pad)
        canvas = Image.new("RGB", (total_w, total_h), "#1b1c1e")
        draw = ImageDraw.Draw(canvas)

        for idx, path in enumerate(files):
            r, c = divmod(idx, cols)
            x = pad + c * (cell_w + pad)
            y = pad + r * (header_h + cell_h + pad)
            im, _ = _open_image_any(path)
            im.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
            lbl = labels[idx] if idx < len(labels) and labels[idx] else path.stem
            draw.text((x + 4, y + 4), lbl[:44], fill="#f2f2f2", font=font)
            ox = x + (cell_w - im.width) // 2
            oy = y + header_h + (cell_h - im.height) // 2
            canvas.paste(im, (ox, oy))

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=93, icc_profile=_srgb_icc())
    return str(out)


def _estimate_horizon_tilt(im) -> dict[str, object]:
    """Estimate dominant near-horizontal line tilt via pure-NumPy Radon shear projection.

    Positive angle = right side lower than left (rotate CCW to level).
    Negative angle = left side lower than right (rotate CW to level).
    """
    Image, _, _, _, _ = _require_pil()
    np = _require_numpy()

    work = im.copy()
    if max(work.size) > 960:
        work.thumbnail((960, 960), Image.Resampling.LANCZOS)
    if work.width < 20 or work.height < 20:
        return {"estimated_tilt_deg": 0.0, "direction": "inconclusive", "confidence": 0.0}

    arr = np.asarray(work, dtype=np.float32)
    gray = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]

    # 1D horizontal box blur suppresses foliage/ripple speckles while keeping horizons & shorelines sharp
    k = 11
    cs = np.cumsum(np.pad(gray, ((0, 0), (1, 0)), mode="constant"), axis=1)
    hblur = (cs[:, k:] - cs[:, :-k]) / float(k)

    gy = np.abs(hblur[2:, 1:-1] - hblur[:-2, 1:-1])
    gx = np.abs(hblur[1:-1, 2:] - hblur[1:-1, :-2])
    horiz = np.where(gy > gx * 2.0, gy, 0.0)
    nz = horiz[horiz > 2.0]
    if nz.size < 40:
        return {"estimated_tilt_deg": 0.0, "direction": "inconclusive", "confidence": 0.0}

    thresh = max(float(np.percentile(nz, 85.0)), float(nz.max()) * 0.15)
    ey, ex = np.nonzero(horiz >= thresh)
    if ey.size < 30:
        return {"estimated_tilt_deg": 0.0, "direction": "inconclusive", "confidence": 0.0}

    # Keep the strongest horizontal-edge pixels instead of blind spatial striding
    if ey.size > 20000:
        flat_w = horiz[ey, ex]
        top_idx = np.argpartition(flat_w, -20000)[-20000:]
        ey, ex = ey[top_idx], ex[top_idx]

    ew = horiz[ey, ex].astype(np.float64)
    ey_f = ey.astype(np.float64)
    ex_c = ex.astype(np.float64) - (hblur.shape[1] * 0.5)

    def _score(deg: float) -> float:
        shifted = np.rint(ey_f - ex_c * math.tan(math.radians(deg))).astype(np.int32)
        shifted -= int(shifted.min())
        proj = np.bincount(shifted, weights=ew)
        return float(np.dot(proj, proj))

    coarse_angles = [round(-5.0 + 0.25 * i, 2) for i in range(41)]
    coarse_scores = [_score(a) for a in coarse_angles]
    best_i = int(np.argmax(coarse_scores))
    best_coarse = coarse_angles[best_i]

    fine_angles = [round(best_coarse - 0.35 + 0.05 * i, 2) for i in range(15)]
    fine_scores = [_score(a) for a in fine_angles]
    best_f = int(np.argmax(fine_scores))
    est = float(fine_angles[best_f])
    peak = fine_scores[best_f]
    median = float(np.median(coarse_scores))
    peak_ratio = peak / (median + 1e-9)
    conf = round(min(1.0, max(0.0, (peak_ratio - 1.15) / 1.5)), 3)

    if conf < 0.15:
        return {"estimated_tilt_deg": 0.0, "direction": "inconclusive", "confidence": conf}

    est = round(est, 2)
    if abs(est) < 1e-6:
        est = 0.0
    if abs(est) < 0.08:
        direction = "level"
    elif est > 0:
        direction = f"right_low (rotate CCW {abs(est):.2f} deg)"
    else:
        direction = f"left_low (rotate CW {abs(est):.2f} deg)"
    return {
        "estimated_tilt_deg": est,
        "direction": direction,
        "confidence": conf,
    }


def _build_level_guide(path: Path, out: Path, max_side: int) -> tuple[str, dict[str, object]]:
    Image, _, ImageDraw, _, _ = _require_pil()
    im, _ = _open_image_any(path)
    tilt = _estimate_horizon_tilt(im)

    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    im = im.convert("RGBA")
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(16)

    # Fine horizontal guide lines every 5% + vertical guides every 20%
    for step in range(1, 20):
        frac = step / 20.0
        y = int(round(h * frac))
        if step == 10:
            col, width = (255, 210, 70, 210), 2
        elif step % 2 == 0:
            col, width = (80, 220, 255, 160), 1
        else:
            col, width = (255, 255, 255, 85), 1
        draw.line([(0, y), (w, y)], fill=col, width=width)

    for frac in (0.2, 0.4, 0.5, 0.6, 0.8):
        x = int(round(w * frac))
        col = (255, 210, 70, 150) if frac == 0.5 else (255, 255, 255, 90)
        draw.line([(x, 0), (x, h)], fill=col, width=1)

    line1 = f"LEVEL GUIDE  |  {path.name}"
    line2 = f"est_tilt={tilt['estimated_tilt_deg']:+.2f} deg ({tilt['direction']}, conf={tilt['confidence']})"
    single = f"{line1}  |  {line2}"
    tb = draw.textbbox((0, 0), single, font=font)
    if tb[2] + 24 <= w:
        draw.rectangle((0, 0, tb[2] + 24, tb[3] + 16), fill=(15, 16, 18, 205))
        draw.text((12, 7), single, fill=(255, 224, 120, 255), font=font)
    else:
        tb1 = draw.textbbox((0, 0), line1, font=font)
        tb2 = draw.textbbox((0, 0), line2, font=font)
        bw = min(w, max(tb1[2], tb2[2]) + 24)
        bh = (tb1[3] - tb1[1]) + (tb2[3] - tb2[1]) + 24
        draw.rectangle((0, 0, bw, bh), fill=(15, 16, 18, 205))
        draw.text((12, 7), line1, fill=(255, 224, 120, 255), font=font)
        draw.text((12, (tb1[3] - tb1[1]) + 14), line2, fill=(235, 235, 235, 255), font=font)

    merged = Image.alpha_composite(im, overlay).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out, quality=92, icc_profile=_srgb_icc())
    return str(out), tilt


def _build_coord_grid(path: Path, out: Path, max_side: int) -> str:
    Image, _, ImageDraw, _, _ = _require_pil()
    im, _ = _open_image_any(path)
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    im = im.convert("RGBA")
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(15)

    for step in range(1, 10):
        frac = step / 10.0
        x = int(round(w * frac))
        y = int(round(h * frac))
        line_col = (255, 255, 255, 130) if step != 5 else (255, 210, 90, 190)
        draw.line([(x, 0), (x, h)], fill=line_col, width=1)
        draw.line([(0, y), (w, y)], fill=line_col, width=1)

        lbl = f"{frac:.1f}"
        for tx, ty in ((x + 3, 4), (x + 3, h - 22)):
            draw.rectangle((tx - 2, ty - 1, tx + 28, ty + 18), fill=(0, 0, 0, 165))
            draw.text((tx, ty), lbl, fill=(255, 255, 255, 240), font=font)
        for tx, ty in ((4, y + 3), (w - 32, y + 3)):
            draw.rectangle((tx - 2, ty - 1, tx + 28, ty + 18), fill=(0, 0, 0, 165))
            draw.text((tx, ty), lbl, fill=(255, 255, 255, 240), font=font)

    merged = Image.alpha_composite(im, overlay).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out, quality=92, icc_profile=_srgb_icc())
    return str(out)


def cmd_sheet(args: argparse.Namespace) -> int:
    files = _collect_files([Path(p) for p in args.inputs], IMG_EXTS | RAW_EXTS)
    if not files:
        print("[WARN] No supported image or RAW files found.", file=sys.stderr)
        return 1

    out = Path(args.out)
    default_tiles = {"contact": 560, "compare": 960, "grid": 1400, "level": 1400}
    tile = args.tile if args.tile is not None else default_tiles[args.mode]

    if args.mode == "contact":
        cols = max(1, args.cols if args.cols is not None else 4)
        saved = _build_contact_sheets(files, out, cols, tile, max(1, args.max_per_sheet))
        print(json.dumps({"mode": "contact", "count": len(files), "outputs": saved}, ensure_ascii=False, indent=2))
    elif args.mode == "compare":
        cols = args.cols if args.cols is not None else 0
        cmp_tile = args.tile if args.tile is not None else (640 if cols >= 1 else 960)
        labels = [s.strip() for s in args.labels.split(",")] if args.labels else []
        saved = _build_compare_sheet(files, out, cmp_tile, labels, cols)
        print(json.dumps({"mode": "compare", "count": len(files), "cols": cols, "output": saved}, ensure_ascii=False, indent=2))
    elif args.mode == "grid":
        if len(files) > 1:
            print(f"[WARN] grid mode processes only the first image: {files[0].name}", file=sys.stderr)
        saved = _build_coord_grid(files[0], out, max(tile, 320))
        print(json.dumps({"mode": "grid", "source": files[0].name, "output": saved}, ensure_ascii=False, indent=2))
    elif args.mode == "level":
        if len(files) > 1:
            print(f"[WARN] level mode processes only the first image: {files[0].name}", file=sys.stderr)
        saved, tilt = _build_level_guide(files[0], out, max(tile, 320))
        print(json.dumps({
            "mode": "level",
            "source": files[0].name,
            "output": saved,
            "scope": "near_horizontal_only",
            "note": "Estimates near-horizontal lines only; sloped terrain or perspective shorelines can skew the angle—verify visually against the overlaid guides.",
            **tilt,
        }, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Subcommand 4: deliver (color-managed sRGB, GPS-stripped, size-capped export)
# ---------------------------------------------------------------------------

def _open_for_deliver(path: Path):
    """Open rendered raster image while preserving ICC profile and raw EXIF bytes."""
    Image, _, _, _, _ = _require_pil()
    with Image.open(path) as raw_im:
        raw_im.load()
        icc = raw_im.info.get("icc_profile")
        exif = raw_im.getexif()
        ori = safe_int(exif.get(274)) or 1
        im = _apply_orientation(raw_im.copy(), ori)
    if icc:
        im.info["icc_profile"] = icc
    return im, exif


def _sanitize_exif_bytes(exif, strip_all: bool) -> tuple[bytes | None, bool]:
    if strip_all or not exif:
        return None, True
    try:
        if 34853 in exif:  # GPSInfo (0x8825)
            del exif[34853]
        for tag in TIFF_STRUCTURAL_TAGS:
            if tag in exif:
                del exif[tag]
        if 274 in exif:  # Orientation already baked into pixels
            exif[274] = 1
        if len(exif) == 0:
            return None, True
        return exif.tobytes(), True
    except Exception:
        return None, True


def _encode_image(im, fmt: str, quality: int, srgb_icc: bytes, exif_bytes: bytes | None) -> bytes:
    buf = io.BytesIO()
    if fmt == "jpg":
        kwargs: dict[str, object] = {
            "format": "JPEG",
            "quality": quality,
            "optimize": True,
            "icc_profile": srgb_icc,
        }
        if quality >= 95:
            kwargs["subsampling"] = 0
        if exif_bytes:
            kwargs["exif"] = exif_bytes
        im.save(buf, **kwargs)
    elif fmt == "webp":
        kwargs = {
            "format": "WEBP",
            "quality": quality,
            "method": 6,
            "icc_profile": srgb_icc,
        }
        if exif_bytes:
            kwargs["exif"] = exif_bytes
        im.save(buf, **kwargs)
    else:  # png
        im.save(buf, format="PNG", optimize=True, icc_profile=srgb_icc)
    return buf.getvalue()


def cmd_deliver(args: argparse.Namespace) -> int:
    Image, _, _, _, _ = _require_pil()
    from PIL import ImageFilter

    files = _collect_files([Path(p) for p in args.inputs], IMG_EXTS)
    if not files:
        print("[WARN] No supported rendered image files found (deliver does not accept RAW files).", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    srgb_icc = _srgb_icc()
    max_bytes = int(args.max_mb * 1024 * 1024) if args.max_mb and args.max_mb > 0 else 0
    results = []
    used_stems: set[str] = set()

    for path in files:
        if path.suffix.lower() in RAW_EXTS:
            print(f"[WARN] Refusing RAW input for deliver: {path.name}", file=sys.stderr)
            results.append({
                "source": path.name,
                "status": "refused_raw_input",
                "error": "RAW files cannot be delivered directly; export a developed TIFF/PNG/JPEG master first.",
            })
            continue
        if path.suffix.lower() not in IMG_EXTS:
            print(f"[WARN] Unsupported input format for deliver: {path.name}", file=sys.stderr)
            results.append({
                "source": path.name,
                "status": "unsupported_format",
                "error": f"Unsupported file extension '{path.suffix}'; expected a rendered image.",
            })
            continue
        out_stem = _unique_stem(path, used_stems)
        dst = out_dir / f"{out_stem}{args.suffix}.{args.format}"
        if dst.resolve() == path.resolve():
            results.append({"source": path.name, "output": str(dst), "status": "refused_overwrite_source"})
            continue
        if dst.exists() and not args.overwrite:
            results.append({"source": path.name, "output": str(dst), "status": "skipped"})
            continue

        out_dir.mkdir(parents=True, exist_ok=True)
        im, exif = _open_for_deliver(path)
        im = _convert_to_srgb(im)
        if args.max_size > 0 and max(im.size) > args.max_size:
            im.thumbnail((args.max_size, args.max_size), Image.Resampling.LANCZOS)
        if args.sharpen:
            im = im.filter(ImageFilter.UnsharpMask(radius=0.8, percent=50, threshold=2))

        exif_bytes, gps_stripped = _sanitize_exif_bytes(exif, args.strip_all_exif)
        quality = args.quality
        data = _encode_image(im, args.format, quality, srgb_icc, exif_bytes)

        if max_bytes > 0 and args.format in ("jpg", "webp"):
            while len(data) > max_bytes and quality > 65:
                quality = max(65, quality - 3)
                data = _encode_image(im, args.format, quality, srgb_icc, exif_bytes)

        size_limit_exceeded = bool(max_bytes > 0 and len(data) > max_bytes)
        if size_limit_exceeded:
            print(
                f"[WARN] {path.name} exceeds --max-mb={args.max_mb} even at quality={quality} ({len(data)} bytes).",
                file=sys.stderr,
            )

        dst.write_bytes(data)
        qa: dict[str, object] | None = None
        try:
            np = _require_numpy()
            qa = _exposure_and_cast_stats(np.asarray(im, dtype=np.uint8))
        except SystemExit:
            qa = None
        entry: dict[str, object] = {
            "source": path.name,
            "output": str(dst),
            "size": list(im.size),
            "bytes": len(data),
            "quality": quality if args.format in ("jpg", "webp") else None,
            "subsampling": "4:4:4" if (args.format == "jpg" and quality >= 95) else None,
            "color_space": "sRGB",
            "gps_stripped": gps_stripped,
            "status": "ok",
        }
        if size_limit_exceeded:
            entry["size_limit_exceeded"] = True
        if qa is not None:
            entry["qa"] = qa
        results.append(entry)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if any(r["status"] in ("ok", "skipped") for r in results) else 1


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="photo_kit.py",
        description="Deterministic visual helpers for photo curation, grading, and review.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prev = sub.add_parser("preview", help="Extract embedded camera JPEG previews from RAW files.")
    p_prev.add_argument("inputs", nargs="+", help="RAW file(s) or directory.")
    p_prev.add_argument("--out", required=True, help="Output directory for extracted JPEGs.")
    p_prev.add_argument("--max-size", type=int, default=0, help="Optional longest-edge resize (0 keeps native embedded preview).")
    p_prev.add_argument("--overwrite", action="store_true", help="Overwrite existing preview files.")
    p_prev.set_defaults(func=cmd_preview)

    p_insp = sub.add_parser("inspect", help="Generate 1:1 sharpness, exposure, shadow-cast & Before/After cards.")
    p_insp.add_argument("inputs", nargs="+", help="Image/RAW file(s) or directory.")
    p_insp.add_argument("--out", required=True, help="Output directory for inspection cards.")
    p_insp.add_argument("--crop-size", type=int, default=380, help="Pixel size of each 1:1 crop square (default: 380).")
    p_insp.add_argument("--points", default="auto", help="'auto' or normalized coords like '0.5,0.5;0.3,0.4;0.7,0.6'.")
    p_insp.add_argument("--compare", default="", help="Optional original/before image path for side-by-side 1:1 Before|After crops.")
    p_insp.set_defaults(func=cmd_inspect)

    p_sheet = sub.add_parser("sheet", help="Create contact sheets, comparisons (strip/grid), 10%% crop grids, or near-horizontal level guides.")
    p_sheet.add_argument("inputs", nargs="+", help="Image/RAW file(s) or directory.")
    p_sheet.add_argument("--out", required=True, help="Output JPEG path.")
    p_sheet.add_argument("--mode", choices=["contact", "compare", "grid", "level"], default="contact")
    p_sheet.add_argument("--cols", type=int, default=None, help="Columns (contact default: 4; compare default: 0=strip, e.g. 2 for 2x2 grid).")
    p_sheet.add_argument("--tile", type=int, default=None, help="Tile width/height px (defaults: contact=560, compare=960, grid/level=1400).")
    p_sheet.add_argument("--max-per-sheet", type=int, default=16, help="Max images per contact sheet page (default: 16).")
    p_sheet.add_argument("--labels", default="", help="Comma-separated labels for compare mode.")
    p_sheet.set_defaults(func=cmd_sheet)

    p_del = sub.add_parser("deliver", help="Export color-managed sRGB, GPS-stripped delivery copies from rendered images.")
    p_del.add_argument("inputs", nargs="+", help="Rendered image file(s) or directory (RAW files are refused).")
    p_del.add_argument("--out", required=True, help="Output directory for delivery files.")
    p_del.add_argument("--max-size", type=int, default=2048, help="Longest edge in px (0 keeps original size, default: 2048).")
    p_del.add_argument("--format", choices=["jpg", "png", "webp"], default="jpg", help="Output format (default: jpg).")
    p_del.add_argument("--quality", type=int, default=92, help="Initial JPEG/WebP quality (default: 92).")
    p_del.add_argument("--max-mb", type=float, default=0.0, help="Optional max file size in MB (auto-steps quality down to 65).")
    p_del.add_argument("--strip-all-exif", action="store_true", help="Remove all EXIF metadata (default strips GPS only).")
    p_del.add_argument("--sharpen", action="store_true", help="Apply gentle output sharpening after resize.")
    p_del.add_argument("--suffix", default="", help="Optional filename suffix (e.g. '_web').")
    p_del.add_argument("--overwrite", action="store_true", help="Overwrite existing output files.")
    p_del.set_defaults(func=cmd_deliver)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
