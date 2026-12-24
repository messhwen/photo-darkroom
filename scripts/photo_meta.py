#!/usr/bin/env python3
"""Pure-stdlib metadata, safe collection, and XMP sidecar helper for photo-darkroom.

Zero third-party dependencies required.

Subcommands:
  scan     Extract EXIF metadata, RAW/JPG pairs, burst groups, and scene clusters.
  collect  Safely copy matching files (+ sibling .xmp) without moving/deleting originals.
  xmp      Read or non-destructively merge-write Adobe .xmp sidecars (ratings & CRS).
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Iterable

TIFF_RAW_EXTS = {".nef", ".arw", ".cr2", ".dng", ".orf", ".pef", ".srw", ".iiq"}
OTHER_RAW_EXTS = {".cr3", ".raf", ".rw2"}
RAW_EXTS = TIFF_RAW_EXTS | OTHER_RAW_EXTS
IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
ALL_EXTS = RAW_EXTS | IMG_EXTS

NS = {
    "x": "adobe:ns:meta/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "xmp": "http://ns.adobe.com/xap/1.0/",
    "crs": "http://ns.adobe.com/camera-raw-settings/1.0/",
}
for _prefix, _uri in NS.items():
    ET.register_namespace(_prefix, _uri)

CRS_READ_KEYS = [
    "Version", "ProcessVersion", "HasSettings", "WhiteBalance",
    "Temperature", "Tint", "Exposure2012", "Contrast2012",
    "Highlights2012", "Shadows2012", "Whites2012", "Blacks2012",
    "Texture", "Clarity2012", "Vibrance", "Saturation",
    "HasCrop", "CropLeft", "CropTop", "CropRight", "CropBottom", "CropAngle",
]

TIER_MAP = {
    "S": (5, "Green"),
    "A": (4, "Blue"),
    "B+": (3, "Yellow"),
    "B-": (2, "Purple"),
    "D": (1, "Red"),
}


# ---------------------------------------------------------------------------
# Pure-stdlib TIFF / JPEG EXIF parser
# ---------------------------------------------------------------------------

def _safe_float(val: object) -> float | None:
    if val is None:
        return None
    if isinstance(val, (list, tuple)):
        if not val:
            return None
        val = val[0]
    try:
        out = float(val)
        return out
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _safe_int(val: object) -> int | None:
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


def _clean_str(val: object) -> str | None:
    if val is None:
        return None
    if isinstance(val, (bytes, bytearray)):
        text = bytes(val).split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
    else:
        text = str(val).replace("\x00", "").strip()
    return text or None


def _read_tiff_ifd(data: bytes, offset: int, endian: str) -> dict[int, object]:
    if offset <= 0 or offset + 2 > len(data):
        return {}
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
                    entries[tag] = _clean_str(raw)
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
    return entries


def _parse_tiff_exif(data: bytes) -> dict[str, object]:
    if len(data) < 8 or data[:2] not in (b"II", b"MM"):
        return {}
    endian = "<" if data[:2] == b"II" else ">"
    magic = struct.unpack_from(endian + "H", data, 2)[0]
    if magic != 42:
        return {}
    first_ifd = struct.unpack_from(endian + "I", data, 4)[0]
    ifd0 = _read_tiff_ifd(data, first_ifd, endian)
    exif_ifd: dict[int, object] = {}
    exif_off = _safe_int(ifd0.get(34665))
    if exif_off and exif_off > 0:
        exif_ifd = _read_tiff_ifd(data, exif_off, endian)

    dt_str = _clean_str(exif_ifd.get(36867)) or _clean_str(ifd0.get(306))
    shutter = _safe_float(exif_ifd.get(33434))
    aperture = _safe_float(exif_ifd.get(33437))
    focal = _safe_float(exif_ifd.get(37386))
    focal_35 = _safe_float(exif_ifd.get(41989))
    iso = _safe_int(exif_ifd.get(34855))
    ev_bias = _safe_float(exif_ifd.get(37380))
    orientation = _safe_int(ifd0.get(274)) or 1
    camera = _clean_str(ifd0.get(272))
    lens = _clean_str(exif_ifd.get(42036))

    return {
        "datetime": dt_str,
        "camera": camera,
        "lens": lens,
        "focal_mm": round(focal, 1) if focal is not None else None,
        "focal_35mm": round(focal_35, 1) if focal_35 is not None else None,
        "aperture": round(aperture, 1) if aperture is not None else None,
        "shutter_s": shutter,
        "iso": iso,
        "ev_bias": round(ev_bias, 2) if ev_bias is not None else None,
        "orientation": orientation,
    }


def _extract_jpeg_app1_tiff(path: Path) -> bytes | None:
    try:
        with path.open("rb") as fh:
            if fh.read(2) != b"\xff\xd8":
                return None
            while True:
                marker_start = fh.read(1)
                if not marker_start:
                    return None
                if marker_start != b"\xff":
                    continue
                marker = fh.read(1)
                while marker == b"\xff":
                    marker = fh.read(1)
                if not marker or marker in (b"\xda", b"\xd9"):
                    return None
                if marker in (b"\xd8", b"\x01") or 0xD0 <= marker[0] <= 0xD7:
                    continue
                len_bytes = fh.read(2)
                if len(len_bytes) < 2:
                    return None
                seg_len = struct.unpack(">H", len_bytes)[0]
                if seg_len < 2:
                    return None
                payload_len = seg_len - 2
                if marker == b"\xe1":
                    payload = fh.read(payload_len)
                    if payload.startswith(b"Exif\x00\x00"):
                        return payload[6:]
                else:
                    fh.seek(payload_len, 1)
    except OSError:
        return None
    return None


def _exiftool_fallback(path: Path) -> dict[str, object]:
    exiftool = shutil.which("exiftool")
    if not exiftool:
        return {}
    proc = subprocess.run(
        [
            exiftool, "-j", "-n",
            "-DateTimeOriginal", "-Model", "-LensModel",
            "-FocalLength", "-FocalLengthIn35mmFormat",
            "-FNumber", "-ExposureTime", "-ISO",
            "-ExposureCompensation", "-Orientation",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {}
    try:
        rows = json.loads(proc.stdout)
        if not rows:
            return {}
        row = rows[0]
    except json.JSONDecodeError:
        return {}
    focal = _safe_float(row.get("FocalLength"))
    focal_35 = _safe_float(row.get("FocalLengthIn35mmFormat"))
    aperture = _safe_float(row.get("FNumber"))
    ev_bias = _safe_float(row.get("ExposureCompensation"))
    return {
        "datetime": _clean_str(row.get("DateTimeOriginal")),
        "camera": _clean_str(row.get("Model")),
        "lens": _clean_str(row.get("LensModel")),
        "focal_mm": round(focal, 1) if focal is not None else None,
        "focal_35mm": round(focal_35, 1) if focal_35 is not None else None,
        "aperture": round(aperture, 1) if aperture is not None else None,
        "shutter_s": _safe_float(row.get("ExposureTime")),
        "iso": _safe_int(row.get("ISO")),
        "ev_bias": round(ev_bias, 2) if ev_bias is not None else None,
        "orientation": _safe_int(row.get("Orientation")) or 1,
    }


def _read_metadata(path: Path) -> dict[str, object]:
    ext = path.suffix.lower()
    if ext in TIFF_RAW_EXTS:
        try:
            with path.open("rb") as fh:
                # Read up to 4 MB first; enough for IFD0/ExifIFD on virtually all RAWs
                head = fh.read(4 * 1024 * 1024)
            meta = _parse_tiff_exif(head)
            if not meta.get("datetime") and path.stat().st_size > len(head):
                meta = _parse_tiff_exif(path.read_bytes())
            return meta
        except OSError:
            return {}
    if ext in (".jpg", ".jpeg"):
        tiff_bytes = _extract_jpeg_app1_tiff(path)
        return _parse_tiff_exif(tiff_bytes) if tiff_bytes else {}
    if ext in OTHER_RAW_EXTS:
        return _exiftool_fallback(path)
    return {}


def _format_shutter(shutter_s: float | None) -> str | None:
    if shutter_s is None or shutter_s <= 0:
        return None
    if shutter_s < 0.5:
        return f"1/{round(1.0 / shutter_s)}s"
    return f"{shutter_s:g}s"


def _parse_exif_dt(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(dt_str[:19], fmt)
        except ValueError:
            continue
    return None


def _collect_paths(inputs: Iterable[Path], allowed_exts: set[str], recursive: bool) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()
    for item in inputs:
        if item.is_dir():
            iterator = item.rglob("*") if recursive else item.iterdir()
            for child in sorted(iterator):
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


def _find_sidecar_xmp(path: Path) -> Path | None:
    parent = path.parent
    stem_lower = path.stem.lower()
    exact = path.with_suffix(".xmp")
    if exact.exists():
        return exact
    try:
        for child in parent.iterdir():
            if child.is_file() and child.suffix.lower() == ".xmp" and child.stem.lower() == stem_lower:
                return child
    except OSError:
        return None
    return None


# ---------------------------------------------------------------------------
# Subcommand 1: scan
# ---------------------------------------------------------------------------

def cmd_scan(args: argparse.Namespace) -> int:
    paths = _collect_paths([Path(p) for p in args.inputs], ALL_EXTS, args.recursive)
    if not paths:
        print("[WARN] No supported RAW or image files found.", file=sys.stderr)
        return 1

    records: list[dict[str, object]] = []
    stem_kinds: dict[str, set[str]] = {}
    dt_by_stem: dict[str, datetime] = {}

    for p in paths:
        ext = p.suffix.lower()
        kind = "raw" if ext in RAW_EXTS else "image"
        meta = _read_metadata(p)
        dt_str = meta.get("datetime") if isinstance(meta.get("datetime"), str) else None
        dt_obj = _parse_exif_dt(dt_str)
        focal = _safe_float(meta.get("focal_mm"))
        focal_35 = _safe_float(meta.get("focal_35mm"))
        shutter_s = _safe_float(meta.get("shutter_s"))
        iso = _safe_int(meta.get("iso"))
        ev_bias = _safe_float(meta.get("ev_bias"))

        flags: list[str] = []
        eff_focal = max(focal_35 or focal or 50.0, 30.0)
        if shutter_s is not None and (1.0 / eff_focal) < shutter_s < 1.0:
            flags.append("slow_shutter")
        if iso is not None and iso >= 6400:
            flags.append("high_iso")
        if ev_bias is not None and abs(ev_bias) >= 2.0:
            flags.append("extreme_ev")

        has_xmp = _find_sidecar_xmp(p) is not None
        stem_key = p.stem.lower()
        stem_kinds.setdefault(stem_key, set()).add(kind)
        if dt_obj is not None and stem_key not in dt_by_stem:
            dt_by_stem[stem_key] = dt_obj

        records.append({
            "file": p.name,
            "path": str(p),
            "stem": p.stem,
            "ext": ext,
            "kind": kind,
            "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
            "datetime": dt_str,
            "camera": meta.get("camera"),
            "lens": meta.get("lens"),
            "focal_mm": focal,
            "focal_35mm": focal_35,
            "aperture": meta.get("aperture"),
            "shutter_s": round(shutter_s, 6) if shutter_s is not None else None,
            "shutter_str": _format_shutter(shutter_s),
            "iso": iso,
            "ev_bias": ev_bias,
            "orientation": meta.get("orientation", 1),
            "has_xmp": has_xmp,
            "flags": flags,
        })

    # Pairs & orphans (case-insensitive stem match)
    stem_display: dict[str, str] = {}
    for rec in records:
        stem_display.setdefault(str(rec["stem"]).lower(), str(rec["stem"]))

    pairs = sorted(stem_display[k] for k, kinds in stem_kinds.items() if "raw" in kinds and "image" in kinds)
    orphan_jpegs = sorted(
        stem_display[k] for k, kinds in stem_kinds.items() if "image" in kinds and "raw" not in kinds
    )

    # Burst grouping & scene clustering by unique stem timestamp
    timed = sorted((dt, k) for k, dt in dt_by_stem.items())
    bursts: list[dict[str, object]] = []
    scenes: list[dict[str, object]] = []

    if timed:
        cur_burst: list[tuple[datetime, str]] = [timed[0]]
        cur_scene: list[tuple[datetime, str]] = [timed[0]]
        for item in timed[1:]:
            dt_prev = cur_burst[-1][0]
            gap_s = (item[0] - dt_prev).total_seconds()
            if gap_s <= args.burst_sec:
                cur_burst.append(item)
            else:
                if len(cur_burst) >= 2:
                    bursts.append({
                        "id": f"B{len(bursts) + 1:02d}",
                        "start": cur_burst[0][0].strftime("%Y-%m-%d %H:%M:%S"),
                        "end": cur_burst[-1][0].strftime("%Y-%m-%d %H:%M:%S"),
                        "count": len(cur_burst),
                        "stems": [stem_display[k] for _, k in cur_burst],
                    })
                cur_burst = [item]

            scene_gap_s = (item[0] - cur_scene[-1][0]).total_seconds()
            if scene_gap_s >= args.scene_min * 60.0:
                scenes.append({
                    "id": f"S{len(scenes) + 1:02d}",
                    "start": cur_scene[0][0].strftime("%Y-%m-%d %H:%M:%S"),
                    "end": cur_scene[-1][0].strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(cur_scene),
                    "stems": [stem_display[k] for _, k in cur_scene],
                })
                cur_scene = [item]
            else:
                cur_scene.append(item)

        if len(cur_burst) >= 2:
            bursts.append({
                "id": f"B{len(bursts) + 1:02d}",
                "start": cur_burst[0][0].strftime("%Y-%m-%d %H:%M:%S"),
                "end": cur_burst[-1][0].strftime("%Y-%m-%d %H:%M:%S"),
                "count": len(cur_burst),
                "stems": [stem_display[k] for _, k in cur_burst],
            })
        scenes.append({
            "id": f"S{len(scenes) + 1:02d}",
            "start": cur_scene[0][0].strftime("%Y-%m-%d %H:%M:%S"),
            "end": cur_scene[-1][0].strftime("%Y-%m-%d %H:%M:%S"),
            "count": len(cur_scene),
            "stems": [stem_display[k] for _, k in cur_scene],
        })

    undated = sorted(stem_display[k] for k in stem_kinds if k not in dt_by_stem)
    if undated:
        scenes.append({
            "id": "undated",
            "start": None,
            "end": None,
            "count": len(undated),
            "stems": undated,
        })

    raw_count = sum(1 for r in records if r["kind"] == "raw")
    img_count = sum(1 for r in records if r["kind"] == "image")
    flagged_count = sum(1 for r in records if r["flags"])

    payload = {
        "summary": {
            "total_files": len(records),
            "raw_count": raw_count,
            "image_count": img_count,
            "paired_stems": len(pairs),
            "orphan_jpegs": len(orphan_jpegs),
            "burst_groups": len(bursts),
            "scene_clusters": len(scenes),
            "flagged_count": flagged_count,
        },
        "pairs": pairs,
        "bursts": bursts,
        "scenes": scenes,
        "files": records,
    }

    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8")
        print(json.dumps({"saved": str(out_path), "summary": payload["summary"]}, ensure_ascii=False, indent=2))
    else:
        print(text)
    return 0


# ---------------------------------------------------------------------------
# Subcommand 2: collect
# ---------------------------------------------------------------------------

def _load_target_stems(args: argparse.Namespace) -> list[str]:
    stems: list[str] = []
    seen: set[str] = set()

    def _add(raw_name: str) -> None:
        cleaned = raw_name.strip().strip('"').strip("'")
        if not cleaned or cleaned.startswith("#"):
            return
        stem = Path(cleaned).stem if "." in Path(cleaned).name else cleaned
        key = stem.lower()
        if key not in seen:
            seen.add(key)
            stems.append(stem)

    if args.names:
        for token in args.names:
            for part in token.split(","):
                _add(part)

    if args.from_file:
        fpath = Path(args.from_file)
        if not fpath.is_file():
            sys.exit(f"[ERROR] List file not found: {fpath}")
        raw_text = fpath.read_text(encoding="utf-8-sig")
        if fpath.suffix.lower() == ".json":
            data = json.loads(raw_text)
            items = data if isinstance(data, list) else data.get("files", data.get("stems", []))
            for item in items:
                if isinstance(item, dict):
                    _add(str(item.get("stem") or item.get("file") or item.get("name") or ""))
                else:
                    _add(str(item))
        elif fpath.suffix.lower() == ".csv":
            for row in csv.reader(raw_text.splitlines()):
                if row:
                    _add(row[0])
        else:
            for line in raw_text.splitlines():
                for part in line.split(","):
                    _add(part)

    if args.from_dir:
        dpath = Path(args.from_dir)
        if not dpath.is_dir():
            sys.exit(f"[ERROR] Reference directory not found: {dpath}")
        for child in sorted(dpath.iterdir()):
            if child.is_file() and child.suffix.lower() in ALL_EXTS:
                _add(child.stem)

    return stems


def cmd_collect(args: argparse.Namespace) -> int:
    src = Path(args.src)
    out = Path(args.out)
    if not src.is_dir():
        sys.exit(f"[ERROR] Source directory not found: {src}")
    if out.resolve() == src.resolve():
        sys.exit("[ERROR] Refusing to collect into the source directory itself.")

    target_stems = _load_target_stems(args)
    if not target_stems:
        sys.exit("[ERROR] No target names supplied (use --names, --from-file, or --from-dir).")

    # Index source directory by lowercase stem
    index: dict[str, list[Path]] = {}
    xmp_index: dict[str, Path] = {}
    iterator = src.rglob("*") if args.recursive else src.iterdir()
    for child in sorted(iterator):
        if not child.is_file():
            continue
        ext = child.suffix.lower()
        key = child.stem.lower()
        if ext in ALL_EXTS:
            index.setdefault(key, []).append(child)
        elif ext == ".xmp":
            xmp_index.setdefault(key, child)

    if not args.dry_run:
        out.mkdir(parents=True, exist_ok=True)

    matched_stems: list[str] = []
    copied: list[str] = []
    sidecars_copied: list[str] = []
    skipped: list[str] = []
    missing: list[str] = []

    for stem in target_stems:
        key = stem.lower()
        candidates = index.get(key)
        if not candidates:
            missing.append(stem)
            continue
        matched_stems.append(stem)
        if args.prefer_raw:
            raws = [p for p in candidates if p.suffix.lower() in RAW_EXTS]
            chosen = raws if raws else candidates
        else:
            chosen = candidates

        for src_file in chosen:
            dst_file = out / src_file.name
            if dst_file.exists() and not args.overwrite:
                skipped.append(src_file.name)
            else:
                if not args.dry_run:
                    shutil.copy2(src_file, dst_file)
                copied.append(src_file.name)

        if not args.no_xmp and key in xmp_index:
            xmp_src = xmp_index[key]
            xmp_dst = out / xmp_src.name
            if xmp_dst.exists() and not args.overwrite:
                skipped.append(xmp_src.name)
            else:
                if not args.dry_run:
                    shutil.copy2(xmp_src, xmp_dst)
                sidecars_copied.append(xmp_src.name)

    print(json.dumps({
        "dry_run": args.dry_run,
        "matched_stems": matched_stems,
        "copied": copied,
        "sidecars_copied": sidecars_copied,
        "skipped": skipped,
        "missing": missing,
    }, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Subcommand 3: xmp (read / write)
# ---------------------------------------------------------------------------

def _resolve_xmp_path(target: Path) -> Path:
    if target.suffix.lower() == ".xmp":
        return target
    existing = _find_sidecar_xmp(target)
    return existing if existing is not None else target.with_suffix(".xmp")


def _qname(prefixed: str) -> str:
    if ":" not in prefixed:
        raise ValueError(f"Expected 'prefix:Key' attribute name, got: {prefixed}")
    prefix, local = prefixed.split(":", 1)
    if prefix not in NS:
        raise ValueError(f"Unsupported namespace prefix '{prefix}'. Allowed: {', '.join(NS)}")
    return f"{{{NS[prefix]}}}{local}"


def _read_single_xmp(xmp_path: Path) -> dict[str, object]:
    if not xmp_path.exists():
        return {"xmp_path": str(xmp_path), "exists": False, "rating": None, "label": None, "crs": {}}
    tree = ET.parse(xmp_path)
    root = tree.getroot()
    desc = root.find(f".//{{{NS['rdf']}}}Description")
    if desc is None:
        return {"xmp_path": str(xmp_path), "exists": True, "rating": None, "label": None, "crs": {}}

    rating_val = desc.attrib.get(f"{{{NS['xmp']}}}Rating")
    rating = int(rating_val) if rating_val and rating_val.lstrip("-").isdigit() else rating_val
    label = desc.attrib.get(f"{{{NS['xmp']}}}Label")
    crs_data: dict[str, str] = {}
    for k in CRS_READ_KEYS:
        attr_val = desc.attrib.get(f"{{{NS['crs']}}}{k}")
        if attr_val is not None:
            crs_data[k] = attr_val

    return {
        "xmp_path": str(xmp_path),
        "exists": True,
        "rating": rating,
        "label": label,
        "crs": crs_data,
    }


def cmd_xmp_read(args: argparse.Namespace) -> int:
    targets: list[Path] = []
    for raw in args.targets:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if child.is_file() and child.suffix.lower() == ".xmp":
                    targets.append(child)
        else:
            targets.append(_resolve_xmp_path(p))

    if not targets:
        print("[WARN] No XMP targets found.", file=sys.stderr)
        return 1

    results = []
    for xp in targets:
        try:
            results.append(_read_single_xmp(xp))
        except ET.ParseError as exc:
            results.append({"xmp_path": str(xp), "exists": True, "error": f"XML parse error: {exc}"})
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def _collect_xmp_updates(args: argparse.Namespace) -> tuple[dict[str, str], bool]:
    updates: dict[str, str] = {}
    has_crs = False

    if args.tier:
        t_rating, t_label = TIER_MAP[args.tier]
        updates[f"{{{NS['xmp']}}}Rating"] = str(t_rating)
        updates[f"{{{NS['xmp']}}}Label"] = t_label

    if args.rating is not None:
        if not (0 <= args.rating <= 5):
            sys.exit("[ERROR] --rating must be between 0 and 5.")
        updates[f"{{{NS['xmp']}}}Rating"] = str(args.rating)

    if args.label is not None:
        updates[f"{{{NS['xmp']}}}Label"] = args.label

    crs_numeric_flags = [
        ("exposure", "Exposure2012", "{:+.2f}"),
        ("contrast", "Contrast2012", "{:+d}"),
        ("highlights", "Highlights2012", "{:+d}"),
        ("shadows", "Shadows2012", "{:+d}"),
        ("whites", "Whites2012", "{:+d}"),
        ("blacks", "Blacks2012", "{:+d}"),
        ("temp", "Temperature", "{:d}"),
        ("tint", "Tint", "{:+d}"),
        ("vibrance", "Vibrance", "{:+d}"),
        ("saturation", "Saturation", "{:+d}"),
        ("clarity", "Clarity2012", "{:+d}"),
        ("texture", "Texture", "{:+d}"),
        ("angle", "CropAngle", "{:.4f}"),
    ]
    for arg_name, crs_key, fmt in crs_numeric_flags:
        val = getattr(args, arg_name)
        if val is not None:
            updates[f"{{{NS['crs']}}}{crs_key}"] = fmt.format(val)
            has_crs = True

    if args.wb is not None:
        updates[f"{{{NS['crs']}}}WhiteBalance"] = args.wb
        has_crs = True

    if args.crop is not None:
        parts = [p.strip() for p in args.crop.split(",")]
        if len(parts) != 4:
            sys.exit("[ERROR] --crop must be 'left,top,right,bottom' in 0.0-1.0.")
        left, top, right, bottom = [float(p) for p in parts]
        if not (0.0 <= left < right <= 1.0 and 0.0 <= top < bottom <= 1.0):
            sys.exit("[ERROR] --crop bounds must satisfy 0 <= left < right <= 1 and 0 <= top < bottom <= 1.")
        updates[f"{{{NS['crs']}}}CropLeft"] = f"{left:.6f}"
        updates[f"{{{NS['crs']}}}CropTop"] = f"{top:.6f}"
        updates[f"{{{NS['crs']}}}CropRight"] = f"{right:.6f}"
        updates[f"{{{NS['crs']}}}CropBottom"] = f"{bottom:.6f}"
        updates[f"{{{NS['crs']}}}HasCrop"] = "True"
        updates[f"{{{NS['crs']}}}CropConstrainToWarp"] = "0"
        has_crs = True

    if args.set:
        for item in args.set:
            if "=" not in item:
                sys.exit(f"[ERROR] Invalid --set entry (expected 'prefix:Key=Value'): {item}")
            key, val = item.split("=", 1)
            qn = _qname(key.strip())
            updates[qn] = val
            if qn.startswith(f"{{{NS['crs']}}}"):
                has_crs = True

    return updates, has_crs


def _create_empty_xmp() -> tuple[ET.ElementTree, ET.Element]:
    xmpmeta = ET.Element(f"{{{NS['x']}}}xmpmeta", {f"{{{NS['x']}}}xmptk": "Adobe XMP Core"})
    rdf = ET.SubElement(xmpmeta, f"{{{NS['rdf']}}}RDF")
    desc = ET.SubElement(rdf, f"{{{NS['rdf']}}}Description", {f"{{{NS['rdf']}}}about": ""})
    return ET.ElementTree(xmpmeta), desc


def _version_tuple(ver: str | None) -> tuple[int, ...]:
    if not ver:
        return (0,)
    out = []
    for part in ver.split("."):
        try:
            out.append(int(part))
        except ValueError:
            break
    return tuple(out) if out else (0,)


def cmd_xmp_write(args: argparse.Namespace) -> int:
    updates, has_crs = _collect_xmp_updates(args)
    if not updates:
        sys.exit("[ERROR] No XMP fields supplied to write.")

    results = []
    for raw in args.targets:
        target = Path(raw)
        xmp_path = _resolve_xmp_path(target)
        existed = xmp_path.exists()

        if existed:
            tree = ET.parse(xmp_path)
            root = tree.getroot()
            desc = root.find(f".//{{{NS['rdf']}}}Description")
            if desc is None:
                rdf = root.find(f".//{{{NS['rdf']}}}RDF")
                if rdf is None:
                    rdf = ET.SubElement(root, f"{{{NS['rdf']}}}RDF")
                desc = ET.SubElement(rdf, f"{{{NS['rdf']}}}Description", {f"{{{NS['rdf']}}}about": ""})
        else:
            tree, desc = _create_empty_xmp()

        applied: dict[str, str] = {}
        for attr, val in updates.items():
            desc.set(attr, val)
            short = attr
            for pref, uri in NS.items():
                if attr.startswith(f"{{{uri}}}"):
                    short = f"{pref}:{attr[len(uri) + 2:]}"
                    break
            applied[short] = val

        if has_crs:
            ver_attr = f"{{{NS['crs']}}}Version"
            if _version_tuple(desc.attrib.get(ver_attr)) < (15, 0):
                desc.set(ver_attr, "15.0")
                applied["crs:Version"] = "15.0"
            pv_attr = f"{{{NS['crs']}}}ProcessVersion"
            if pv_attr not in desc.attrib:
                desc.set(pv_attr, "11.0")
                applied["crs:ProcessVersion"] = "11.0"
            hs_attr = f"{{{NS['crs']}}}HasSettings"
            desc.set(hs_attr, "True")
            applied["crs:HasSettings"] = "True"

        if not args.dry_run:
            ET.indent(tree, space=" ")
            xml_body = ET.tostring(tree.getroot(), encoding="unicode", xml_declaration=False)
            payload = (
                '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
                + xml_body
                + '\n<?xpacket end="w"?>\n'
            )
            xmp_path.parent.mkdir(parents=True, exist_ok=True)
            xmp_path.write_text(payload, encoding="utf-8", newline="\n")

        results.append({
            "xmp_path": str(xmp_path),
            "mode": "merged" if existed else "created",
            "dry_run": args.dry_run,
            "applied": applied,
        })

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="photo_meta.py",
        description="Pure-stdlib metadata scan, safe RAW+XMP collection, and XMP sidecar helper.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # scan
    p_scan = sub.add_parser("scan", help="Scan EXIF metadata, pairs, bursts, and scene clusters.")
    p_scan.add_argument("inputs", nargs="+", help="File(s) or directory paths to scan.")
    p_scan.add_argument("--recursive", action="store_true", help="Scan subdirectories recursively.")
    p_scan.add_argument("--burst-sec", type=float, default=3.0, help="Max gap in seconds for burst grouping (default: 3.0).")
    p_scan.add_argument("--scene-min", type=float, default=15.0, help="Min gap in minutes to split scenes (default: 15.0).")
    p_scan.add_argument("--out", default="", help="Optional path to save full JSON output.")
    p_scan.set_defaults(func=cmd_scan)

    # collect
    p_col = sub.add_parser("collect", help="Safely copy matching RAW/image files (+ .xmp) without altering originals.")
    p_col.add_argument("--src", required=True, help="Source directory containing originals.")
    p_col.add_argument("--out", required=True, help="Destination directory for copied keepers.")
    p_col.add_argument("--names", nargs="*", default=[], help="Filenames or stems (space or comma separated).")
    p_col.add_argument("--from-file", default="", help="Text, CSV, or JSON file listing target names/stems.")
    p_col.add_argument("--from-dir", default="", help="Directory whose file stems should be collected from --src.")
    p_col.add_argument("--prefer-raw", action="store_true", help="If both RAW and image exist for a stem, copy RAW only.")
    p_col.add_argument("--no-xmp", action="store_true", help="Do not copy sibling .xmp sidecars.")
    p_col.add_argument("--overwrite", action="store_true", help="Overwrite existing files in --out.")
    p_col.add_argument("--dry-run", action="store_true", help="Preview actions without copying files.")
    p_col.add_argument("--recursive", action="store_true", help="Search --src recursively.")
    p_col.set_defaults(func=cmd_collect)

    # xmp
    p_xmp = sub.add_parser("xmp", help="Read or merge-write Adobe .xmp sidecar files.")
    xmp_sub = p_xmp.add_subparsers(dest="xmp_cmd", required=True)

    p_xr = xmp_sub.add_parser("read", help="Read rating, label, and key CRS fields from .xmp sidecars.")
    p_xr.add_argument("targets", nargs="+", help="XMP files, RAW/image paths, or directories.")
    p_xr.set_defaults(func=cmd_xmp_read)

    p_xw = xmp_sub.add_parser("write", help="Safely merge ratings, labels, or CRS edits into .xmp sidecars.")
    p_xw.add_argument("targets", nargs="+", help="RAW/image paths or .xmp paths to update.")
    p_xw.add_argument("--tier", choices=list(TIER_MAP.keys()), default=None, help="Map curation tier to rating+label.")
    p_xw.add_argument("--rating", type=int, default=None, help="Star rating (0-5). Overrides --tier.")
    p_xw.add_argument("--label", default=None, help="Color label string (e.g. Green, Blue). Overrides --tier.")
    p_xw.add_argument("--exposure", type=float, default=None)
    p_xw.add_argument("--contrast", type=int, default=None)
    p_xw.add_argument("--highlights", type=int, default=None)
    p_xw.add_argument("--shadows", type=int, default=None)
    p_xw.add_argument("--whites", type=int, default=None)
    p_xw.add_argument("--blacks", type=int, default=None)
    p_xw.add_argument("--temp", type=int, default=None)
    p_xw.add_argument("--tint", type=int, default=None)
    p_xw.add_argument("--wb", default=None, help="crs:WhiteBalance value (e.g. 'Custom', 'As Shot').")
    p_xw.add_argument("--vibrance", type=int, default=None)
    p_xw.add_argument("--saturation", type=int, default=None)
    p_xw.add_argument("--clarity", type=int, default=None)
    p_xw.add_argument("--texture", type=int, default=None)
    p_xw.add_argument("--crop", default=None, help="Normalized 'left,top,right,bottom' (0.0-1.0).")
    p_xw.add_argument("--angle", type=float, default=None, help="Crop straightening angle in degrees.")
    p_xw.add_argument("--set", action="append", default=[], help="Extra attribute 'prefix:Key=Value' (repeatable).")
    p_xw.add_argument("--dry-run", action="store_true", help="Preview XML edits without writing files.")
    p_xw.set_defaults(func=cmd_xmp_write)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
