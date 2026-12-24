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
  only the hard invariants where agents reliably fail (immutable originals,
  `1:1` sharpness checks, visual alignment before grading, pixel-level review).
- **Local-tool first & persistent setup**: Probe and use what the photographer
  already has (Lightroom Classic, Photoshop + `.xmp`, Capture One, or connected
  MCPs) before falling back to open-source Darktable. After first-run
  confirmation, the chosen editor, film tool, and working directories are saved
  into `## Local Environment` inside `SKILL.md` so future sessions skip setup
  *(keep those fields blank before committing to a public repository)*.
- **SpektraFilm-first film emulation**: Supports native Darktable `spektrafilm`
  modules, standalone headless CLIs (`spektrafilm-rs` / `spektrafilm-lut`), and
  zero-compile Photoshop/Lightroom `.cube` LUT & `.xmp` preset bridges
  (`OpenSourceLuts`, `EmulsionPresets`, `t3mujinpack`).

## Repository Layout

```text
photo-darkroom/
├── SKILL.md                        # Core 3-stage orchestration, invariants & Local Environment
├── LICENSE                         # MIT License
├── .gitattributes                  # Enforces LF line endings across OSes
├── references/                     # Loaded on demand per stage
│   ├── curation-taste.md           # Multi-lens aesthetic & culling rubric
│   ├── reference-sources.md        # Curated cinema/photography/museum sites
│   └── tool-backends.md            # PS/LrC/C1/Darktable & SpektraFilm playbooks
└── scripts/
    └── photo_kit.py                # Optional cross-platform helper CLI
```

## Installation (Cross-Agent)

Keep one canonical clone (e.g. `D:\project\photo-darkroom` or
`~/projects/photo-darkroom`) and link it into your agents' global skills
directory so updates stay in sync.

### Windows (PowerShell / CMD — no admin required with `/J`)

```cmd
mklink /J "%USERPROFILE%\.gemini\config\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.claude\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.codex\skills\photo-darkroom" "D:\project\photo-darkroom"
```

### macOS / Linux

```bash
ln -s ~/projects/photo-darkroom ~/.gemini/config/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.claude/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.codex/skills/photo-darkroom
```

## Optional Helper Script (`scripts/photo_kit.py`)

Requires Python 3.9+. `preview` works with the Python standard library alone
(for TIFF-based RAWs like NEF/ARW/CR2/DNG); `inspect` and `sheet` require
`Pillow` (and `numpy` for fast sharpness/percentile stats).

```bash
# Extract embedded camera JPEG previews from RAW files
python scripts/photo_kit.py preview ./raws --out ./_previews --max-size 1600

# Build 1:1 pixel sharpness & exposure inspection cards
python scripts/photo_kit.py inspect ./_previews/IMG_001.jpg --out ./_inspect

# Build a numbered contact sheet, Before/After comparison, or 10% crop grid
python scripts/photo_kit.py sheet ./_previews --out ./_work/contact.jpg --mode contact --cols 4
python scripts/photo_kit.py sheet before.jpg after.jpg --out ./_work/compare.jpg --mode compare
python scripts/photo_kit.py sheet hero.jpg --out ./_work/grid.jpg --mode grid
```

## License

MIT — see [LICENSE](./LICENSE).
