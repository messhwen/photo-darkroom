# Visual Reference & Look Alignment

Use during Stage 2a when the visual direction is not yet settled.

## 1. Two Ways to Align

Choose whichever gets the photographer to a confident decision faster:

- **Curated real references**: Find **2–3 genuinely distinct, real** examples
  matching the shot's lighting physics (e.g., mix cinema, photography/film
  stock, or classical painting where it genuinely fits the scene). Present
  direct clickable links (plus a compact comparison collage when helpful) with
  a brief note on tone, color split, and fit.
- **Direct A/B preview looks**: When a fast non-destructive engine is ready,
  render 2–3 lightweight preview grades on the user's actual photo so they can
  judge real pixels immediately.

Invite a single pick, a weighted blend (e.g., `A 60% + B 40%`), or a
user-supplied reference. For multi-photo sets, cluster by lighting/scene and
align once per cluster.

## 2. Matching & Source Hygiene

- **Respect real light first**: Match light direction, softness, weather, and
  dynamic range. Do not pitch golden-hour warmth for overcast fog unless heavy
  mood transformation is requested.
- **Avoid junk sources**: Skip Pinterest login walls, watermarked stock
  previews, and unattributed AI-generated images.
- **Direct curated reference directory** (query these URLs directly via `site:` or open APIs instead of broad web searches):

| Category | Site & Direct URL | Best For & Quick Access |
| :--- | :--- | :--- |
| **Photography** | [Magnum Photos](https://www.magnumphotos.com/) | Documentary, street, humanist color & B&W (`site:magnumphotos.com <theme>`) |
| **Photography** | [LFI Gallery](https://lfi-online.de/en/gallery) | Curated Leica gallery: minimalist B&W, street, atmospheric landscape |
| **Photography** | [LensCulture](https://www.lensculture.com/) | Contemporary editorial, portrait & natural skin-tone references |
| **Photography** | [1x](https://1x.com/) | High-bar fine-art landscape, wildlife & natural-light separation |
| **Photography** | [Wikimedia Featured Pictures](https://commons.wikimedia.org/wiki/Commons:Featured_pictures) | High-res CC landscape, wildlife & architecture (works without search API) |
| **Film Stocks** | [Lomography Films](https://www.lomography.com/films) | Real sample photos by stock (Portra, Vision3, Kodachrome, Velvia, Tri-X) |
| **Film Stocks** | [Filmtypes](https://www.filmtypes.com/) | Analog film stock database with real color & grain comparison samples |
| **Cinema** | [FilmGrab](https://film-grab.com/) | Free, login-free full cinema stills by film, director, or DP color script |
| **Cinema** | [Shot.cafe](https://shot.cafe/) | Cinema frames tagged by lighting/weather/practical light + RGB parade |
| **Cinema** | [ScreenMusings](https://screenmusings.org/) | Clean high-resolution cinematic color & framing stills |
| **Fine Art** | [The Met Collection](https://www.metmuseum.org/art/collection) | CC0 Western paintings & Song/Yuan landscapes; JSON API: `https://collectionapi.metmuseum.org/public/collection/v1/search?q=<q>&hasImages=true` |
| **Fine Art** | [Rijksmuseum](https://www.rijksmuseum.nl/en/rijksstudio) | Dutch Golden Age chiaroscuro (Rembrandt, Vermeer) — dark-ground falloff |
| **Fine Art** | [Art Institute of Chicago](https://www.artic.edu/collection) | Impressionist & atmospheric light; JSON API: `https://api.artic.edu/api/v1/artworks/search?q=<q>` |
| **Fine Art** | [National Gallery of Art](https://www.nga.gov/collection/artworks.html) | 60k+ CC0 open-access artworks for classical color harmony & tonal balance |
| **Fine Art** | [Palace Museum Digital Library](https://digicol.dpm.org.cn/) | Classic Eastern blue-green landscapes, ink mist & negative-space framing |
- **Graceful fallback**: If web search fails or hits blocks, fall back to
  browser search or open museum/Wikimedia archives directly (record working
  routes in `tools.md` when helpful).

## 3. Translating a Chosen Look

Never copy raw average RGB values. Deconstruct the chosen direction into five
controllable levers adapted to the shot's actual light:

1. **Framing & Aspect Ratio**: breathing room, visual weight, crop proportions.
2. **Tonal Distribution**: shadow floor (velvet vs lifted matte), midtone
   density, highlight roll-off.
3. **Color Hierarchy**: 2–3 restrained dominant hues; which secondary hues step
   back so the subject leads.
4. **Shadow/Highlight Split**: warm vs cool separation across luminance zones.
5. **Micro-Texture**: clean modern digital vs subtle softness, halation, or
   organic grain.
