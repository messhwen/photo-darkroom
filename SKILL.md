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

1. **Originals are immutable.** Never overwrite or delete original RAW or camera
   files. Write renders/exports to separate paths and preserve reproducible
   non-destructive recipes (`.xmp`, `.psd`, catalog edits, or saved recipe JSON).
2. **Never trust thumbnails for sharpness.** Before finalizing keepers or
   picking burst winners, verify focus and exposure headroom at `1:1` pixel
   scale.
3. **Align visually before touching sliders.** Unless the user supplies a
   reference image or names a concrete preset/style, search for real-world
   visual references and get user confirmation before grading.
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

### 2a. Reference-First Visual Alignment

Skip this step if the user already provided a reference photo or explicitly
specified a preset/style.

- First examine the selected photo(s)' actual lighting physics (direction,
  contrast, weather, time of day, dynamic range) so suggestions stay physically
  plausible.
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
- Present **direct clickable reference links** alongside a crisp breakdown of
  each direction's tone curve, color separation, mood, and fit for the shot.
- **Human Gate 2:** Wait for the user to choose a direction (or blend elements,
  or supply their own reference) before applying edits.

### 2b. Backend-Adaptive Execution

- Check saved `env.md` first (see **Persistent User Config** below: project
  override `<workspace>/.photo-darkroom/env.md` over global
  `~/.config/photo-darkroom/env.md`). If a primary editor and directories are
  already recorded and accessible, skip environment probing and reuse them
  directly (re-probe only if a path fails or the user asks to switch tools).
- If neither `env.md` is configured, load
  [references/tool-backends.md](./references/tool-backends.md) and probe in
  priority order:
  1. **Active image MCP tools** already connected in the current session.
  2. **Installed pro software on the machine** (Lightroom Classic, Capture One,
     Photoshop). Prefer tools the photographer already owns—e.g. pairing
     standard Adobe `.xmp` sidecars with Photoshop MCP/scripting when only
     Photoshop is present—while being candid about batch RAW trade-offs. Never
     silently install software or MCP servers; recommend options and let the
     user decide.
  3. **Open-source fallback**: if no pro photo software is available (or the
     user wants fully headless batch RAW developing), recommend Darktable
     (`darktable-mcp` or `darktable-cli`).
  Once the user confirms which editor, film-emulation tool, clutter tool, and
  directories to use, **save them to `env.md` (never modify `SKILL.md`)**.
- When a film look is selected, check for installed film presets, plugins, or
  LUTs first—or offer guided installation from the **SpektraFilm-first** ladder
  in [references/tool-backends.md](./references/tool-backends.md) (always get
  explicit user confirmation before downloading or installing anything).
- Lock framing first: straighten horizons/verticals and finalize crop before
  color grading (for tight geometry, `photo_kit.py sheet --mode grid` overlays
  a 10% normalized coordinate grid).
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
  compare`) and evaluate against both the **original** and the **agreed
  reference**.
- Check core failure modes: clipped highlights, crushed dead blacks without
  Zone II-III texture (unless intentionally stylized), unnatural casts on skin,
  sky, or water, black corners after rotation, and degraded subject sharpness.
- If subagents are available, run a fresh-eyes visual review pass to counter
  editor's blindness.
- **Human Gate 3:** Present the comparison, note any recommended pixel-level
  touch-ups (with normalized `0.0-1.0` coordinates if handing off a lossless
  master to Photoshop), iterate if requested, or finalize requested export
  formats (use `photo_kit.py deliver` for color-managed sRGB, GPS-stripped,
  size-capped web/social exports) and tidy temporary previews. When the user
  gives clear taste feedback or approves a standout export, consult
  [references/taste-profile.md](./references/taste-profile.md) and offer to
  merge 1–2 concise rules or a golden anchor into `taste.md` (with approval).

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
python "<skill_dir>/scripts/photo_kit.py" inspect <full_res_raw_or_img> --out <dir>
python "<skill_dir>/scripts/photo_kit.py" sheet <inputs...> --out <file.jpg> --mode contact|compare|grid
python "<skill_dir>/scripts/photo_kit.py" deliver <inputs...> --out <dir> --max-size 2048 --max-mb 5
```

Use `--help` on any subcommand for options. If Python or Pillow/numpy is
unavailable, fall back cleanly to whatever native tools the environment
provides.

## Persistent User Config (Read-Only Skill)

**Never edit `SKILL.md`** for machine paths or personal taste—keeping it
read-only avoids merge conflicts on upgrades. Store two files externally:

- `env.md` — local editor/MCP, film/clutter tools & dirs ([references/tool-backends.md](./references/tool-backends.md)).
- `taste.md` — anti-patterns, defaults, genre notes & anchors ([references/taste-profile.md](./references/taste-profile.md)).

- **Global tier:** `~/.config/photo-darkroom/` (`env.md`, `taste.md`)
- **Project override:** `<workspace>/.photo-darkroom/` (`env.md`, `taste.md`)

Load global first and overlay project-level entries. Save to
`<workspace>/.photo-darkroom/` for project-scoped installs, or
`~/.config/photo-darkroom/` for global installs (fall back to the workspace if
`$HOME/.config/` is blocked by a sandbox).
