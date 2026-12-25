# photo-darkroom

A cross-agent, minimalist photography workflow skill following the open
[Agent Skills (`agentskills.io`)](https://agentskills.io) specification. Works
with **Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, and any
agent supporting `SKILL.md`.

## Philosophy

- **Three clear stages**: **Curate (选图) -> Grade (修图) -> Review (审核)**,
  with human sign-off at each creative gate.
- **Visual reference first**: Before touching editing sliders, the agent reads
  the photo's real light, searches curated cinema/photography/fine-art archives
  for authentic reference directions, and aligns visually with the photographer.
- **High-agency, minimal constraints**: Trust frontier model judgment; enforce
  only the hard invariants where agents reliably fail (immutable & genuinely
  non-destructive edits, `1:1` sharpness checks, locked geometry & visual
  alignment before grading, pixel-level review).
- **Local-tool first & dual-engine ready**: Probe and use what the
  photographer already has (Lightroom Classic, Capture One, Darktable +
  Photoshop dual-engine synergy, or Photoshop + `.xmp`) before recommending
  installs. Confirmed machine tools (`tools.md`) and personal aesthetics
  (`taste.md`) are stored **outside `SKILL.md`** using a two-tier layout so
  skill updates never conflict.
- **SpektraFilm-first film emulation**: Supports native Darktable `spektrafilm`
  modules, standalone headless CLIs (`spektrafilm-rs` / `spektrafilm-lut`), and
  zero-compile Photoshop/Lightroom `.cube` LUT & `.xmp` preset bridges
  (`OpenSourceLuts`, `EmulsionPresets`, `t3mujinpack`).

## Repository Layout

```text
photo-darkroom/
├── SKILL.md                        # Read-only 3-stage orchestration & invariants
├── LICENSE                         # MIT License
├── .gitattributes                  # Enforces LF line endings across OSes
├── references/                     # Loaded on demand per stage
│   ├── curation-taste.md           # Multi-lens aesthetic & culling rubric
│   ├── reference-sources.md        # Curated cinema/photography/museum sites
│   ├── taste-profile.md            # External taste.md format, rules & template
│   └── tool-backends.md            # PS/LrC/C1/Darktable, SpektraFilm & clutter removal
└── scripts/
    ├── photo_meta.py               # Pure-stdlib EXIF scan, safe collect & XMP read/merge
    └── photo_kit.py                # Preview, 1:1 inspect, contact/compare/grid/level & deliver
```

## Installation (Cross-Agent)

Keep one canonical clone (e.g. `D:\project\photo-darkroom` or
`~/projects/photo-darkroom`) and link it either at **project scope** or
**global scope** so updates stay in sync.

### Project-Level (Recommended for Isolated Photo Workspaces)

Link into `<project>\.agents\skills\photo-darkroom` so the skill activates only
inside that workspace:

```cmd
mkdir "D:\photo-studio\.agents\skills"
mklink /J "D:\photo-studio\.agents\skills\photo-darkroom" "D:\project\photo-darkroom"
```

```bash
mkdir -p ~/photo-studio/.agents/skills
ln -s ~/projects/photo-darkroom ~/photo-studio/.agents/skills/photo-darkroom
```

### Global-Level

#### Windows (PowerShell / CMD — no admin required with `/J`)

```cmd
mklink /J "%USERPROFILE%\.gemini\config\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.claude\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.codex\skills\photo-darkroom" "D:\project\photo-darkroom"
```

#### macOS / Linux

```bash
ln -s ~/projects/photo-darkroom ~/.gemini/config/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.claude/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.codex/skills/photo-darkroom
```

## Persistent Config (`tools.md` & `taste.md`)

`SKILL.md` stays strictly read-only so `git pull` upgrades never collide with
personal settings. Both files share the same two-tier layout:

```text
~/.config/photo-darkroom/     # Global user defaults (for global installs)
├── tools.md                  # Editor/MCP, film/clutter tools, search route, dirs
└── taste.md                  # Personal anti-patterns, defaults, genre notes, anchors

<workspace>/.photo-darkroom/  # Project-level install or client override
├── tools.md
├── taste.md
└── _work/<stem>/             # Auto-cleaned per-photo intermediates
```

Global settings load first; project-level files overlay them when present.

## Optional Helper Scripts

Requires Python 3.9+.

- **`scripts/photo_meta.py`** — zero third-party dependencies:

```bash
# Scan EXIF metadata, RAW/JPG pairs, bursts, and scene clusters
python scripts/photo_meta.py scan ./raws --burst-sec 3 --scene-min 15

# Safely copy selected keepers (+ sibling .xmp) without touching originals
python scripts/photo_meta.py collect --src ./raws --out ./selected --names DSC_001,DSC_002 --prefer-raw

# Read or non-destructively merge-write Adobe .xmp ratings & CRS parameters
python scripts/photo_meta.py xmp write ./selected/DSC_001.NEF --tier S --exposure +0.3
python scripts/photo_meta.py xmp read ./selected
```

- **`scripts/photo_kit.py`** — `preview` works with the Python standard
  library alone (TIFF-based RAWs like NEF/ARW/CR2/DNG); `inspect`, `sheet`, and
  `deliver` require `Pillow` (and `numpy` for fast sharpness/percentile stats):

```bash
# Extract embedded camera JPEG previews from RAW files
python scripts/photo_kit.py preview ./raws --out ./_previews --max-size 1600

# Build 1:1 sharpness, exposure, shadow-cast & optional Before/After cards (pass FULL-RES/RAW)
python scripts/photo_kit.py inspect ./exports/IMG_001.jpg --out ./_inspect --compare ./raws/IMG_001.NEF

# Build contact sheets, strip/2x2 comparisons, 10% crop grids, or horizon level guides
python scripts/photo_kit.py sheet ./_previews --out ./_work/contact.jpg --mode contact --cols 4
python scripts/photo_kit.py sheet orig.jpg ref1.jpg ref2.jpg ref3.jpg --out ./_work/moodboard.jpg --mode compare --cols 2
python scripts/photo_kit.py sheet hero.jpg --out ./_work/grid.jpg --mode grid
python scripts/photo_kit.py sheet hero.NEF --out ./_work/level.jpg --mode level

# Export color-managed sRGB, GPS-stripped, QA-checked delivery copies (4:4:4 at quality>=95)
python scripts/photo_kit.py deliver ./exports --out ./delivery --max-size 2048 --max-mb 5 --sharpen
```

## License

MIT — see [LICENSE](./LICENSE).
