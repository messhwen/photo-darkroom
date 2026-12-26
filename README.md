<div align="center">

# photo-darkroom

**An end-to-end, cross-agent photography workflow skill for culling, visual reference alignment, non-destructive RAW developing, film emulation, and pixel-level QA.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Spec: Agent Skills](https://img.shields.io/badge/Spec-agentskills.io-4c8bf5.svg)](https://agentskills.io)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](https://www.python.org/)

**English** | [简体中文](./README.zh-CN.md)

</div>

---

`photo-darkroom` follows the open [Agent Skills (`agentskills.io`)](https://agentskills.io) specification and works with **Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, and any coding or general agent that supports `SKILL.md`.

## Workflow

Users can run the full pipeline or jump directly into any stage. The agent proceeds autonomously on low-risk steps and pauses only for high-impact creative decisions (confirming keepers, open look/crop choices, heavy retouching, or final sign-off).

```mermaid
flowchart LR
    A["Stage 1: Curate<br/>EXIF scan, contact sheets, 1:1 focus"] --> G1{"Keepers<br/>confirm"}
    G1 --> B["Stage 2a: Align<br/>Level check + refs / A-B looks"]
    B --> G2{"Open look or<br/>crop confirm"}
    G2 --> C["Stage 2b: Grade<br/>Non-destructive RAW + finishing"]
    C --> D["Stage 3: Review<br/>Before/After + 5-point QA (optional blind pass)"]
    D --> G3{"Sign-off<br/>& deliver"}
```

## Showcase

Real camera RAW (`.NEF`) originals vs. non-destructive graded exports produced with `photo-darkroom`:

<p align="center">
  <img src="./assets/before-after-showcase.jpg" alt="Photo Darkroom Before and After Showcase" width="100%" />
</p>

## Key Features

- **Immutable originals & truly non-destructive edits**: Never overwrites camera files; preserves real editable recipes (`.xmp`, Darktable history/styles, or native Photoshop Adjustment Layers + masks). Rejects fake raster-diff PSDs, destructive `flatten()`, and silent package installs.
- **Reference-first visual alignment & locked geometry**: Reads real lighting physics, verifies horizon/vertical alignment before heavy grading (`sheet --mode level` assists on near-horizontal lines), defaults to the native aspect ratio, and aligns via 2–3 real visual references or quick A/B preview looks.
- **Local-tool first & flexible routing**: Detects and reuses what is already installed—Lightroom Classic, Capture One, Darktable, Photoshop, or a Darktable RAW -> Photoshop finishing handoff when complex local retouching is needed—with scripted Python/OpenCV pixel fallbacks reserved for explicit opt-in only.
- **Adaptive film emulation**: Reuses installed film modules, `.dtstyle`/`.xmp` presets, or `.cube` 3D LUTs first (such as Darktable's `spektrafilm` or Photoshop `Color Lookup`), calibrating against a clean digital baseline.
- **Pixel-level QA & optional blind review**: Combines `1:1` Before/After sharpness and shadow-cast inspection with a 5-point pixel audit, optional clean-context blind review for hero/heavy edits, and a `5×20` rubric for ranking folders of exports.
- **Read-only skill with external two-tier config**: Machine facts (`tools.md`) and evolving aesthetics (`taste.md`) live outside `SKILL.md` so `git pull` upgrades never collide with personal settings.
- **Deterministic stdlib-friendly helpers**: Ships zero-dependency metadata/XMP tooling (`photo_meta.py`) and optional visual QA/delivery tooling (`photo_kit.py`).

## Quick Start

After [installing](#installation), invoke the skill naturally in your agent:

- **Full loop**: *"Cull `./raws`, suggest film/cinema color references for the keepers, grade them non-destructively, and run a blind review before export."*
- **Curate only**: *"Scan `./shoot`, build contact sheets, verify 1:1 focus on burst winners, and help me pick S/A keepers."*
- **Grade only**: *"Check horizon tilt on `DSC_0042.NEF`, find 3 visual references matching its dusk lighting, and wait for my choice before editing."*
- **Review only**: *"Run a 5-point blind QA audit on `./exports` against the original RAWs, or score the whole folder with the 5×20 rubric."*

## Installation

Keep one canonical clone (e.g., `D:\project\photo-darkroom` or `~/projects/photo-darkroom`) and link it at either **project scope** or **global scope** so updates stay in sync.

### Project-Level (Recommended for Isolated Photo Workspaces)

Link into `<workspace>/.agents/skills/photo-darkroom` so the skill activates only inside that workspace:

**Windows — CMD (no admin required with `/J`):**

```cmd
mkdir "D:\photo-studio\.agents\skills"
mklink /J "D:\photo-studio\.agents\skills\photo-darkroom" "D:\project\photo-darkroom"
```

**Windows — PowerShell (no admin required with `Junction`):**

```powershell
New-Item -ItemType Directory -Force "D:\photo-studio\.agents\skills" | Out-Null
New-Item -ItemType Junction -Path "D:\photo-studio\.agents\skills\photo-darkroom" -Target "D:\project\photo-darkroom"
```

**macOS / Linux:**

```bash
mkdir -p ~/photo-studio/.agents/skills
ln -s ~/projects/photo-darkroom ~/photo-studio/.agents/skills/photo-darkroom
```

### Global-Level

**Windows — CMD:**

```cmd
mkdir "%USERPROFILE%\.gemini\config\skills" "%USERPROFILE%\.claude\skills" "%USERPROFILE%\.codex\skills"
mklink /J "%USERPROFILE%\.gemini\config\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.claude\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.codex\skills\photo-darkroom" "D:\project\photo-darkroom"
```

**Windows — PowerShell:**

```powershell
foreach ($dir in @("$env:USERPROFILE\.gemini\config\skills", "$env:USERPROFILE\.claude\skills", "$env:USERPROFILE\.codex\skills")) {
    New-Item -ItemType Directory -Force $dir | Out-Null
    New-Item -ItemType Junction -Path "$dir\photo-darkroom" -Target "D:\project\photo-darkroom"
}
```

**macOS / Linux:**

```bash
ln -s ~/projects/photo-darkroom ~/.gemini/config/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.claude/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.codex/skills/photo-darkroom
```

## Repository Layout

```text
photo-darkroom/
├── README.md                       # Default documentation (English)
├── README.zh-CN.md                 # Documentation (Simplified Chinese)
├── SKILL.md                        # Read-only 3-stage orchestration & invariants
├── LICENSE                         # MIT License
├── .gitattributes                  # Enforces LF line endings across OSes
├── assets/
│   └── before-after-showcase.jpg   # Promotional Before/After RAW vs. graded showcase
├── references/                     # On-demand guides loaded per stage
│   ├── curation-taste.md           # Genre-adaptive aesthetic rubric & 5x20 scoring
│   ├── reference-sources.md        # Look alignment options & open craft archives
│   ├── tool-backends.md            # Backend pitfalls, film emulation & clutter tiers
│   └── config.md                   # External tools.md / taste.md rules & templates
├── scripts/
│   ├── _raw_common.py              # Shared stdlib TIFF/EXIF helpers & constants
│   ├── photo_meta.py               # Pure-stdlib EXIF scan, safe collect & XMP read/merge
│   └── photo_kit.py                # Preview, 1:1 inspect, contact/compare/grid/level & deliver
└── tests/
    └── test_scripts.py             # End-to-end CLI regression suite (unittest)
```

## Persistent Config (`tools.md` & `taste.md`)

`SKILL.md` stays strictly read-only. Local configuration and temporary artifacts live in a two-tier external layout:

```text
~/.config/photo-darkroom/     # Global user defaults (for global installs)
├── tools.md                  # Editor/MCP, film/clutter tools, search route & dirs
└── taste.md                  # Anti-patterns, defaults, genre notes & golden anchors

<workspace>/.photo-darkroom/  # Project-level install or client override
├── tools.md
├── taste.md
└── _work/<stem>/             # Auto-cleaned per-photo intermediates
```

Global settings load first; project-level files overlay them when present.

## Optional Helper Scripts

Scripts are optional and require **Python 3.9+**. Always invoke them from `<skill_dir>/scripts/`.

### `scripts/photo_meta.py` (Zero Dependencies)

```bash
# Scan EXIF metadata, RAW/JPG pairs, bursts, and scene clusters
python scripts/photo_meta.py scan ./raws --burst-sec 3 --scene-min 15

# Safely copy selected keepers (+ sibling .xmp) without touching originals
python scripts/photo_meta.py collect --src ./raws --out ./selected --names DSC_001,DSC_002 --prefer-raw

# Read or non-destructively merge-write Adobe .xmp ratings & CRS parameters
python scripts/photo_meta.py xmp write ./selected/DSC_001.NEF --tier S --exposure +0.3
python scripts/photo_meta.py xmp read ./selected
```

### `scripts/photo_kit.py`

`preview` uses the Python standard library alone (TIFF-based RAWs such as `.NEF`, `.ARW`, `.CR2`, `.DNG`). `inspect`, `sheet`, and `deliver` require `Pillow` (plus `numpy` for fast sharpness, tilt estimation, and percentile stats).

```bash
# Extract embedded camera JPEG previews from RAW files
python scripts/photo_kit.py preview ./raws --out ./_previews --max-size 1600

# Build 1:1 sharpness, exposure, shadow-cast & Before/After cards (pass FULL-RES/RAW)
python scripts/photo_kit.py inspect ./exports/IMG_001.jpg --out ./_inspect --compare ./raws/IMG_001.NEF

# Build contact sheets, 2x2 moodboards, 10% crop grids, or horizon level guides
python scripts/photo_kit.py sheet ./_previews --out ./_work/contact.jpg --mode contact --cols 4
python scripts/photo_kit.py sheet orig.jpg ref1.jpg ref2.jpg ref3.jpg --out ./_work/moodboard.jpg --mode compare --cols 2
python scripts/photo_kit.py sheet hero.jpg --out ./_work/grid.jpg --mode grid
python scripts/photo_kit.py sheet hero.NEF --out ./_work/level.jpg --mode level

# Export color-managed sRGB, GPS-stripped, QA-checked delivery copies (4:4:4 at quality >= 95)
python scripts/photo_kit.py deliver ./exports --out ./delivery --max-size 2048 --max-mb 5 --sharpen
```

Run `<script> <subcommand> --help` for the full option reference.

## Requirements & Compatibility

| Component | Requirement |
| :--- | :--- |
| Agent host | Any agent supporting `SKILL.md` (Antigravity, Claude Code, Codex, Cursor, etc.) |
| Editing backends | Photoshop, Lightroom Classic, Capture One, Darktable, or standalone SpektraFilm |
| `photo_meta.py` | Python 3.9+ (stdlib only) |
| `photo_kit.py` | Python 3.9+; `Pillow` & `numpy` needed for `inspect`, `sheet`, `deliver` |

## Contributing

Issues and pull requests are welcome. Please keep `LF` line endings (enforced by `.gitattributes`), keep `SKILL.md` free of machine-specific paths or personal taste rules, and verify helper script changes with `python -m unittest discover -s tests`.

## License

Licensed under the [MIT License](./LICENSE).
