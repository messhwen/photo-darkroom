---
name: photo-darkroom
description: >-
  End-to-end photography culling, visual reference alignment, RAW developing,
  film emulation (SpektraFilm / LUTs / presets), retouching, and visual QA
  workflow for RAW and JPEG shoots. Use whenever the user asks to cull or
  select photos (选片/挑片), search color or style references (找样张/参考图),
  grade or retouch photos (修图/调色/胶片滤镜/胶片模拟) via Photoshop, Lightroom,
  Capture One, or Darktable, or review edited exports (审片/验收). Not for
  generating images from scratch or UI/graphic design.
license: MIT
compatibility: >-
  Optional Python 3.9+ with Pillow and numpy for scripts/photo_kit.py; works
  with Photoshop, Lightroom Classic, Capture One, Darktable, or standalone
  SpektraFilm.
---

# Photo Darkroom

A lightweight, high-agency workflow for turning raw shoots into finished
photographs across three stages: **Curate -> Grade -> Review**.

Users may run the full loop or jump directly into any stage. Read files under
`references/` only when that stage needs them.

## Hard Invariants

1. **Originals are immutable & edits stay genuinely non-destructive.** Never
   overwrite or delete original RAW or camera files. Write renders/exports to
   separate paths and preserve genuinely re-editable recipes (`.xmp`, Darktable
   history/style, or native Photoshop Adjustment Layers + masks). Never
   disguise full-resolution raster diff bitmaps (e.g., `Linear Light` delta
   stacks) as layered PSDs, never destructively `flatten()` an existing master
   during refinement, and never silently install software, MCPs, or packages
   (`pip`/`uv`/`npm`).
2. **Never trust thumbnails for sharpness.** Before finalizing keepers or
   picking burst winners, verify focus and exposure headroom at `1:1` pixel
   scale.
3. **Align visually and lock geometry before touching sliders.** Before
   grading, check horizon/vertical tilt, keep the native aspect ratio unless a
   crop change is confirmed, and align on real-world visual references (unless
   the user already supplied a reference image or concrete preset/style).
4. **Verify rendered pixels, not just parameters.** Always inspect the actual
   output side-by-side against both the original and the agreed reference before
   sign-off.

## Stage 1: Curate (选图)

Goal: Narrow a raw shoot to keepers worth editing while catching focus traps,
edge clutter, and redundant burst frames.

- Load [references/curation-taste.md](./references/curation-taste.md) for the
  multi-lens aesthetic rubric, defect boundaries, and tiering scale. If a
  `taste.md` profile exists (see **Persistent User Config** below), gently
  weight shortlist priorities by its curation preferences.
- Run `scripts/photo_meta.py scan` on large shoots first for a zero-image-token
  overview of EXIF settings, RAW/JPG pairs, burst groups, and scene clusters
  (also reusable for Stage 2a lighting/scene grouping).
- If inputs are camera RAW files (`.NEF`, `.ARW`, `.CR2`, `.CR3`, `.RAF`,
  `.DNG`, `.ORF`, `.RW2`), extract embedded camera previews first (optional
  helper: `scripts/photo_kit.py preview`) so images can be viewed quickly.
- For large shoots, assemble numbered contact sheets (`photo_kit.py sheet`)
  rather than loading dozens of full images into the main context. If your
  runtime supports parallel subagents, delegate bulk sheet scanning and `1:1`
  focus checks to read-only visual subagents returning concise structured text.
- Run `1:1` sharpness and exposure inspection (`photo_kit.py inspect`) on
  finalist candidates and close burst pairs—**always pass original RAW or
  full-resolution files**, never downscaled `--max-size` previews.
- **Human Gate 1:** Present a concise tiered shortlist (with crop/retouch notes
  and promising sequence/diptych pairings) and let the user confirm final
  keepers before moving on. Optionally copy confirmed RAWs (+ sibling `.xmp`)
  with `photo_meta.py collect` and stamp tier ratings/labels via
  `photo_meta.py xmp write --tier`.

## Stage 2: Grade & Retouch (修图)

First load saved `tools.md` (project `<workspace>/.photo-darkroom/tools.md`
overlaying global `~/.config/photo-darkroom/tools.md`) so Stage 2a respects any
recorded `Reference search route` / `Machine & UI notes` and Stage 2b skips
redundant probing. Whenever objective machine facts change (moved editor path,
broken search tool fallback, or MCP/UI quirk), auto-sync `tools.md` and mention
the update in one line.

### 2a. Reference-First Visual Alignment & Geometry Pre-Check

Skip the web reference search (but **never** skip the geometry pre-check) if
the user already provided a reference photo or explicitly specified a
preset/style.

- First examine the selected photo(s)' actual lighting physics (direction,
  contrast, weather, time of day, dynamic range) so suggestions stay physically
  plausible.
- **Pre-check geometry upfront:** For shots containing water, shorelines,
  horizons, or architectural verticals, measure/inspect tilt via
  `photo_kit.py sheet --mode level` and report the measured angle. Keep the
  camera's native aspect ratio by default; if an alternate ratio (e.g., `16:9`
  or `4:5`) clearly improves composition, show an original-vs-cropped preview
  as an optional choice rather than cropping unasked.
- Load [references/reference-sources.md](./references/reference-sources.md) and
  search high-craft cinema, photography, and fine-art archives for **2-4
  distinct, real (non-AI-slop) directions**. If `taste.md` exists, filter out
  its hard anti-patterns and anchor on matching genre preferences/golden
  anchors—while keeping **1 exploratory direction** so suggestions stay fresh.
  - Include **film emulation / classic analog stocks** (e.g., Portra, Vision3,
    Kodachrome, Provia/Velvia, Tri-X/Double-X — verifiable on
    `lomography.com/films`) as a primary option alongside cinema and fine-art
    looks. Clarify whether the user prefers organic film texture (grain,
    halation, emulsion shift) or clean zero-grain modern digital grading.
  - For a batch of photos, group by lighting/scene cluster and align once per
    cluster rather than stopping on every frame.
- Present **direct clickable reference links** alongside a compact local
  original-vs-references moodboard collage (`photo_kit.py sheet --mode compare
  --cols 2`, saved under `<workspace>/.photo-darkroom/_work/<stem>/`; add a
  lightweight HTML gallery when `>=3` references warrant side-by-side browsing)
  and a crisp breakdown of each direction's tone curve, color separation, mood,
  and fit. Explicitly invite single choice, weighted blends (e.g., `A 60% + B
  40%`), or a user-supplied reference.
- **Human Gate 2:** Wait for the user to confirm both the visual direction (or
  blend ratios / own reference) and geometry plan (straighten angle + native
  vs. alternate crop) before applying edits.

### 2b. Backend-Adaptive Execution

- If saved `tools.md` already has an accessible primary editor and directories,
  reuse them directly (re-probe only if a path fails or the user asks to switch
  tools). Otherwise, load [references/tool-backends.md](./references/tool-backends.md)
  and probe in priority order (matching the real **RAW developer + finishing**
  split):
  1. **Active image MCP tools** already connected in the current session.
  2. **Installed pro software & dual-engine synergy**:
     - **Lightroom Classic / Capture One** -> single native RAW + grading engine.
     - **Photoshop + Darktable (no LrC/C1)** -> recommend **dual-engine
       synergy**: Darktable (`darktable-mcp`/`darktable-cli`) for 32-bit linear
       RAW development, straightening, tone/color grading, and SpektraFilm film
       emulation; Photoshop for native Adjustment Layers, local masks, and
       complex pixel retouching on 16-bit TIFF masters.
     - **Photoshop only** -> pair standard Adobe `.xmp` sidecars (`photo_meta.py
       xmp write`) for RAW base recovery/straightening with Photoshop native
       Adjustment Layers and `Color Lookup` (avoiding destructive pixel-only
       MCP tools), while being candid about batch RAW trade-offs.
  3. **Open-source fallback**: if no pro photo software is available (or the
     user wants fully headless batch RAW developing), recommend Darktable
     (`darktable-mcp` or `darktable-cli`).
  4. **Scripted Python/OpenCV pixel fallback (opt-in only)**: Never silently
     bypass real photo engines with hand-coded Python/OpenCV pixel shaders or
     manual NumPy patch-cloning. Only use scripted pixel processing when the
     user explicitly approves it as a fallback, save the script alongside the
     render instead of fabricating raster-diff PSDs, and never silently install
     packages (`pip`/`uv`/`npm`).
  Once the user confirms which editor(s), film-emulation tool, clutter tool,
  and directories to use, **save them to `tools.md` (never modify `SKILL.md`)**.
- When a film look is selected, check for installed film presets, plugins, or
  LUTs first—or offer guided installation from the **SpektraFilm-first** ladder
  in [references/tool-backends.md](./references/tool-backends.md) (always get
  explicit user confirmation before downloading or installing anything).
- Execute confirmed geometry first: apply the agreed straighten angle and crop
  before color grading, and verify zero corner-black triangles.
- For minor/moderate clutter removal, follow the tiered strategy in
  [references/tool-backends.md](./references/tool-backends.md) (in-editor spot
  fix, or guided-install `IOPaint`/`LaMa` with feathered local compositing).
  Always ask the user before attempting large-scale background reconstruction.
- Translate the agreed reference into tonal structure, color separation, and
  texture—adapting to the shot's real light rather than blindly copying RGB
  values. Preserve non-destructive recipes/projects before exiting.

## Stage 3: Review & Deliver (审核)

Goal: Catch technical defects and aesthetic drift before final delivery.

- Generate inspectable Before/After comparisons (`photo_kit.py sheet --mode
  compare`) plus `1:1` detail & shadow-cast verification (`photo_kit.py inspect
  --compare <original>`), and evaluate against both the **original** and the
  **agreed reference**.
- Run a **5-point `Pass / Warn / Fail` pixel audit**:
  1. **Geometry & borders**: horizon/verticals level; zero black corners or
     accidental edge intrusions.
  2. **Tonal headroom**: no unintentional highlight clipping or dead blacks
     missing Zone II–III texture.
  3. **Color & shadow neutrality**: natural skin, sky, water, and near-ground
     shadows (catch unintended blue/cyan shadow casts or plastic shifts).
  4. **Restraint & light physics**: no oversaturation, crunchy HDR halos, or
     mismatched sky-vs-terrain lighting.
  5. **`1:1` sharpness & retouch seams**: subject sharpness intact; zero
     repeating texture stamps or blurry patch seams from clutter removal.
- **Blind fresh-eyes pass (when subagents are available):** Invoke a clean-context
  read-only reviewer—never pass editing history or leading "confirm ready to
  ship" prompts. Supply **only** the original, candidate render, `1:1` detail
  crops, and target direction/reference, and require the 5-point `Pass / Warn /
  Fail` table grounded in observed pixels.
- **Optional portfolio blind review (batch scoring of finished exports):** When
  asked to score or rank a folder of exports, load
  [references/curation-taste.md](./references/curation-taste.md) and apply its
  unified `5×20` rubric (mapped directly onto `S/A/B+/B-/D`) with `1:1` detail
  checks on every photo, outputting ranked scores, defect-backed priorities,
  and an optional local HTML review report.
- **Human Gate 3 (Sign-off & Close-Out):** Present the comparison and audit
  table, note any recommended pixel-level touch-ups (with normalized `0.0-1.0`
  coordinates if handing off a lossless master to Photoshop), and iterate if
  requested. Once the user signs off on final delivery:
  1. Export approved deliverables into the configured export directory using
     consistent naming (`<stem>_<ratio>_final.<ext>`, e.g.
     `_DSC5489_16x9_final.jpg` / `.psd`), keeping all drafts out of the final
     folder. Use `photo_kit.py deliver` for color-managed sRGB, GPS-stripped,
     or size-capped web/social exports.
  2. Automatically tidy `<workspace>/.photo-darkroom/_work/<stem>/` (move to
     trash or remove temp previews/intermediates—never touching original RAWs
     or final exports) and close saved/temp documents in the active editor to
     free memory.
  3. **Auto-merge `taste.md` & report diff:** Consult
     [references/taste-profile.md](./references/taste-profile.md). When the
     session surfaced clear taste signals (explicit feedback, repeated style
     corrections, or a standout approved export), automatically merge 1–2
     concise rules or a golden anchor into `taste.md` and show the exact
     changes at the end of the delivery reply so the user can refine or revert
     them anytime.
  4. Recommend starting a fresh session for the next photo to keep visual
     judgment sharp and token cost low.

## Session & Workspace Hygiene

- **Isolated scratch dir:** Store all per-photo intermediates (previews, `1:1`
  cards, reference moodboards, `v1`/`v2` drafts, temp TIFFs) under
  `<workspace>/.photo-darkroom/_work/<stem>/`—never in the workspace root or
  the final export directory.
- **Context image budget:** Keep preview and comparison images sent into agent
  context `<=1200–1400px` on the long edge (inspect full resolution via `1:1`
  crops, not multi-megabyte full frames). Respect UI suppression notes in
  `tools.md` (e.g., avoid surfacing redundant MCP preview cards to the user).
- **One photo per session:** On multi-photo shoots, complete Gate 3 sign-off
  and close-out for one frame, then recommend a fresh session before starting
  the next so context stays lean and visual judgment stays sharp.

## Optional Deterministic Helpers

Always resolve scripts relative to **this `SKILL.md` file's directory**
(`<skill_dir>`), not the user's current photo folder:

```bash
# Pure stdlib (0 dependencies): metadata scan, safe RAW+XMP copy, XMP read/merge
python "<skill_dir>/scripts/photo_meta.py" scan <raw_or_dir> [--burst-sec 3] [--scene-min 15]
python "<skill_dir>/scripts/photo_meta.py" collect --src <dir> --out <dir> --names <...> --prefer-raw
python "<skill_dir>/scripts/photo_meta.py" xmp read <targets...>
python "<skill_dir>/scripts/photo_meta.py" xmp write <targets...> --tier S [--exposure +0.3]

# Visual & delivery helpers (preview uses stdlib; others need Pillow/numpy)
python "<skill_dir>/scripts/photo_kit.py" preview <raw_or_dir> --out <dir>
python "<skill_dir>/scripts/photo_kit.py" inspect <full_res_raw_or_img> --out <dir> [--compare <before_img>]
python "<skill_dir>/scripts/photo_kit.py" sheet <inputs...> --out <file.jpg> --mode contact|compare|grid|level [--cols 2]
python "<skill_dir>/scripts/photo_kit.py" deliver <inputs...> --out <dir> --max-size 0 --quality 96
```

Use `--help` on any subcommand for options. If Python or Pillow/numpy is
unavailable, fall back cleanly to whatever native tools the environment
provides.

## Persistent User Config (Read-Only Skill)

**Never edit `SKILL.md`** for machine paths or personal taste—keeping it
read-only avoids merge conflicts on upgrades. Store two files externally:

- `tools.md` — local editor/MCP, film/clutter tools, search route & dirs ([references/tool-backends.md](./references/tool-backends.md)).
- `taste.md` — anti-patterns, defaults, genre notes & anchors ([references/taste-profile.md](./references/taste-profile.md)).

- **Global tier:** `~/.config/photo-darkroom/` (`tools.md`, `taste.md`)
- **Project override:** `<workspace>/.photo-darkroom/` (`tools.md`, `taste.md`)

Load global first and overlay project-level entries. Save to
`<workspace>/.photo-darkroom/` for project-scoped installs, or
`~/.config/photo-darkroom/` for global installs (fall back to the workspace if
`$HOME/.config/` is blocked by a sandbox).
