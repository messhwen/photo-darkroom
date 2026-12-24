# Local Tool Probing & Editing Backends

Always adapt to the software the photographer already owns before asking them
to install anything new. Never silently download or install software or MCP
servers—probe first, report clearly, and let the user choose.

## 1. Environment Probe Priority

0. **Check saved `env.md` first**: Load `~/.config/photo-darkroom/env.md`
   (global) and overlay `<workspace>/.photo-darkroom/env.md` (project override)
   when present. If a primary editor, film tool, and directories are already
   saved and valid, reuse them directly without re-probing. Only re-run the
   probe when both are unset, a saved path stops working, or the user asks to
   switch tools.

Run this lightweight check before starting Stage 2b on a new machine:

1. **Connected MCP tools** (inspect the session's active tool list):
   - Lightroom / Capture One / Photoshop / Darktable MCP already available ->
     use it directly.
2. **Installed desktop/CLI software** (read-only path / `PATH` check):
   - **Adobe Lightroom Classic**: `Lightroom.exe` / `/Applications/Adobe Lightroom Classic*`
   - **Adobe Photoshop**: `Photoshop.exe` / `/Applications/Adobe Photoshop*`
   - **Capture One**: `CaptureOne.exe` / `/Applications/Capture One*`
   - **Darktable**: `darktable-cli`, `darktable`, `darktable-mcp`
   - **RawTherapee**: `rawtherapee-cli`
3. **Confirm & persist**:
   - Pro software installed + no MCP -> propose the matching lightweight bridge
     below (or ask if they want to add an MCP).
   - No pro software installed (or user wants fully headless batch RAW grading)
     -> recommend installing free, cross-platform **Darktable** as fallback.
   - Once the user confirms their preferred editor, film-emulation tool, clutter
     removal tool, and working/export directories, save them to `env.md` (**never
     edit `SKILL.md`**): write to `<workspace>/.photo-darkroom/env.md` for a
     project-level skill install, or `~/.config/photo-darkroom/env.md` for a
     global install (fall back to the workspace path if `$HOME/.config/` is
     blocked by a sandbox).

### `env.md` Template

```markdown
# Photo Darkroom — Local Environment

- Primary editor / MCP: (unset)
- Film emulation tool / presets dir: (unset)
- Clutter removal tool: (unset)
- Preferred photo workspace / export dirs: (unset)
- Machine notes: (unset)
```

## 2. Backend Playbooks

### Adobe Photoshop (Highest Install Rate Among Photographers)

- **Best at**: Non-destructive adjustment layers (Curves, Color Balance,
  Selective Color, Color Lookup), precise local masking, blemish/object removal,
  generative fill/expand, portrait retouching.
- **RAW / Camera Raw Reality**: Photoshop's scripting/COM DOM cannot cleanly
  drive modal Adobe Camera Raw (ACR) dialogs for large RAW batches.
  - **Clean synergy when only Photoshop is installed**: Write or update standard
    **Adobe `.xmp` sidecar files** alongside RAWs (`crs:Exposure2012`,
    `crs:Temperature`, `crs:Tint`, `crs:Highlights2012`, `crs:Shadows2012`,
    `crs:Whites2012`, `crs:Blacks2012`, `crs:ToneCurvePV2012`,
    `crs:HueAdjustment*`, `crs:SaturationAdjustment*`, `crs:LuminanceAdjustment*`,
    `crs:CropTop/Left/Bottom/Right`) for non-destructive RAW base development—
    Photoshop ACR and Lightroom Classic read `.xmp` natively (use
    `scripts/photo_meta.py xmp write` to merge ratings and CRS fields safely
    without clobbering existing edits)—then use Photoshop
    MCP or ExtendScript for layered color finishing, local masking, cleanup, and
    export.
  - **Batch RAW transparency**: If the user needs 20+ RAWs batch-graded
    headlessly without desktop popups, explain this trade-off candidly and offer
    Lightroom Classic or Darktable fallback.
- **Popular open-source MCP options** (suggest only if user wants MCP control):
  - Cross-platform / ExtendScript: `adobe-mcp-photoshop`
  - Windows COM (Python): `photoshop-python-api-mcp-server`
  - macOS: `kathan3009/photoshop-mcp`

### Adobe Lightroom Classic

- **Best at**: Batch RAW cataloging, rating, non-destructive slider control,
  virtual copies, and multi-spec export; 100% `.xmp` compatible.
- **Open-source MCP options**: `varunkumar/lightroom-mcp`,
  `0xB0Bdev/lightroom-mcp`, `Automaat/lightroom-mcp` (pairs an MCP server with
  a lightweight Lightroom Lua plugin using `LrDevelopController`; Lightroom
  Classic must be open during edits).

### Capture One

- **Best at**: Tethered studio shoots, nuanced color editor, local adjustment
  layers, high-detail RAW rendering.
- **Open-source MCP option**: `byjustinjones/capture-one-mcp` (macOS
  AppleScript/JXA automation).

### Darktable (Open-Source Cross-Platform Fallback / Headless RAW Engine)

- **Best at**: Completely headless, GPU-accelerated (OpenCL) 32-bit float
  scene-referred RAW pipeline with quantitative pixel stats (`image_stats`),
  zero UI focus stealing, Windows/macOS/Linux support.
- **Available interfaces**: `darktable-mcp` (interactive MCP) or `darktable-cli`
  (batch offline rendering).
- **Critical Guardrails (Avoid Known Pitfalls)**:
  1. **Single tone mapper only**: Never stack two tone mappers (`agx`,
     `sigmoid`, `filmicrgb`, `basecurve`, or custom film-emulation modules).
     Pass `disable_tone_mappers=true` when supplying a custom tone-mapping
     module stack.
  2. **Discover styles dynamically**: Call `list_styles` to inspect whatever
     styles or plugins exist on the current machine—never assume custom preset
     names exist.
  3. **Persist edits explicitly**: If `darktable-mcp` runs with an in-memory
     library (`:memory:`) or `write_sidecar_files=never`, closing the session
     discards unexported edits. Always export deliverables AND save each image's
     history (`get_history` -> JSON) or `save_style` before finishing.
  4. **Eliminate black corners after rotation**: When applying rotation
     (`ashift`), tighten `crop` inward and visually verify all four corners.
  5. **Database lock & TIFF bit depth**: Do not open Darktable GUI against the
     same `--configdir` while MCP holds `data.db.lock`. Check `tiff/bpp`
     (switch to `16` when exporting masters for heavy Photoshop retouching).

## 3. Film Emulation, Presets & 3D LUTs (SpektraFilm-First)

Most photographers do not have film packs pre-installed. Follow a 3-step loop:
1. **Probe first** for existing film modules, styles, presets, or `.cube` LUTs
   in the active backend.
2. **Offer guided installation if missing**: Recommend the cleanest open-source
   option matching the user's editor below. Always get explicit user
   confirmation before downloading or installing anything, then record the
   installed tool/directory in `env.md`.
3. **Apply non-destructively & verify**: Check rendered pixels and compare
   honestly against clean digital grading (`AgX` / `Sigmoid`).

### SpektraFilm Progressive Ladder (Primary Recommendation)

1. **Darktable 5.8+ native `spektrafilm` module (`darktable-mcp` / `darktable-cli`)**:
   - Best all-in-one RAW pipeline (exposure, white balance, lens correction,
     physical film emulsion, paper print, grain, halation, and export in one
     linear space).
   - Call `list_styles` (filter by `film`, `胶片`, or stock names like `portra`,
     `vision3`, `kodachrome`, `trix`, `fuji`) and `list_modules` to discover
     installed presets dynamically—never hardcode custom preset names.
   - Prefer `apply_style`. When customizing a `spektrafilm` stack directly,
     read `module_schema` / MCP tool descriptions for valid stock/paper fields
     or hashes and pass `disable_tone_mappers=true` to avoid double tone mapping.
2. **Standalone headless CLI (no Darktable required)**:
   - **Rust CLI (fastest)**: `turbasvin/spektrafilm-rs`
     (`cargo build --release -p spektrafilm-cli`; defaults to WGSL GPU, also
     supports CUDA and `--features precision-f64` reference CPU precision).
   - **Python reference & LUT baker (zero compile)**:
     `uv tool install git+https://github.com/andreavolpato/spektrafilm.git`
     (provides the `spektrafilm` app and `spektrafilm-lut` CLI to bake `.cube`
     or HaldCLUT files, plus a Python API).
3. **Adobe Photoshop / Lightroom Classic / Capture One**:
   - **`.cube` 3D LUT bridge**: Bake custom LUTs via `spektrafilm-lut` or fetch
     pre-baked SpektraFilm `.cube` LUTs from `Norton0924/OpenSourceLuts` (154
     open-source film LUTs). In Photoshop, apply via a non-destructive **Color
     Lookup** adjustment layer (adjust opacity freely; add grain/halation
     separately since 3D LUTs capture color and tone only).
   - **Native Lightroom / ACR `.xmp` presets**: Offer MIT-licensed
     `peva3/EmulsionPresets` (451 `.xmp` film presets covering Portra, Gold,
     Ektar, Tri-X, Fuji Velvia/Provia/Acros/Classic Chrome, Ilford, CineStill).
     With user approval, install into Adobe's `CameraRaw/Settings` directory
     (Windows: `%APPDATA%\Adobe\CameraRaw\Settings\`; macOS:
     `~/Library/Application Support/Adobe/CameraRaw/Settings/`).
4. **Standard / older Darktable & RawTherapee fallback**:
   - `t3mujinpack/t3mujinpack`: Widely used native Darktable `.dtstyle` film
     pack (zero plugin compile needed; load via `import_style`).
   - `cedeber/hald-clut`: Classic HaldCLUT PNG collection for RawTherapee's
     Film Simulation panel or Darktable's `lut3d` module.
   - *Commercial benchmarks* (use if already owned or explicitly requested):
     Dehancer, RNI All Films, Mastin Labs.

### Film Calibration Guardrail

- **Always verify exposure and color casts after applying a film filter.**
  Some film/push presets carry strong built-in offsets (e.g., high-key portrait
  presets running ~`+1.4 EV` bright and prone to clipped highlights, or dark
  mood looks running `-1.5` to `-2 EV` dark). Refine with `exposure`,
  `toneequal`, and `colorequal` (or equivalent controls).
- **Stay honest**: Compare film outputs against a clean digital baseline
  (`AgX` / `Sigmoid` or neutral ACR/LrC curve). If a film preset crushes
  shadows, turns skies/clouds magenta, or muddies water hues, drop the preset
  for that frame and grade cleanly instead.

## 4. Clutter Removal & Pixel Retouching (Tiered Strategy)

Automated cleanup targets **small-to-moderate distractions only**. Whenever
removal touches the primary subject boundary, requires large-scale background
reconstruction/outpainting, or affects documentary authenticity, **ask the user
to decide first** (keep authentic, re-crop, or retouch).

1. **Tier 1 — Micro specks & clean-background spots** (sensor dust, isolated
   specks on plain sky, water, or walls):
   - Fix directly inside the active editor (Darktable `retouch`, Lightroom /
     ACR Healing, or Photoshop Spot Healing).
2. **Tier 2 — Small-to-moderate scene clutter** (stray passersby, trash bins,
   wires, small signs — headless automated option):
   - Check if offline **`IOPaint`** (`Sanster/IOPaint`) is installed first. If
     missing, offer guided installation with explicit user confirmation
     (`uv tool install iopaint` or `pip install iopaint`, using the **`lama`**
     model — no silent heavy downloads).
   - Locate clutter with `scripts/photo_kit.py sheet --mode grid` (10% coords),
     generate a binary mask PNG (`white=remove`, `black=keep`), run:
     ```bash
     iopaint run --model=lama --image <img_path> --mask <mask_path> --output <out_dir>
     ```
   - **Pixel-preservation guardrail**: Composite **only the masked region with
     a feathered edge** back onto the original/master image so untouched pixels
     keep 100% of their original color depth, sharpness, and film grain. Verify
     the seam via `scripts/photo_kit.py sheet --mode compare`.
3. **Tier 3 — Complex / subject-adjacent retouching & large-scale reconstruction
   (Human Decision + Photoshop Handoff)**:
   - Confirm with the user before attempting any large-scale reconstruction or
     generative expansion.
   - Export a lossless master (16-bit TIFF or PNG preferred) with framing and
     global color already locked.
   - Provide a concise retouch checklist using **normalized image coordinates
     (`x, y` in `0.0-1.0`)** so the photographer—using Photoshop's `Remove Tool`
     / `Generative Fill` or a connected Photoshop MCP—can execute localized
     finishing without redoing color.
