# Personal Aesthetic Profile (`taste.md`)

Store durable visual preferences **outside the skill repo** so upgrades never
conflict and personal taste travels across projects.

- **Global user file** (default for global installs): `~/.config/photo-darkroom/taste.md`
- **Project override** (used inside a dedicated workspace or client brief):
  `<workspace>/.photo-darkroom/taste.md`
- **Merge rule**: Load global first, then overlay project-level entries so
  one-off commercial briefs never pollute long-term personal taste.

## 1. Four High-Signal Dimensions

Avoid vague labels ("cinematic", "clean vibes"). Capture concrete, actionable
signals across four compact sections (keep the whole file under ~80 lines):

1. **Hard Anti-Patterns (Never Do)** — The highest-signal preferences: what
   immediately ruins a photo for this photographer (e.g., plastic skin retouch,
   teal-and-orange clichés, magenta clouds, muddy HDR shadow lifts).
2. **Global Visual Defaults** — Cross-genre baseline: tonal floor (deep velvet
   blacks vs lifted matte), highlight roll-off, color saturation restraint,
   warm/cool bias, digital clean vs subtle grain/halation, and curation strictness.
3. **Per-Genre Preferences** — Short table separating distinct shooting styles
   (e.g., landscape vs street vs portrait). Populate only from real confirmed
   shoots—never invent defaults ahead of time.
4. **Verified Golden Anchors** — 3–8 concrete URLs or beloved finished exports,
   each with a 1-line note explaining *what* works (tone, color split, mood).
   One real anchor communicates more than a paragraph of adjectives.

## 2. Usage & Evolution Rules

1. **Use across stages without locking into an echo chamber**:
   - **Stage 1 (Curate)**: Weight ranking gently by curation bias (minimalism,
     decisive moment, texture, strictness).
   - **Stage 2a (Reference Alignment)**: Filter out hard anti-patterns and
     anchor searches on matching genre notes and golden anchors—while keeping
     **1 exploratory direction** outside the comfort zone.
   - **Stage 2b (Grade)**: Default to the user's preferred shadow density,
     color restraint, and grain/texture baseline unless the brief overrides it.
2. **Auto-merge on Stage 3 sign-off & report the diff**: When the user signs
   off on a finished export and the session surfaced clear taste signals
   (explicit preferences, repeated style corrections, or a standout approved
   export), automatically merge 1–2 concise rules or a golden anchor into
   `taste.md` and display the exact diff/additions at the end of the delivery
   reply so the user can tweak or revert them effortlessly. Do not write
   one-off experimental requests into long-term defaults.
3. **Merge & replace, never append a diary**: Overwrite outdated preferences
   instead of piling up dated logs so the profile stays crisp and current.

## 3. Starter Template (`taste.md`)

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
