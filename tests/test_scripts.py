#!/usr/bin/env python3
"""End-to-end CLI regression suite for photo_meta.py and photo_kit.py."""

from __future__ import annotations

import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
META_SCRIPT = REPO_ROOT / "scripts" / "photo_meta.py"
KIT_SCRIPT = REPO_ROOT / "scripts" / "photo_kit.py"

try:
    from PIL import Image, ImageDraw
    import numpy as np  # noqa: F401
    HAS_PIL_NUMPY = True
except ImportError:
    HAS_PIL_NUMPY = False


def _run_cli(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _make_jpeg_bytes(width: int = 240, height: int = 160, tilted_deg: float = 0.0, black_tl: bool = False) -> bytes:
    """Create a valid >4KB JPEG payload (uses Pillow if available, else minimal padded JPEG)."""
    if HAS_PIL_NUMPY:
        im = Image.new("RGB", (width, height), (180, 200, 220))
        draw = ImageDraw.Draw(im)
        # Draw crisp horizon line across the middle
        mid_y = height // 2
        if abs(tilted_deg) > 1e-6:
            import math
            dy = math.tan(math.radians(tilted_deg)) * (width / 2.0)
            poly = [
                (0, int(round(mid_y - dy))),
                (width, int(round(mid_y + dy))),
                (width, height),
                (0, height),
            ]
            draw.polygon(poly, fill=(40, 55, 45))
        else:
            draw.rectangle((0, mid_y, width, height), fill=(40, 55, 45))
        # Add fine high-contrast detail lines so 1:1 sharpness is non-zero
        for x in range(20, width - 20, 12):
            draw.line([(x, mid_y - 20), (x, mid_y + 20)], fill=(230, 230, 230), width=1)
        if black_tl:
            draw.rectangle((0, 0, 32, 32), fill=(0, 0, 0))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=98, subsampling=0)
        raw = buf.getvalue()
        if len(raw) <= 4500:
            # Pad JPEG COM segment safely before EOI so synthetic preview exceeds 4096 bytes
            pad = b"\xff\xfe" + struct.pack(">H", 4500) + (b"P" * 4498)
            raw = raw[:-2] + pad + raw[-2:]
        return raw
    # Minimal stdlib-only valid SOI..COM..EOI payload >4KB for preview extraction test
    pad = b"\xff\xfe" + struct.pack(">H", 5000) + (b"A" * 4998)
    return b"\xff\xd8" + pad + b"\xff\xd9"


def _build_synthetic_tiff_raw(
    jpeg_bytes: bytes,
    dt_str: str = "2026:05:01 10:00:00",
    iso: int = 200,
    shutter_num: int = 1,
    shutter_den: int = 250,
    focal_mm: int = 50,
    fnum_x10: int = 28,
    ev_num: int = 0,
    ev_den: int = 10,
    orientation: int = 1,
    camera: str = "Nikon Z8",
    magic: int = 42,
    use_cr2_strip: bool = False,
) -> bytes:
    """Build a valid little-endian TIFF container mimicking a camera RAW (.NEF/.ORF/.CR2)."""
    endian = "<"
    out = bytearray()
    out += b"II" + struct.pack(endian + "HI", magic, 8)

    # Reserve space for IFD0 (5 or 6 entries)
    ifd0_count = 6 if use_cr2_strip else 5
    ifd0_size = 2 + ifd0_count * 12 + 4
    exif_ifd_offset = 8 + ifd0_size

    # ExifIFD (6 entries: ExposureTime, FNumber, ISO, DateTimeOriginal, EVBias, FocalLength)
    exif_count = 6
    exif_size = 2 + exif_count * 12 + 4
    data_offset = exif_ifd_offset + exif_size

    blobs = bytearray()

    def _alloc(b: bytes) -> int:
        off = data_offset + len(blobs)
        blobs.extend(b)
        if len(blobs) % 2:
            blobs.append(0)
        return off

    cam_b = camera.encode("ascii") + b"\x00"
    cam_off = _alloc(cam_b)
    dt_b = dt_str.encode("ascii") + b"\x00"
    dt_off = _alloc(dt_b)
    shutter_off = _alloc(struct.pack(endian + "II", shutter_num, shutter_den))
    fnum_off = _alloc(struct.pack(endian + "II", fnum_x10, 10))
    ev_off = _alloc(struct.pack(endian + "ii", ev_num, ev_den))
    focal_off = _alloc(struct.pack(endian + "II", focal_mm, 1))
    jpeg_off = _alloc(jpeg_bytes)

    def _entry(tag: int, kind: int, num: int, val_or_off: int) -> bytes:
        if kind == 3 and num == 1:
            return struct.pack(endian + "HHIHH", tag, kind, num, val_or_off, 0)
        return struct.pack(endian + "HHII", tag, kind, num, val_or_off)

    ifd0 = bytearray(struct.pack(endian + "H", ifd0_count))
    if use_cr2_strip:
        ifd0 += _entry(259, 3, 1, 6)  # JPEG compression
    ifd0 += _entry(272, 2, len(cam_b), cam_off)
    ifd0 += _entry(274, 3, 1, orientation)
    if use_cr2_strip:
        ifd0 += _entry(273, 4, 1, jpeg_off)
        ifd0 += _entry(279, 4, 1, len(jpeg_bytes))
    else:
        ifd0 += _entry(513, 4, 1, jpeg_off)
        ifd0 += _entry(514, 4, 1, len(jpeg_bytes))
    ifd0 += _entry(34665, 4, 1, exif_ifd_offset)
    ifd0 += struct.pack(endian + "I", 0)

    exif_ifd = bytearray(struct.pack(endian + "H", exif_count))
    exif_ifd += _entry(33434, 5, 1, shutter_off)
    exif_ifd += _entry(33437, 5, 1, fnum_off)
    exif_ifd += _entry(34855, 3, 1, iso)
    exif_ifd += _entry(36867, 2, len(dt_b), dt_off)
    exif_ifd += _entry(37380, 10, 1, ev_off)
    exif_ifd += _entry(37386, 5, 1, focal_off)
    exif_ifd += struct.pack(endian + "I", 0)

    out += ifd0 + exif_ifd + blobs
    return bytes(out)


def _build_uncompressed_tiff(width: int, height: int, *, orientation: int = 1, bit16_gray_val: int | None = None) -> bytes:
    """Build a minimal uncompressed little-endian TIFF (RGB 8-bit or grayscale 16-bit)."""
    endian = "<"
    if bit16_gray_val is not None:
        pixels = struct.pack(endian + f"{width * height}H", *([bit16_gray_val] * (width * height)))
        ifd_count = 9
        bps_val = 16
        photometric = 1  # BlackIsZero
        spp = 1
        bps_off = 0
        pix_off = 8 + 2 + ifd_count * 12 + 4
        extra = b""
    else:
        pixels = bytes([80, 140, 200] * (width * height))
        ifd_count = 9
        photometric = 2  # RGB
        spp = 3
        bps_off = 8 + 2 + ifd_count * 12 + 4
        extra = struct.pack(endian + "HHH", 8, 8, 8)
        pix_off = bps_off + len(extra)
        bps_val = 0

    def _e(tag: int, kind: int, num: int, val_or_off: int) -> bytes:
        if kind == 3 and num == 1:
            return struct.pack(endian + "HHIHH", tag, kind, num, val_or_off, 0)
        return struct.pack(endian + "HHII", tag, kind, num, val_or_off)

    ifd = bytearray(struct.pack(endian + "H", ifd_count))
    ifd += _e(256, 4, 1, width)
    ifd += _e(257, 4, 1, height)
    if bit16_gray_val is not None:
        ifd += _e(258, 3, 1, bps_val)
    else:
        ifd += _e(258, 3, 3, bps_off)
    ifd += _e(259, 3, 1, 1)  # Uncompressed
    ifd += _e(262, 3, 1, photometric)
    ifd += _e(273, 4, 1, pix_off)
    ifd += _e(274, 3, 1, orientation)
    ifd += _e(277, 3, 1, spp)
    ifd += _e(279, 4, 1, len(pixels))
    ifd += struct.pack(endian + "I", 0)
    return b"II" + struct.pack(endian + "HI", 42, 8) + bytes(ifd) + extra + pixels


class TestPhotoMetaCLI(unittest.TestCase):
    def test_scan_pairs_bursts_scenes_and_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jpg_bytes = _make_jpeg_bytes()
            (root / "DSC_0001.NEF").write_bytes(
                _build_synthetic_tiff_raw(jpg_bytes, dt_str="2026:05:01 10:00:00", iso=100)
            )
            (root / "DSC_0001.jpg").write_bytes(jpg_bytes)
            (root / "DSC_0002.NEF").write_bytes(
                _build_synthetic_tiff_raw(jpg_bytes, dt_str="2026:05:01 10:00:02", iso=200)
            )
            (root / "DSC_0003.NEF").write_bytes(
                _build_synthetic_tiff_raw(
                    jpg_bytes,
                    dt_str="2026:05:01 10:30:00",
                    iso=6400,
                    shutter_num=1,
                    shutter_den=10,
                    focal_mm=85,
                    ev_num=-25,
                    ev_den=10,
                )
            )

            proc = _run_cli(META_SCRIPT, "scan", str(root))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["summary"]["raw_count"], 3)
            self.assertEqual(data["summary"]["image_count"], 1)
            self.assertEqual(data["summary"]["paired_stems"], 1)
            self.assertEqual(data["summary"]["burst_groups"], 1)
            self.assertEqual(data["summary"]["scene_clusters"], 2)
            self.assertEqual(data["pairs"], ["DSC_0001"])

            rec3 = next(r for r in data["files"] if r["file"] == "DSC_0003.NEF")
            self.assertIn("high_iso", rec3["flags"])
            self.assertIn("slow_shutter", rec3["flags"])
            self.assertIn("extreme_ev", rec3["flags"])

    def test_collect_prefer_raw_copies_sidecar_and_preserves_originals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "raws"
            out = root / "keepers"
            src.mkdir()
            jpg_bytes = _make_jpeg_bytes()
            (src / "IMG_10.NEF").write_bytes(_build_synthetic_tiff_raw(jpg_bytes))
            (src / "IMG_10.jpg").write_bytes(jpg_bytes)
            (src / "IMG_10.xmp").write_text("<x:xmpmeta xmlns:x='adobe:ns:meta/'/>", encoding="utf-8")

            proc = _run_cli(
                META_SCRIPT, "collect",
                "--src", str(src), "--out", str(out),
                "--names", "IMG_10", "--prefer-raw",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertEqual(res["copied"], ["IMG_10.NEF"])
            self.assertEqual(res["sidecars_copied"], ["IMG_10.xmp"])
            self.assertTrue((out / "IMG_10.NEF").exists())
            self.assertTrue((out / "IMG_10.xmp").exists())
            self.assertFalse((out / "IMG_10.jpg").exists())
            self.assertTrue((src / "IMG_10.NEF").exists())

            # Refuses collecting into source directory
            bad = _run_cli(META_SCRIPT, "collect", "--src", str(src), "--out", str(src), "--names", "IMG_10")
            self.assertNotEqual(bad.returncode, 0)

    def test_xmp_write_preserves_namespaces_and_angle_enables_crop(self) -> None:
        """Regression: rewriting Lightroom XMP keeps tiff/exif/photoshop prefixes, --angle insets crop, WB auto-sets Custom, child elements replaced."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_path = root / "DSC_5000.NEF"
            raw_path.write_bytes(b"placeholder")
            xmp_path = root / "DSC_5000.xmp"
            xmp_path.write_text(
                '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
                ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
                '  <rdf:Description rdf:about=""\n'
                '    xmlns:tiff="http://ns.adobe.com/tiff/1.0/"\n'
                '    xmlns:exif="http://ns.adobe.com/exif/1.0/"\n'
                '    xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"\n'
                '    xmlns:xmp="http://ns.adobe.com/xap/1.0/"\n'
                '    tiff:Make="NIKON"\n'
                '    exif:FocalLength="50/1"\n'
                '    photoshop:SidecarForExtension="NEF">\n'
                '    <xmp:Rating>3</xmp:Rating>\n'
                '  </rdf:Description>\n'
                ' </rdf:RDF>\n'
                '</x:xmpmeta>\n',
                encoding="utf-8",
            )

            # Reading child-element xmp:Rating works before rewrite
            pre_read = _run_cli(META_SCRIPT, "xmp", "read", str(raw_path))
            self.assertEqual(pre_read.returncode, 0, pre_read.stderr)
            self.assertEqual(json.loads(pre_read.stdout)[0]["rating"], 3)

            proc = _run_cli(
                META_SCRIPT, "xmp", "write", str(raw_path),
                "--tier", "C+", "--exposure", "+0.35", "--temp", "5600", "--angle", "1.75",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            text = xmp_path.read_text(encoding="utf-8")
            self.assertIn("tiff:Make=", text)
            self.assertIn("exif:FocalLength=", text)
            self.assertIn("photoshop:SidecarForExtension=", text)
            self.assertNotIn("ns0:", text)
            self.assertNotIn("<xmp:Rating>", text)

            read_proc = _run_cli(META_SCRIPT, "xmp", "read", str(raw_path))
            self.assertEqual(read_proc.returncode, 0, read_proc.stderr)
            entry = json.loads(read_proc.stdout)[0]
            self.assertEqual(entry["rating"], 2)
            self.assertEqual(entry["label"], "Purple")
            self.assertEqual(entry["crs"]["WhiteBalance"], "Custom")
            self.assertEqual(entry["crs"]["HasCrop"], "True")
            self.assertEqual(entry["crs"]["CropAngle"], "1.7500")
            crop_left = float(entry["crs"]["CropLeft"])
            crop_top = float(entry["crs"]["CropTop"])
            crop_right = float(entry["crs"]["CropRight"])
            self.assertGreater(crop_left, 0.0)
            self.assertLess(crop_left, 0.1)
            self.assertEqual(crop_left, crop_top)
            self.assertAlmostEqual(crop_left + crop_right, 1.0, places=5)

            # Malformed existing XMP exits cleanly with [ERROR] rather than a traceback
            bad_raw = root / "DSC_BAD.NEF"
            bad_raw.write_bytes(b"placeholder")
            (root / "DSC_BAD.xmp").write_text("<broken><xmp", encoding="utf-8")
            bad_proc = _run_cli(META_SCRIPT, "xmp", "write", str(bad_raw), "--tier", "A")
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("[ERROR]", bad_proc.stderr)
            self.assertNotIn("Traceback", bad_proc.stderr)

    def test_darktable_sidecar_scan_collect_read_and_write_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            out = root / "keepers"
            src.mkdir()
            raw_path = src / "IMG_10.NEF"
            raw_path.write_bytes(_build_synthetic_tiff_raw(_make_jpeg_bytes()))
            dt_xmp = src / "IMG_10.NEF.xmp"
            dt_content = (
                '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
                ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
                '  <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="4"/>\n'
                ' </rdf:RDF>\n'
                '</x:xmpmeta>\n'
            )
            dt_xmp.write_text(dt_content, encoding="utf-8")

            scan_proc = _run_cli(META_SCRIPT, "scan", str(src))
            self.assertEqual(scan_proc.returncode, 0, scan_proc.stderr)
            self.assertTrue(json.loads(scan_proc.stdout)["files"][0]["has_xmp"])

            col_proc = _run_cli(
                META_SCRIPT, "collect", "--src", str(src), "--out", str(out),
                "--names", "IMG_10", "--prefer-raw",
            )
            self.assertEqual(col_proc.returncode, 0, col_proc.stderr)
            col_res = json.loads(col_proc.stdout)
            self.assertEqual(col_res["sidecars_copied"], ["IMG_10.NEF.xmp"])
            self.assertTrue((out / "IMG_10.NEF.xmp").exists())

            read_proc = _run_cli(META_SCRIPT, "xmp", "read", str(raw_path))
            self.assertEqual(read_proc.returncode, 0, read_proc.stderr)
            read_entry = json.loads(read_proc.stdout)[0]
            self.assertEqual(Path(read_entry["xmp_path"]), dt_xmp)
            self.assertEqual(read_entry["rating"], 4)

            write_proc = _run_cli(META_SCRIPT, "xmp", "write", str(raw_path), "--exposure", "+0.2")
            self.assertEqual(write_proc.returncode, 0, write_proc.stderr)
            self.assertTrue((src / "IMG_10.xmp").exists())
            self.assertEqual(dt_xmp.read_text(encoding="utf-8"), dt_content)

    def test_recursive_scan_and_collect_into_subdir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day1 = root / "day1"
            day2 = root / "day2"
            day1.mkdir()
            day2.mkdir()
            jpg_bytes = _make_jpeg_bytes()
            (day1 / "DSC_0001.NEF").write_bytes(
                _build_synthetic_tiff_raw(jpg_bytes, dt_str="2026:05:01 10:00:00")
            )
            (day2 / "DSC_0001.NEF").write_bytes(
                _build_synthetic_tiff_raw(jpg_bytes, dt_str="2026:05:01 11:00:00")
            )

            scan_proc = _run_cli(META_SCRIPT, "scan", str(root), "--recursive")
            self.assertEqual(scan_proc.returncode, 0, scan_proc.stderr)
            scan_data = json.loads(scan_proc.stdout)
            self.assertEqual(scan_data["summary"]["scene_clusters"], 2)
            scene_stems = {s["stems"][0] for s in scan_data["scenes"]}
            self.assertEqual(scene_stems, {"day1/DSC_0001", "day2/DSC_0001"})

            sub_out = root / "selected"
            for _ in range(2):
                col_proc = _run_cli(
                    META_SCRIPT, "collect", "--src", str(root), "--out", str(sub_out),
                    "--recursive", "--names", "DSC_0001", "--overwrite",
                )
                self.assertEqual(col_proc.returncode, 0, col_proc.stderr)
                self.assertTrue((sub_out / "DSC_0001.NEF").exists())

    def test_olympus_orf_scan_and_preview_and_cr2_strip_preview(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "previews"
            jpg_bytes = _make_jpeg_bytes()

            orf_path = root / "P5010001.ORF"
            orf_path.write_bytes(_build_synthetic_tiff_raw(jpg_bytes, camera="OM-1", magic=0x4F52))
            scan_proc = _run_cli(META_SCRIPT, "scan", str(orf_path))
            self.assertEqual(scan_proc.returncode, 0, scan_proc.stderr)
            self.assertEqual(json.loads(scan_proc.stdout)["files"][0]["camera"], "OM-1")

            prev_orf = _run_cli(KIT_SCRIPT, "preview", str(orf_path), "--out", str(out_dir))
            self.assertEqual(prev_orf.returncode, 0, prev_orf.stderr)
            self.assertTrue((out_dir / "P5010001.jpg").exists())

            cr2_path = root / "IMG_0001.CR2"
            cr2_path.write_bytes(_build_synthetic_tiff_raw(jpg_bytes, camera="EOS R5", use_cr2_strip=True))
            prev_cr2 = _run_cli(KIT_SCRIPT, "preview", str(cr2_path), "--out", str(out_dir))
            self.assertEqual(prev_cr2.returncode, 0, prev_cr2.stderr)
            out_cr2 = out_dir / "IMG_0001.jpg"
            self.assertTrue(out_cr2.exists())
            self.assertTrue(out_cr2.read_bytes().startswith(b"\xff\xd8"))


class TestPhotoKitCLI(unittest.TestCase):
    def test_preview_extracts_embedded_jpeg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_path = root / "DSC_0100.NEF"
            out_dir = root / "previews"
            raw_path.write_bytes(_build_synthetic_tiff_raw(_make_jpeg_bytes()))

            proc = _run_cli(KIT_SCRIPT, "preview", str(raw_path), "--out", str(out_dir))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertEqual(res[0]["status"], "ok")
            out_jpg = out_dir / "DSC_0100.jpg"
            self.assertTrue(out_jpg.exists())
            self.assertTrue(out_jpg.read_bytes().startswith(b"\xff\xd8"))

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_inspect_compare_detects_corner_black_and_size_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig = root / "orig.jpg"
            cand = root / "cand.jpg"
            out_dir = root / "inspect"
            orig.write_bytes(_make_jpeg_bytes(600, 400))
            # 3% smaller candidate with black top-left corner
            cand.write_bytes(_make_jpeg_bytes(580, 388, black_tl=True))

            proc = _run_cli(KIT_SCRIPT, "inspect", str(cand), "--out", str(out_dir), "--compare", str(orig))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            entry = json.loads(proc.stdout)[0]
            self.assertIn("TL", entry["corner_black"]["flagged"])
            self.assertIn("compare_mismatch_warning", entry)
            self.assertTrue(Path(entry["card"]).exists())

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_sheet_modes_and_level_reports_near_horizontal_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.jpg"
            b = root / "b.jpg"
            a.write_bytes(_make_jpeg_bytes(640, 420, tilted_deg=2.0))
            b.write_bytes(_make_jpeg_bytes(640, 420))

            for mode, extra in (
                ("contact", ["--cols", "2"]),
                ("compare", ["--cols", "2", "--labels", "Orig,Ref"]),
                ("grid", []),
            ):
                out_file = root / f"{mode}.jpg"
                proc = _run_cli(KIT_SCRIPT, "sheet", str(a), str(b), "--out", str(out_file), "--mode", mode, *extra)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertTrue(out_file.exists())

            lvl_out = root / "level.jpg"
            lvl = _run_cli(KIT_SCRIPT, "sheet", str(a), "--out", str(lvl_out), "--mode", "level")
            self.assertEqual(lvl.returncode, 0, lvl.stderr)
            payload = json.loads(lvl.stdout)
            self.assertEqual(payload["scope"], "near_horizontal_only")
            self.assertGreater(payload["estimated_tilt_deg"], 1.0)
            self.assertTrue(lvl_out.exists())

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_deliver_refuses_raw_and_strips_gps(self) -> None:
        """Regression: deliver refuses RAW files and strips GPS EXIF from rendered JPEGs."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_path = root / "DSC_9000.NEF"
            raw_path.write_bytes(_build_synthetic_tiff_raw(_make_jpeg_bytes(400, 300)))
            out_dir = root / "delivery"

            refused = _run_cli(KIT_SCRIPT, "deliver", str(raw_path), "--out", str(out_dir))
            self.assertNotEqual(refused.returncode, 0)
            res_raw = json.loads(refused.stdout)
            self.assertEqual(res_raw[0]["status"], "refused_raw_input")
            self.assertFalse(out_dir.exists())

            # Unsupported non-image file is reported cleanly without creating out_dir
            txt_path = root / "notes.txt"
            txt_path.write_text("not an image", encoding="utf-8")
            bad_fmt = _run_cli(KIT_SCRIPT, "deliver", str(txt_path), "--out", str(out_dir))
            self.assertNotEqual(bad_fmt.returncode, 0)
            res_txt = json.loads(bad_fmt.stdout)
            self.assertEqual(res_txt[0]["status"], "unsupported_format")
            self.assertFalse(out_dir.exists())

            # Rendered JPEG with GPS tag 34853
            src_jpg = root / "hero.jpg"
            im = Image.new("RGB", (800, 600), (120, 140, 160))
            exif = im.getexif()
            exif[34853] = {1: "N", 3: "E"}  # GPSInfo
            im.save(src_jpg, format="JPEG", quality=95, exif=exif.tobytes())

            ok = _run_cli(KIT_SCRIPT, "deliver", str(src_jpg), "--out", str(out_dir), "--max-size", "400")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            entry = json.loads(ok.stdout)[0]
            self.assertEqual(entry["status"], "ok")
            self.assertEqual(entry["size"], [400, 300])
            self.assertTrue(entry["gps_stripped"])

            with Image.open(entry["output"]) as delivered:
                self.assertNotIn(34853, delivered.getexif())
                self.assertIsNotNone(delivered.info.get("icc_profile"))

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_portrait_tiff_orientation_and_exif_sanitization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tif_path = root / "portrait.tif"
            tif_path.write_bytes(_build_uncompressed_tiff(240, 160, orientation=6))

            insp = _run_cli(KIT_SCRIPT, "inspect", str(tif_path), "--out", str(root / "insp"))
            self.assertEqual(insp.returncode, 0, insp.stderr)
            self.assertEqual(json.loads(insp.stdout)[0]["size"], [160, 240])

            deliv = _run_cli(KIT_SCRIPT, "deliver", str(tif_path), "--out", str(root / "deliv"), "--max-size", "0")
            self.assertEqual(deliv.returncode, 0, deliv.stderr)
            entry = json.loads(deliv.stdout)[0]
            self.assertEqual(entry["size"], [160, 240])
            with Image.open(entry["output"]) as out_im:
                out_exif = out_im.getexif()
                for tiff_tag in (256, 257, 258, 273, 279):
                    self.assertNotIn(tiff_tag, out_exif)

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_16bit_grayscale_tiff_not_clipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tif_path = root / "gray16.tif"
            tif_path.write_bytes(_build_uncompressed_tiff(64, 64, bit16_gray_val=16384))

            insp = _run_cli(KIT_SCRIPT, "inspect", str(tif_path), "--out", str(root / "insp"))
            self.assertEqual(insp.returncode, 0, insp.stderr)
            p50 = json.loads(insp.stdout)[0]["p50"]
            self.assertGreaterEqual(p50, 58)
            self.assertLessEqual(p50, 70)

            deliv = _run_cli(KIT_SCRIPT, "deliver", str(tif_path), "--out", str(root / "deliv"), "--max-size", "0")
            self.assertEqual(deliv.returncode, 0, deliv.stderr)
            with Image.open(json.loads(deliv.stdout)[0]["output"]) as out_im:
                r, g, b = out_im.getpixel((32, 32))
                for ch in (r, g, b):
                    self.assertGreaterEqual(ch, 58)
                    self.assertLessEqual(ch, 70)

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_inspect_converts_non_srgb_icc_to_srgb(self) -> None:
        from PIL import ImageCms

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            srgb_bytes = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
            tag_count = struct.unpack_from(">I", srgb_bytes, 128)[0]
            patched = set()
            for i in range(tag_count):
                sig, off, sz = struct.unpack_from(">4sII", srgb_bytes, 132 + i * 12)
                if sig in (b"rTRC", b"gTRC", b"bTRC") and off not in patched and sz >= 14:
                    struct.pack_into(">4sIIHH", srgb_bytes, off, b"curv", 0, 1, 0x0180, 0)  # gamma 1.5
                    patched.add(off)

            src_png = root / "gamma15.png"
            im = Image.new("RGB", (64, 64), (128, 128, 128))
            im.save(src_png, format="PNG", icc_profile=bytes(srgb_bytes))

            insp = _run_cli(KIT_SCRIPT, "inspect", str(src_png), "--out", str(root / "insp"))
            self.assertEqual(insp.returncode, 0, insp.stderr)
            entry = json.loads(insp.stdout)[0]
            self.assertGreaterEqual(entry["p50"], 155)
            self.assertLessEqual(entry["p50"], 167)
            with Image.open(entry["card"]) as card:
                self.assertIsNotNone(card.info.get("icc_profile"))

    @unittest.skipUnless(HAS_PIL_NUMPY, "Pillow and numpy required")
    def test_small_preview_arw_warning_and_level_tile_and_max_mb(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            arw_path = root / "DSC00001.ARW"
            arw_path.write_bytes(_build_synthetic_tiff_raw(_make_jpeg_bytes(400, 300), camera="ILCE-7M4"))
            insp = _run_cli(KIT_SCRIPT, "inspect", str(arw_path), "--out", str(root / "insp"))
            self.assertEqual(insp.returncode, 0, insp.stderr)
            warn = json.loads(insp.stdout)[0]["low_res_warning"]
            self.assertIn("Embedded RAW preview", warn)
            self.assertNotIn("pass original RAW", warn)

            big_jpg = root / "big.jpg"
            big_jpg.write_bytes(_make_jpeg_bytes(1400, 1000))
            lvl_out = root / "level_800.jpg"
            lvl = _run_cli(KIT_SCRIPT, "sheet", str(big_jpg), "--out", str(lvl_out), "--mode", "level", "--tile", "800")
            self.assertEqual(lvl.returncode, 0, lvl.stderr)
            with Image.open(lvl_out) as lvl_im:
                self.assertLessEqual(max(lvl_im.size), 800)

            noise_jpg = root / "noise.jpg"
            rng = np.random.default_rng(42)
            noise_arr = rng.integers(0, 256, size=(600, 600, 3), dtype=np.uint8)
            Image.fromarray(noise_arr, mode="RGB").save(noise_jpg, format="JPEG", quality=98)
            deliv = _run_cli(
                KIT_SCRIPT, "deliver", str(noise_jpg), "--out", str(root / "deliv"),
                "--max-size", "0", "--max-mb", "0.001",
            )
            self.assertEqual(deliv.returncode, 0, deliv.stderr)
            entry = json.loads(deliv.stdout)[0]
            self.assertTrue(entry.get("size_limit_exceeded"))


if __name__ == "__main__":
    unittest.main()
