---
name: photo-darkroom
description: >-
  End-to-end photography culling, visual reference alignment, RAW developing,
  film emulation (SpektraFilm / LUTs / presets), retouching, and visual QA
  workflow for RAW and JPEG shoots. Use whenever the user asks to cull or
  select photos, search color or style references, grade or retouch photos via
  Photoshop, Lightroom, Capture One, or Darktable, or review edited exports.
  Not for generating images from scratch or UI/graphic design.
license: MIT
---

# Photo Darkroom

## Hard Invariants

1. **Originals are immutable & edits stay truly non-destructive.** Never
   overwrite or delete original camera files. Write exports to separate paths
   and keep genuinely re-editable recipes (`.xmp`, Darktable history/styles, or
   native Photoshop Adjustment Layers + masks). Never disguise full-resolution
   raster diff bitmaps (e.g., `Linear Light` delta stacks) as layered PSDs,
   never destructively `flatten()` an existing master during refinement, and
   never silently install software, MCPs, or packages (`pip`/`uv`/`npm`).
2. **Verify focus at `1:1`, never from thumbnails.** Inspect unscaled `1:1`
   crops on original RAW or full-resolution files before finalizing keepers or
   picking burst winners.
3. **Verify geometry and rendered pixels, not just parameters.** Check horizon
   and vertical alignment, keep the native aspect ratio unless a crop change is
   confirmed or requested, and inspect rendered output against the original (and
   target look) before sign-off.
4. **Pause only for high-impact decisions.** Ask the user when creative
   direction is open, a noticeable crop/aspect change is proposed, clutter
   removal touches the subject or requires heavy reconstruction, or installing
   tools / falling back to scripted pixel processing is needed. When intent is
   already clear and low-risk, proceed directly instead of forcing redundant
   checkpoints.

## Stage 1: Curate

Goal: Narrow a shoot to keepers while catching focus traps, edge clutter, and
redundant bursts.

- Load [references/curation-taste.md](./references/curation-taste.md) when
  calibrating tiers or batch-scoring; weight priorities gently by `taste.md` if
  present.
- On large shoots, start with `photo_meta.py scan` (zero image tokens) for EXIF
  metadata, RAW/JPG pairs, bursts, and scene clusters, and extract previews or
  contact sheets (`photo_kit.py preview` / `sheet --mode contact`) rather than
  loading dozens of full images into context. Offload bulk scanning to visual
  subagents when your runtime supports them.
- Verify finalists and close bursts at `1:1` (`photo_kit.py inspect` on
  original RAW or full-resolution files; for RAWs with small embedded previews
  such as Sony `.ARW` at `1616×1080`, render full-resolution images through your
  RAW engine first).
- Present a concise tiered shortlist (with crop, retouch, and sequence/diptych
  notes) and let the user confirm keepers. Optionally copy confirmed RAWs (+
  `.xmp`) with `photo_meta.py collect` or stamp ratings via `photo_meta.py xmp
  write --tier`.

## Stage 2: Grade & Retouch

Load saved `tools.md` first (see **External Config**) so known editors, paths,
and search routes are reused immediately.

### 2a. Visual Alignment & Geometry

- Read the shot's real lighting physics first (direction, contrast, weather,
  dynamic range). When horizons, shorelines, or verticals matter, check tilt
  visually (`photo_kit.py sheet --mode level` can assist on near-horizontal
  lines, but always verify by eye—sloped terrain and perspective shorelines can
  skew automated estimates).
- If the user has not already supplied a reference photo or explicit style,
  align before heavy grading using whichever method fits best:
  - Curate **2–3 distinct, real, light-compatible references** using the direct
    photography, film-stock, cinema, and museum URLs in
    [references/reference-sources.md](./references/reference-sources.md)
    (avoiding broad open-web searches), filtering out `taste.md` anti-patterns
    while leaving room for fresh ideas; **or**
  - When a fast non-destructive engine is ready, render **2–3 lightweight A/B
    preview looks** directly on the user's photo for instant visual selection.
- For multi-photo sets, cluster by shared lighting/scene and align once per
  cluster. Confirm direction (single pick, blend, or user reference) and any
  crop/straighten plan before full execution.

### 2b. Non-Destructive Execution

- Load [references/tool-backends.md](./references/tool-backends.md) when
  probing a new machine, recommending mature MCP servers, or navigating
  backend-specific pitfalls.
- If `tools.md` already records a confirmed primary editor/MCP, keep using it
  directly (re-probe or switch only if a path fails or the user asks to change
  editors). On first use, automatically scan connected image MCPs and locally
  installed editors, report what was found, ask the user which editor(s) they
  want to use going forward, and persist their confirmed choice to `tools.md`.
- Apply confirmed straightening and crop first (verifying zero black corners),
  then translate the chosen look into tone, color separation, and texture
  adapted to the photo's real light.
- Fix trivial dust/spots directly in-editor; follow the tiered clutter
  boundaries in [references/tool-backends.md](./references/tool-backends.md)
  for heavier cleanup.

## Stage 3: Review & Deliver

Goal: Catch technical defects and aesthetic drift before delivery.

- Inspect Before/After comparisons (`photo_kit.py sheet --mode compare`) and
  `1:1` detail/shadow crops (`photo_kit.py inspect --compare <original>`, using
  a full-res render for `<original>` when a RAW embeds a small preview such as
  Sony `.ARW`) against both the **original** and the **target look**, checking
  five fundamentals:
  1. **Geometry & borders**: level lines, zero black corners or edge clutter.
  2. **Tonal headroom**: clean highlights and readable Zone II–III shadow texture.
  3. **Color & shadow neutrality**: natural skin, sky, water, and shadow tint.
  4. **Restraint & light physics**: no halos, oversaturation, or fake lighting.
  5. **`1:1` sharpness & retouch seams**: crisp anchor, clean cleanup seams.
- For hero frames, heavy retouching, or batch portfolio scoring (`5×20` rubric
  in [references/curation-taste.md](./references/curation-taste.md)),
  optionally invoke a clean-context read-only subagent given **only** the
  images and target direction for a blind pass.
- On user sign-off:
  1. Export approved deliverables to the target folder (follow existing naming
     conventions or `<stem>_<ratio>_final.<ext>`; use `photo_kit.py deliver`
     for sRGB, GPS-stripped, size-capped web/social copies).
  2. Clean up per-photo scratch intermediates under
     `<workspace>/.photo-darkroom/_work/<stem>/` without touching originals or
     exports.
  3. If clear, durable taste signals emerged, propose or merge 1–2 concise
     updates into `taste.md` and show exact changes.
- Manage context pragmatically: keep same-scene series together for visual
  coherence, cap in-context preview images around `1200–1400px` on the long
  edge, and suggest compacting or starting a fresh session when image context
  grows heavy.

## Optional Helpers & External Config

Resolve scripts relative to **this `SKILL.md` directory** (`<skill_dir>`), and
run `<script> <subcommand> --help` for full options (fall back cleanly to
native tools if Python/Pillow/numpy are unavailable):

- `python "<skill_dir>/scripts/photo_meta.py"` *(stdlib only)*: `scan`,
  `collect`, `xmp read|write`
- `python "<skill_dir>/scripts/photo_kit.py"` *(`preview` stdlib; others need
  Pillow/numpy)*: `preview`, `inspect`, `sheet`, `deliver`

**Never edit `SKILL.md`** for local paths or personal preferences. Store
`tools.md` and `taste.md` externally—loading `~/.config/photo-darkroom/` first
and overlaying `<workspace>/.photo-darkroom/` (templates and rules in
[references/config.md](./references/config.md)). Keep all per-photo temp files
inside `<workspace>/.photo-darkroom/_work/<stem>/`.
