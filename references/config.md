# External Config (`tools.md` & `taste.md`)

Keep `SKILL.md` strictly read-only so upgrades never conflict. Store local
machine facts and personal aesthetics outside the skill repository in a
two-tier layout:

- **Global defaults**: `~/.config/photo-darkroom/` (`%USERPROFILE%\.config\photo-darkroom\` on Windows) (`tools.md`, `taste.md`)
- **Project override**: `<workspace>/.photo-darkroom/` (`tools.md`, `taste.md`)

Load global first, then overlay project-level entries so client briefs or
one-off shoots never pollute long-term defaults. Save to the project path for
project-scoped installs, or the global path for global installs (falling back
to the workspace if `$HOME/.config/` is blocked by a sandbox).

## 1. `tools.md` — Local Environment Cache

Auto-sync objective machine facts when they change (moved editor path, broken
search route, MCP quirk) and mention the update briefly. Still ask before
installing new software, MCPs, or packages.

```markdown
# Photo Darkroom — Local Tools & Workspace

- Primary editor / MCP: (unset)
- Film emulation tool / presets dir: (unset)
- Clutter removal tool: (unset)
- Reference search route: (unset)
- Preferred photo workspace / export dirs: (unset)
- Machine & UI notes: (unset)
```

## 2. `taste.md` — Personal Aesthetic Profile

Capture concrete, actionable preferences rather than vague adjectives ("clean
vibes", "cinematic") and keep the whole file under ~80 lines:

- **Update conservatively**: Only propose or merge updates when clear, durable
  taste signals appear (explicit feedback, repeated corrections, or a standout
  approved export)—never write one-off experimental requests into global
  defaults. Always show exact changes so the user can adjust or revert.
- **Merge & replace**: Overwrite stale preferences rather than appending a
  dated log.
- **Avoid echo chambers**: Filter out hard anti-patterns during Stage 2a, while
  still leaving room for at least one fresh exploratory direction.

```markdown
# Photo Darkroom — Aesthetic Profile

## Hard Anti-Patterns (Never Do)
- (none yet)

## Global Visual Defaults
- Tonal floor & highlights: (unset)
- Color restraint & temperature: (unset)
- Texture (clean digital vs grain/halation): (unset)
- Curation bias: (unset)

## Per-Genre Preferences
| Genre | Tone & Color | Film / Digital Baseline | Notes |
| :--- | :--- | :--- | :--- |
| (add after confirmed shoots) | | | |

## Verified Golden Anchors
- (add URL or finished export path + 1-line reason)
```
