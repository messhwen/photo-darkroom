# Local Tool Probing & Editing Backends

Adapt to the software the photographer already owns. Probe first, pick the
simplest non-destructive workflow for the task, and confirm before installing
any new software, MCP server, or package.

## 1. Probing & Routing

1. **Reuse confirmed editor in `tools.md`**: If `tools.md` already has a
   confirmed primary editor/MCP and valid paths, stick to it directly. Only
   re-probe or switch when a path breaks or the user asks to change editors.
2. **First-run auto-scan**: When no primary editor is saved yet, read-only
   scan both connected image MCPs in the current session and installed
   desktop/CLI editors (Lightroom Classic, Capture One, Photoshop, Darktable
   `darktable-cli`/`darktable-mcp`, RawTherapee).
3. **Ask the user to pick & lock their default**: Report every detected option
   with a brief note on strengths:
   - **Lightroom Classic / Capture One**: unified RAW + grading engine.
   - **Darktable**: headless 32-bit float scene-referred RAW + grading engine
     (great for batch RAW, film emulation, or zero-license setups).
   - **Photoshop**: native Adjustment Layers, local masks, and complex
     retouching (can pair with Darktable via 16-bit TIFF when both are
     installed, or with `.xmp` sidecars on Photoshop-only machines).
   - **Scripted Python/OpenCV fallback**: opt-in only when no real photo engine
     fits and the user explicitly approves; save the reproducible script beside
     the output.
   Ask the user which editor(s) they want to use going forward, then save the
   confirmed choice and directories to `tools.md` (see
   [references/config.md](./config.md)) so all subsequent runs keep
   using it consistently.

## 2. Mature MCP Servers & Backend Pitfalls

Reuse these verified GitHub MCP servers directly instead of re-searching when
the user wants MCP control for their editor:

| Editor | Recommended MCP Repository | Notes |
| :--- | :--- | :--- |
| **Photoshop** | [alisaitteke/photoshop-mcp](https://github.com/alisaitteke/photoshop-mcp) | Cross-platform macOS/Windows (`npx -y @alisaitteke/photoshop-mcp`) |
| **Lightroom Classic** | [Automaat/lightroom-mcp](https://github.com/Automaat/lightroom-mcp) | Cross-platform MCP server paired with a Lightroom Lua plugin |
| **Capture One** | [byjustinjones/capture-one-mcp](https://github.com/byjustinjones/capture-one-mcp) | macOS native AppleScript/JXA with risk-tiered write gating |
| **Darktable** | [darktable-org/darktable](https://github.com/darktable-org/darktable) | Official built-in headless `darktable-mcp` (v5.8+, `USE_MCP`) |

### Adobe Photoshop
- **Verify MCP layer semantics**: Some community MCP actions (e.g., direct
  `brightness_contrast` or `hue_saturation`) mutate pixels destructively.
  Prefer genuine editable Adjustment Layers (Curves, Color Balance, Selective
  Color, Color Lookup) with masks via MCP or ExtendScript.
- **Photoshop-only RAW workflow**: Never open a bare camera RAW directly
  through Photoshop automation without writing base exposure/shadow/highlight,
  white balance, and straighten parameters into its `.xmp` sidecar first
  (`photo_meta.py xmp write`)—default ACR frequently crushes shadows. Be candid
  when large headless RAW batches are better served by LrC or Darktable.

### Adobe Lightroom Classic & Capture One
- Native `.xmp` (LrC) and catalog/session non-destructive pipelines; Lightroom
  MCP plugins typically require Lightroom Classic to stay open during edits.

### Darktable (`darktable-mcp` / `darktable-cli`)
- **Single tone mapper only**: Never stack two tone mappers (`agx`, `sigmoid`,
  `filmicrgb`, `basecurve`, or custom film modules). Pass
  `disable_tone_mappers=true` when supplying a custom tone stack.
- **Discover presets dynamically**: Call `list_styles` / `list_modules` rather
  than assuming custom style names exist on the machine.
- **Persist in-memory edits**: When running with `:memory:` or
  `write_sidecar_files=never`, closing the session discards unexported work.
  Always export deliverables and save history JSON (`get_history`) or
  `save_style`.
- **Geometry, rotation signs, locks & bit depth**: Rotation-angle sign
  conventions differ across tools—`photo_kit.py sheet --mode level` reports
  positive = `right_low` (rotate image CCW); Darktable `ashift` positive = CCW;
  Adobe CRS `CropAngle` positive = crop box CW (image CCW), while UI sliders
  and some engines invert signs. Always verify the rotated render visually.
  After rotation (`ashift`), tighten crop inward and verify zero black corners;
  do not launch Darktable GUI against the same `--configdir` while MCP holds
  `data.db.lock`; set `tiff/bpp=16` for masters handed off to Photoshop.

## 3. Film Emulation Strategy

1. **Check installed assets first**: Look for existing film modules, styles,
   `.xmp` presets, or `.cube` 3D LUTs in the active backend.
2. **Match the cleanest native format if installing (with approval)**:
   - **Darktable**: native film modules (e.g., `spektrafilm` in Darktable 5.8+)
     or `.dtstyle` / `lut3d` packs.
   - **Photoshop**: non-destructive **Color Lookup** adjustment layer using
     `.cube` 3D LUTs (add subtle grain/halation separately; do not bake LUTs in
     Python).
   - **Lightroom Classic / ACR**: native `.xmp` film presets in
     `CameraRaw/Settings`.
   - **Standalone CLI**: headless tools such as SpektraFilm CLI when no GUI
     editor is used.
3. **Verify exposure and casts**: Film/push presets often carry strong exposure
   offsets (`±1.5 EV`) or tint shifts (e.g., magenta clouds, muddy water).
   Calibrate against a clean digital baseline (`AgX`/`Sigmoid` or neutral ACR)
   and drop the preset if clean grading looks better.

## 4. Tiered Clutter Removal Boundaries

Automated cleanup targets small-to-moderate distractions only. Never use crude
NumPy/OpenCV rectangular copy-paste patching (`patch()`), which creates obvious
seams and repeating blocks.

1. **Tier 1 — Micro specks on clean backgrounds** (sensor dust, isolated spots):
   Fix directly in-editor (Spot Healing, ACR Healing, Darktable `retouch`).
2. **Tier 2 — Small-to-moderate scene clutter** (stray passersby, wires, bins):
   Use the active editor's Remove/Healing tool, or an approved offline
   inpainting tool (e.g., IOPaint/LaMa with coordinates from `photo_kit.py
   sheet --mode grid`). When compositing external inpainting, blend **only the
   feathered mask region** onto the master so untouched pixels preserve full
   bit depth, sharpness, and grain.
3. **Tier 3 — Subject boundaries or large-scale reconstruction**: Always confirm
   with the user first (keep authentic, re-crop, or retouch). Export a 16-bit
   lossless master with framing and global color locked, and pass normalized
   `0.0–1.0` coordinates if finishing manually in Photoshop.
