# Crusted Cheese

A heavy, extra-wide display font with lumpy, ink-grained edges, a forward lean, small slit counters and swollen terminals. Capitals with two unicase letters: lowercase **a** and **e** keep their own round shapes at cap height, so `Crusted Cheese` sets as CRUSTeD CHeeSe. Available as installable TTF and WOFF2.

![Crusted Cheese specimen using an excerpt from Blood Meridian](docs/specimen.svg?v=1.001)

## Download

- **[CrustedCheese-Regular.ttf](fonts/ttf/CrustedCheese-Regular.ttf)** — desktop and native app font.
- **[CrustedCheese-Regular.woff2](fonts/woff2/CrustedCheese-Regular.woff2)** — compressed webfont.
- **[Latest release](https://github.com/andrew-dougie/crusted-cheese/releases/latest)** — font files, source, license, and examples.

On macOS, open the TTF in Font Book and select **Install**. On Windows, right-click it and select **Install**. The family appears as **Crusted Cheese**.

## Font details

| Detail | Included |
| --- | --- |
| Family | Crusted Cheese |
| PostScript name | `CrustedCheese-Regular` |
| Version | 1.001 |
| Weight | 900 |
| Glyphs | 214, including the missing-character glyph |
| Mapped code points | 291 |
| Coverage | Printable ASCII, Latin-1, common Latin Extended-A accents, typographic quotes and dashes |
| Numerals | Tabular 0–9 |
| Kerning | 564 pairs |
| Formats | TTF and WOFF2 |

Lowercase **a** and **e** (and their accented forms) have their own unicase drawings. Every other lowercase letter shows its capital. The underlying text keeps its original spelling for copying, searching, and screen readers. `ß` displays as SS. Unsupported scripts need a fallback font. See the [complete character map](fonts/characters.json).

The letters are about one and a half times as wide as they are tall, so the face suits short headlines, titles and signs rather than paragraphs. The tight default spacing is intentional; add a little letter-spacing for smaller sizes.

## Install with a coding assistant

Copy this prompt into your coding assistant:

```text
Install Crusted Cheese in this project using its existing framework and typography conventions.

Download and bundle the appropriate font from release v1.001:
- Native/desktop TTF: https://github.com/andrew-dougie/crusted-cheese/releases/download/v1.001/CrustedCheese-Regular.ttf
- Web WOFF2: https://github.com/andrew-dougie/crusted-cheese/releases/download/v1.001/CrustedCheese-Regular.woff2
- License: https://raw.githubusercontent.com/andrew-dougie/crusted-cheese/v1.001/OFL.txt

Register the family as "Crusted Cheese", normal style, weight 900. Use WOFF2 for web projects and TTF for native apps. For iOS, add CrustedCheese-Regular.ttf to UIAppFonts and use PostScript name CrustedCheese-Regular. Include OFL.txt with the font assets.

Use this extra-wide display font for short headings rather than body copy. Lowercase a and e have their own unicase shapes; other lowercase letters already show capitals, so do not uppercase the text in code (that would replace the a and e forms). Keep the original text for accessibility and add fallback fonts for unsupported characters.

Add a reusable font definition and a preview. Verify that the bundled font loads and renders letters, numbers, punctuation, and mixed-case input correctly. Explain the changed files and how to apply the font.
```

## Web usage

```css
@font-face {
  font-family: "Crusted Cheese";
  src: url("CrustedCheese-Regular.woff2") format("woff2");
  font-weight: 900;
  font-style: normal;
  font-display: swap;
}

.headline {
  font-family: "Crusted Cheese", sans-serif;
  font-weight: 900;
  font-size: 4rem;
  line-height: 1.1;
}
```

Type mixed case such as `Crusted Cheese` rather than `CRUSTED CHEESE` to get the unicase a and e. Avoid `text-transform: uppercase` for the same reason.

Open `examples/index.html` after cloning, or run `python3 -m http.server` from the repo and open `/examples/`.

## iOS usage

Add the TTF to your target's resources and list its filename under `UIAppFonts` in Info.plist:

```swift
label.font = UIFont(name: "CrustedCheese-Regular", size: 40)
label.text = "Crusted Cheese"
```

## Build and verify

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python tools/build-font.py
python tools/render-specimen.py
python tools/verify-font.py
```

Every glyph starts as hand-drawn pen centerlines in `tools/skeletons.py`. The builder stamps each centerline with a rounded-square nib (rounder on curves), swells terminals and lower strokes, slants the letter, nudges it with a fixed-seed wobble field (broad lumps plus fine edge grain), softens it and traces it back to TrueType outlines. Spacing comes from each letter's side shapes and kerning from pair profiles. Seeds come from glyph names and timestamps are fixed, so builds are reproducible with the pinned dependencies. The README specimen uses the shipped font's own outlines, so GitHub does not need to load a webfont.

The [source notes](sources/PROVENANCE.md) describe how the letters were drawn.

## License

Copyright © 2026 Andrew White. Font software is licensed under the **[SIL Open Font License 1.1](OFL.txt)**. Personal and commercial use, embedding, modification, and redistribution are permitted under that license. No Reserved Font Names are declared.
