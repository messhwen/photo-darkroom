#!/usr/bin/env python3
"""Cross-platform deterministic visual helper for the photo-darkroom skill.

Subcommands:
  preview  Extract embedded camera JPEG previews from RAW files (stdlib-first).
  inspect  Build 1:1 sharpness & exposure verification cards with JSON metrics.
  sheet    Build numbered contact sheets, Before/After strips, or 10% crop grids.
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

RAW_EXTS = {
    ".nef", ".arw", ".cr2", ".cr3", ".raf", ".dng",
    ".orf", ".rw2", ".pef", ".srw", ".iiq",
}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


# ---------------------------------------------------------------------------
# RAW embedded JPEG extraction (pure stdlib primary, exiftool optional)
# ---------------------------------------------------------------------------

def _read_tiff_ifd(data: bytes, offset: int, endian: str) -> tuple[dict[int, object], int]:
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
        if total > 0:
            if total <= 4:
                val_pos = pos + 8
            else:
                val_pos = struct.unpack_from(endian + "I", data, pos + 8)[0]
            if 0 <= val_pos and val_pos + total <= len(data):
                raw = data[val_pos:val_pos + total]
                if kind == 3:
                    vals = struct.unpack(endian + f"{num}H", raw)
                    entries[tag] = vals[0] if num == 1 else list(vals)
                elif kind == 4:
                    vals = struct.unpack(endian + f"{num}I", raw)
                    entries[tag] = vals[0] if num == 1 else list(vals)
                elif kind == 5 and num == 1:
                    n, d = struct.unpack(endian + "II", raw)
                    entries[tag] = (n / d) if d else 0.0
                else:
                    entries[tag] = raw
        pos += 12
    next_ifd = struct.unpack_from(endian + "I", data, pos)[0] if pos + 4 <= len(data) else 0
    return entries, next_ifd


def _extract_tiff_largest_jpeg(data: bytes) -> tuple[bytes | None, int, dict[int, object]]:
    """Parse TIFF IFDs & SubIFDs to locate the largest embedded JPEG preview."""
    if len(data) < 8 or data[:2] not in (b"II", b"MM"):
        return None, 1, {}
    endian = "<" if data[:2] == b"II" else ">"
    magic = struct.unpack_from(endian + "H", data, 2)[0]
    if magic != 42:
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
        tags, next_ifd = _read_tiff_ifd(data, off, endian)
        if off == first_ifd:
            if isinstance(tags.get(274), int):
                orientation = int(tags[274])
            exif_off = tags.get(34665)
            if isinstance(exif_off, int) and exif_off > 0:
                exif_tags, _ = _read_tiff_ifd(data, exif_off, endian)

        start = tags.get(513)
        length = tags.get(514)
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


def _open_image_any(path: Path):
    """Open either a standard raster image or a camera RAW (via embedded preview)."""
    Image, _, _, _, _ = _require_pil()
    if path.suffix.lower() in RAW_EXTS:
        jpeg, ori, raw_exif = extract_raw_preview_bytes(path)
        im = Image.open(io.BytesIO(jpeg))
        im.load()
        exif = raw_exif or im.getexif()
        im = _apply_orientation(im, ori).convert("RGB")
        return im, exif
    im = Image.open(path)
    im.load()
    exif = im.getexif()
    im = _apply_orientation(im, 1).convert("RGB")
    return im, exif


def _load_font(size: int):
    _, _, _, ImageFont, _ = _require_pil()
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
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
    for item in inputs:
        if item.is_dir():
            for child in sorted(item.iterdir()):
                if child.is_file() and child.suffix.lower() in allowed_exts:
                    found.append(child)
        elif item.is_file():
            found.append(item)
        else:
            print(f"[WARN] Path not found: {item}", file=sys.stderr)
    return found


def _format_exif_brief(exif) -> str:
    if not exif:
        return ""
    ifd = exif if isinstance(exif, dict) else (exif.get_ifd(0x8769) if hasattr(exif, "get_ifd") else {})
    parts: list[str] = []
    fl = ifd.get(37386)  # FocalLength
    if fl:
        parts.append(f"{float(fl):.0f}mm")
    fn = ifd.get(33437)  # FNumber
    if fn:
        parts.append(f"f/{float(fn):.1f}")
    et = ifd.get(33434)  # ExposureTime
    if et:
        v = float(et)
        parts.append(f"1/{round(1/v)}s" if 0 < v < 0.5 else f"{v:g}s")
    iso = ifd.get(34855)  # ISOSpeedRatings
    if iso:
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

    for raw_path in files:
        dst = out_dir / f"{raw_path.stem}.jpg"
        if dst.exists() and not args.overwrite:
            results.append({"source": raw_path.name, "output": str(dst), "status": "skipped"})
            continue
        try:
            jpeg, ori, _ = extract_raw_preview_bytes(raw_path)
            if args.max_size > 0 or ori != 1:
                try:
                    Image, _, _, _, _ = _require_pil()
                    im = Image.open(io.BytesIO(jpeg))
                    im = _apply_orientation(im, ori).convert("RGB")
                    if args.max_size > 0:
                        im.thumbnail((args.max_size, args.max_size), Image.Resampling.LANCZOS)
                    im.save(dst, quality=92, icc_profile=_srgb_icc())
                    size_wh = list(im.size)
                except SystemExit:
                    dst.write_bytes(jpeg)
                    size_wh = None
            else:
                dst.write_bytes(jpeg)
                size_wh = None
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


def _parse_points(spec: str) -> list[tuple[float, float]]:
    pts = []
    for token in spec.split(";"):
        token = token.strip()
        if not token:
            continue
        xs, ys = token.split(",")
        pts.append((max(0.0, min(1.0, float(xs))), max(0.0, min(1.0, float(ys)))))
    return pts[:3]


def cmd_inspect(args: argparse.Namespace) -> int:
    Image, _, ImageDraw, _, _ = _require_pil()
    np = _require_numpy()

    files = _collect_files([Path(p) for p in args.inputs], IMG_EXTS | RAW_EXTS)
    if not files:
        print("[WARN] No supported image or RAW files found.", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    crop_sz = args.crop_size
    colors = ["#ff5c5c", "#4cc9f0", "#ffd166"]
    font_md = _load_font(18)
    font_sm = _load_font(15)
    summary = []

    for path in files:
        im, exif = _open_image_any(path)
        w, h = im.size
        arr = np.asarray(im, dtype=np.uint8)
        # Fast exposure stats on strided view for huge files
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

        pts = _pick_auto_points(arr) if args.points == "auto" else _parse_points(args.points)
        crops = []
        boxes = []
        sharpness = []

        for cx, cy in pts:
            half = crop_sz // 2
            x0 = max(0, min(w - crop_sz, int(cx * w) - half)) if w > crop_sz else 0
            y0 = max(0, min(h - crop_sz, int(cy * h) - half)) if h > crop_sz else 0
            x1 = min(w, x0 + crop_sz)
            y1 = min(h, y0 + crop_sz)
            sub = im.crop((x0, y0, x1, y1))
            sub_arr = np.asarray(sub, dtype=np.float32)
            sub_gray = sub_arr @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
            lap_v = round(_laplacian_var(sub_gray), 1)
            crops.append(sub)
            boxes.append((x0, y0, x1, y1))
            sharpness.append(lap_v)

        # Compose inspection card: left overview + right stacked 1:1 crops
        pad = 16
        header_h = 46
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

        card_w = pad * 3 + ov_w + crop_sz
        card_h = header_h + pad * 2 + max(ov_h, panel_h)
        card = Image.new("RGB", (card_w, card_h), "#1b1c1e")
        draw = ImageDraw.Draw(card)

        exif_str = _format_exif_brief(exif)
        title = (
            f"{path.name}  ({w}x{h})"
            + (f"  |  {exif_str}" if exif_str else "")
            + f"  |  p0.5={p05}  p50={p50}  p99.5={p995}  |  HI={hi_pct}%  LO={lo_pct}%"
        )
        draw.text((pad, 13), title, fill="#f0f0f0", font=font_md)

        ov_y = header_h + pad + (max(ov_h, panel_h) - ov_h) // 2
        card.paste(overview, (pad, ov_y))

        right_x = pad * 2 + ov_w
        for idx, (crop_im, lap_v) in enumerate(zip(crops, sharpness)):
            cy_top = header_h + pad + idx * (crop_sz + pad)
            card.paste(crop_im, (right_x, cy_top))
            col = colors[idx % len(colors)]
            draw.rectangle(
                (right_x, cy_top, right_x + crop_im.width - 1, cy_top + crop_im.height - 1),
                outline=col,
                width=3,
            )
            tag = f" #{idx + 1}  1:1  L={lap_v} "
            draw.rectangle((right_x + 3, cy_top + 3, right_x + 175, cy_top + 27), fill="#111111")
            draw.text((right_x + 8, cy_top + 6), tag, fill=col, font=font_sm)

        out_path = out_dir / f"{path.stem}_inspect.jpg"
        card.save(out_path, quality=92, icc_profile=_srgb_icc())
        summary.append({
            "file": path.name,
            "size": [w, h],
            "exif": exif_str,
            "p0.5": p05,
            "p50": p50,
            "p99.5": p995,
            "hi_pct": hi_pct,
            "lo_pct": lo_pct,
            "sharpness_L": sharpness,
            "points": pts,
            "card": str(out_path),
        })

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Subcommand 3: sheet (contact / compare / grid)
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


def _build_compare_strip(files: list[Path], out: Path, target_h: int, labels: list[str]) -> str:
    Image, _, ImageDraw, _, _ = _require_pil()
    font = _load_font(20)
    pad = 14
    header_h = 36
    resized = []
    for path in files:
        im, _ = _open_image_any(path)
        scale = target_h / im.height
        new_w = max(1, int(round(im.width * scale)))
        resized.append(im.resize((new_w, target_h), Image.Resampling.LANCZOS))

    total_w = pad + sum(im.width + pad for im in resized)
    total_h = header_h + target_h + pad * 2
    canvas = Image.new("RGB", (total_w, total_h), "#1b1c1e")
    draw = ImageDraw.Draw(canvas)

    cur_x = pad
    for idx, (im, path) in enumerate(zip(resized, files)):
        lbl = labels[idx] if idx < len(labels) and labels[idx] else path.stem
        draw.text((cur_x + 4, 8), lbl, fill="#f2f2f2", font=font)
        canvas.paste(im, (cur_x, header_h + pad))
        cur_x += im.width + pad

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=93, icc_profile=_srgb_icc())
    return str(out)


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
    if args.mode == "contact":
        saved = _build_contact_sheets(files, out, args.cols, args.tile, args.max_per_sheet)
        print(json.dumps({"mode": "contact", "count": len(files), "outputs": saved}, ensure_ascii=False, indent=2))
    elif args.mode == "compare":
        labels = [s.strip() for s in args.labels.split(",")] if args.labels else []
        saved = _build_compare_strip(files, out, args.tile, labels)
        print(json.dumps({"mode": "compare", "count": len(files), "output": saved}, ensure_ascii=False, indent=2))
    elif args.mode == "grid":
        saved = _build_coord_grid(files[0], out, max(args.tile, 1200))
        print(json.dumps({"mode": "grid", "source": files[0].name, "output": saved}, ensure_ascii=False, indent=2))
    return 0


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

    p_insp = sub.add_parser("inspect", help="Generate 1:1 sharpness & exposure verification cards.")
    p_insp.add_argument("inputs", nargs="+", help="Image/RAW file(s) or directory.")
    p_insp.add_argument("--out", required=True, help="Output directory for inspection cards.")
    p_insp.add_argument("--crop-size", type=int, default=380, help="Pixel size of each 1:1 crop square (default: 380).")
    p_insp.add_argument("--points", default="auto", help="'auto' or normalized coords like '0.5,0.5;0.3,0.4;0.7,0.6'.")
    p_insp.set_defaults(func=cmd_inspect)

    p_sheet = sub.add_parser("sheet", help="Create contact sheets, side-by-side comparisons, or 10%% crop grids.")
    p_sheet.add_argument("inputs", nargs="+", help="Image/RAW file(s) or directory.")
    p_sheet.add_argument("--out", required=True, help="Output JPEG path.")
    p_sheet.add_argument("--mode", choices=["contact", "compare", "grid"], default="contact")
    p_sheet.add_argument("--cols", type=int, default=4, help="Columns for contact mode (default: 4).")
    p_sheet.add_argument("--tile", type=int, default=560, help="Tile width (contact) or strip height (compare) in px.")
    p_sheet.add_argument("--max-per-sheet", type=int, default=16, help="Max images per contact sheet page (default: 16).")
    p_sheet.add_argument("--labels", default="", help="Comma-separated labels for compare mode.")
    p_sheet.set_defaults(func=cmd_sheet)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
