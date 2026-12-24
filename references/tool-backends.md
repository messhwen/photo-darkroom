# Local Tool Probing & Editing Backends

Always adapt to the software the photographer already owns before asking them
to install anything new. Never silently download or install software or MCP
servers—probe first, report clearly, and let the user choose.

## 1. Environment Probe Priority

Run this lightweight check before starting Stage 2b:

1. **Connected MCP tools** (inspect the session's active tool list):
   - Lightroom / Capture One / Photoshop / Darktable MCP already available ->
     use it directly.
2. **Installed desktop/CLI software** (read-only path / `PATH` check):
   - **Adobe Lightroom Classic**: `Lightroom.exe` / `/Applications/Adobe Lightroom Classic*`
   - **Adobe Photoshop**: `Photoshop.exe` / `/Applications/Adobe Photoshop*`
   - **Capture One**: `CaptureOne.exe` / `/Applications/Capture One*`
   - **Darktable**: `darktable-cli`, `darktable`, `darktable-mcp`
   - **RawTherapee**: `rawtherapee-cli`
3. **Choose the cleanest path** with the user:
   - Pro software installed + no MCP -> propose the matching lightweight bridge
     below (or ask if they want to add an MCP).
   - No pro software installed (or user wants fully headless batch RAW grading)
     -> recommend installing free, cross-platform **Darktable** as fallback.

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
    Photoshop ACR and Lightroom Classic read `.xmp` natively—then use Photoshop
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

## 3. Handoff to Pixel Retouching (RAW -> Photoshop)

When global grading is done but an image needs complex object removal, sky/edge
expansion, or skin retouching:

- Export a lossless master (16-bit TIFF or PNG preferred) with framing and
  global color already locked.
- Provide a concise retouch checklist using **normalized image coordinates
  (`x, y` in `0.0-1.0`)** so the photographer—or a Photoshop MCP—can execute
  localized fixes without redoing color.
