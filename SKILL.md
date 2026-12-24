---
name: photo-darkroom
description: >-
  End-to-end photography culling, reference-aligned color grading, retouching,
  and visual QA workflow for RAW and JPEG shoots. Use when the user wants to
  cull or shortlist photos, search visual style/color references before grading,
  develop RAW files or retouch images (via Photoshop, Lightroom, Capture One,
  or Darktable), or review edited photos before export.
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
  multi-lens aesthetic rubric, defect boundaries, and tiering scale.
- If inputs are camera RAW files (`.NEF`, `.ARW`, `.CR2`, `.CR3`, `.RAF`,
  `.DNG`, `.ORF`, `.RW2`), extract embedded camera previews first (optional
  helper: `scripts/photo_kit.py preview`) so images can be viewed quickly.
- For large shoots, assemble numbered contact sheets (`photo_kit.py sheet`)
  rather than loading dozens of full images into the main context. If your
  runtime supports parallel subagents, delegate bulk sheet scanning and `1:1`
  focus checks to read-only visual subagents returning concise structured text.
- Run `1:1` sharpness and exposure inspection (`photo_kit.py inspect`) on
  finalist candidates and close burst pairs.
- **Human Gate 1:** Present a concise tiered shortlist (with crop/retouch notes
  and promising sequence/diptych pairings) and let the user confirm final
  keepers before moving on.

## Stage 2: Grade & Retouch (修图)

### 2a. Reference-First Visual Alignment

Skip this step if the user already provided a reference photo or explicitly
specified a preset/style.

- First examine the selected photo(s)' actual lighting physics (direction,
  contrast, weather, time of day, dynamic range) so suggestions stay physically
  plausible.
- Load [references/reference-sources.md](./references/reference-sources.md) and
  search high-craft cinema, photography, and fine-art archives for **2-4
  distinct, real (non-AI-slop) directions**.
  - For a batch of photos, group by lighting/scene cluster and align once per
    cluster rather than stopping on every frame.
- Present **direct clickable reference links** alongside a crisp breakdown of
  each direction's tone curve, color separation, mood, and fit for the shot.
- **Human Gate 2:** Wait for the user to choose a direction (or blend elements,
  or supply their own reference) before applying edits.

### 2b. Backend-Adaptive Execution

- Load [references/tool-backends.md](./references/tool-backends.md) and probe
  the local environment in priority order:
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
- Lock framing first: straighten horizons/verticals and finalize crop before
  color grading (for tight geometry, `photo_kit.py sheet --mode grid` overlays
  a 10% normalized coordinate grid).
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
  formats and tidy temporary previews.

## Optional Deterministic Helper (`scripts/photo_kit.py`)

`scripts/photo_kit.py` is a small, cross-platform CLI helper for the mechanical
tasks models often fumble when rewriting ad hoc:

```bash
python scripts/photo_kit.py preview <raw_or_dir> --out <dir>
python scripts/photo_kit.py inspect <img1> [img2 ...] --out <dir>
python scripts/photo_kit.py sheet <inputs...> --out <file.jpg> --mode contact|compare|grid
```

Use `--help` for options. If Python or Pillow/numpy is unavailable, fall back
cleanly to whatever native tools the environment provides.
