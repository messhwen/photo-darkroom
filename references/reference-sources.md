# Visual Reference Sources & Look Alignment

Use this guide during Stage 2a to find authentic, high-craft visual references
before touching any editing sliders.

## 1. Matching Strategy (Before Searching)

1. **Respect the photo's real light**: Identify light direction, softness,
   weather, time of day, and scene palette first. Never pitch a golden-hour
   reference for flat overcast fog unless the user explicitly asks for heavy
   mood transformation.
2. **Query real craft, not generic wallpaper**: Use targeted `site:` searches
   against the curated archives below. Avoid Pinterest login walls, watermarked
   stock previews (Shutterstock, Getty previews), and unattributed AI-generated
   images.
3. **Cluster batches**: For multi-photo sets, group shots by shared lighting
   and subject mood (e.g., overcast water, harsh sunlit peaks, night street)
   and align 1 reference set per cluster.
4. **Search fallback ladder (avoid repeated tool errors)**:
   - Follow any saved `Reference search route` in `tools.md` first.
   - Otherwise try in order: **(a)** built-in web search tool -> **(b)** local /
     in-app browser search -> **(c)** search-engine-free open archives & JSON
     APIs (Wikimedia Commons Featured Pictures, Met Museum API, ArtIC API,
     Smithsonian Open Access).
   - If a search tool consistently fails (e.g., HTTP 404 or blocked), record
     the working fallback route in `tools.md` immediately and mention it in one
     line so future sessions skip broken endpoints.

## 2. Curated Reference Directory

### Cinema Stills & Color Grading

| Site | Best For | Search Tip |
| :--- | :--- | :--- |
| `film-grab.com` | Master cinema frames, director/DP color scripts, organic film palettes | `site:film-grab.com <film or mood>` (free, no login, clean full frames) |
| `shot.cafe` | Granular lighting/weather/practical-light tags + RGB parade color analysis | Search by lighting condition (`overcast`, `tungsten`, `blue hour`, `mist`) |
| `screenmusings.org` | Clean, high-impact cinematic color & composition stills | `site:screenmusings.org <film or color>` |
| `flim.ai` | Searching cinema/commercial frames by palette, emotion, or framing | Useful when looking for a specific color mood *(may occasionally prompt login; prefer `film-grab.com` / `shot.cafe` first)* |

### Documentary, Street, Landscape & Film Photography

| Site | Best For | Search Tip |
| :--- | :--- | :--- |
| `magnumphotos.com` | Documentary, street, humanist color & B&W restraint | `site:magnumphotos.com <photographer or theme>` |
| `lfi-online.de` | Curated Leica gallery: minimalist B&W, street, atmospheric landscape | Great for clean, restrained contrast and timeless color |
| `lensculture.com` / `worldpressphoto.org` | Contemporary editorial, portrait, and visual storytelling | Useful for modern natural-skin-tone & documentary color references |
| `1x.com` / `nationalgeographic.com` | High-bar landscape, wildlife, and natural-light color separation | Good anchor for dramatic yet physically grounded nature light *(NatGeo may occasionally show a paywall)* |
| Fine-art landscape / wildlife portfolios | Master landscape & wildlife tonal separation, authentic seasonal color | Query photographer portfolio/print galleries (`<subject/location> fine art landscape photography prints photographer`) rather than generic travel blogs |
| `commons.wikimedia.org` (`Commons:Featured_pictures`) | High-craft CC landscape, architecture & nature photography | Directly browsable/queryable without a web-search API |
| `lomography.com/films` | Real-world sample photos filtered by actual film stock | Look up specific stocks (`Portra 400`, `Vision3 500T`, `Tri-X`, `Velvia`) |

### Fine Art & Museum Open-Access (Lighting, Color Harmony & Composition)

| Site | Best For | Search Tip |
| :--- | :--- | :--- |
| `metmuseum.org/art/collection` | CC0 Western paintings & Song/Yuan Chinese landscapes | Ideal for classical tonal balance and Eastern ink/mist composition; open JSON API: `collectionapi.metmuseum.org/public/collection/v1/search` |
| `americanart.si.edu` | Romantic & tonalist landscapes (Bierstadt, Kensett, Hudson River School) | Clean CC0 open-access art with direct high-res delivery URLs |
| `rijksmuseum.nl/en/rijksstudio` | Dutch Golden Age chiaroscuro (Rembrandt, Vermeer) | Gold standard for dark-ground illumination and warm-vs-cool falloff |
| `nga.gov` / `artic.edu` | Impressionist color harmony, atmospheric light (Turner, Monet, Hopper) | Strong for subtle color temperature shifts without oversaturation; ArtIC open JSON API: `api.artic.edu/api/v1/artworks/search` |
| `dpm.org.cn` / `theme.npm.edu.tw` | Classic Eastern blue-green landscape & negative-space composition | Helpful for misty lakes, mountains, and quiet minimal framing |
| `wikiart.org` | Quick lookup by painter, movement, or mood | Fast entry point when referencing a painting style or palette |

## 3. Presenting Directions to the User

Offer **2-4 genuinely distinct directions** (not 4 minor variations of the same
look). Mix craft domains to fit the genre—combining **matching-light
photography + film/cinema + (for landscape, still-life, or atmospheric work) at
least 1 classical painting** rather than homogeneous results from a single site.

- **Visual moodboard first**: Save downloaded references alongside the original
  preview into a compact comparison collage under
  `<workspace>/.photo-darkroom/_work/<stem>/` and show it inline (optionally
  add a lightweight local HTML gallery when showing `>=3` verified references
  or when requested).
- For each option provide:
  - **Direct clickable link** (verified accessible, matching the scene's light)
  - **Source / Photographer / Film / Painter**
  - **Tone & Contrast**: black/white floor, highlight roll-off, contrast hardness
  - **Color Separation**: dominant hue restraint, shadow vs highlight temperature
  - **Fit for This Shot**: 1 sentence on how it maps onto the user's photo
- Explicitly invite the user to pick one direction, specify a **weighted blend**
  (e.g., `A 60% + B 40%`), or paste their own reference.

## 4. Translating the Chosen Reference into Edits

Never blindly match average RGB values. Deconstruct the winning reference into
five controllable dimensions and adapt them to the user's photo:

1. **Framing & Aspect Ratio**: breathing room, visual weight, wide vs tall crop.
2. **Tonal Distribution**: shadow density (lifted matte vs deep velvet),
   midtone brightness, highlight roll-off.
3. **Color Hierarchy**: 2-3 restrained dominant hues; which hues step back
   (desaturated/shifted) so the anchor stands forward.
4. **Shadow/Highlight Split**: cool vs warm separation across luminance zones.
5. **Micro-Texture**: crisp modern clarity vs subtle softness, halation, or
   organic grain.
