# Source notes

Crusted Cheese was drawn for this repository in November 2026. The look is very wide, very heavy capitals with a forward lean, lumpy cut-paper edges, bottom-heavy strokes, slit counters, and a unicase a and e. Every outline was drawn for this font; no outline or metric was taken from another typeface.

Each glyph is a short list of pen centerlines written by hand in `tools/skeletons.py`. `tools/build-font.py` turns them into outlines:

1. Centerlines are sampled every 5 units and stamped with a rounded-square nib, 236 units wide and 164 tall at full weight. Straight pulls use a squarish nib, curves a rounder one.
2. Each stroke can taper along its length and swell at its terminals; every stroke also thickens slightly toward the baseline.
3. The letter tilts by up to 2.5 degrees (fixed per glyph) and leans forward 7 degrees.
4. A four-layer smooth noise field (seeded from the glyph name) displaces the shape: two broad layers make the lumps, two fine ones give the edge its printed-ink grain. A light blur softens it, and the edge is traced and simplified to TrueType contours.

Accented letters are TrueType composites of the base letter and a separately drawn mark. Superscripts, ordinals and fractions are scaled composites of the drawn digits and letters.

Font software and these sources are distributed under the included SIL Open Font License 1.1.
