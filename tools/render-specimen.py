"""Render the README specimen from the packaged font's own outlines (no webfont needed on GitHub)."""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

root = Path(__file__).resolve().parents[1]
font = TTFont(root / 'fonts/ttf/CrustedCheese-Regular.ttf')
cmap = font.getBestCmap(); glyphs = font.getGlyphSet(); units = font['head'].unitsPerEm
kern = {}
for lookup in font['GPOS'].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        for first, ps in zip(sub.Coverage.glyphs, sub.PairSet):
            for rec in ps.PairValueRecord: kern[(first, rec.SecondGlyph)] = rec.Value1.XAdvance
text = (root / 'docs/specimen.txt').read_text().strip()

def names(s): return [cmap.get(ord(c), '.notdef') for c in s]
def advance(s):
    n = names(s); return sum(font['hmtx'][g][0] for g in n) + sum(kern.get(p, 0) for p in zip(n, n[1:]))

size = 44; lines = []; line = ''
for word in text.split():
    candidate = (line + ' ' + word).strip()
    if line and advance(candidate) * size / units > 1120: lines.append(line); line = word
    else: line = candidate
if line: lines.append(line)
leading = 66; body = 330; height = body + len(lines) * leading + 120
out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="{height}" viewBox="0 0 1280 {height}" role="img" aria-label="Crusted Cheese prose specimen">',
       f'<rect width="1280" height="{height}" rx="20" fill="#1b1a0f"/><path d="M64 240H1216" stroke="#3d4a3a" stroke-width="2"/>']

def draw(s, x, y, size, color):
    n = names(s); scale = min(size / units, 1150 / max(1, advance(s))); cursor = 0
    for i, (c, g) in enumerate(zip(s, n)):
        if not c.isspace():
            pen = SVGPathPen(glyphs); glyphs[g].draw(pen)
            out.append(f'<path fill="{color}" d="{pen.getCommands()}" transform="translate({x + cursor * scale:.2f} {y}) scale({scale:.5f} {-scale:.5f})"/>')
        cursor += font['hmtx'][g][0] + (kern.get((g, n[i + 1]), 0) if i + 1 < len(n) else 0)

draw('Crusted Cheese', 64, 190, 150, '#ffffff')
for i, l in enumerate(lines): draw(l, 70, body + i * leading, size, '#e9f2e4')
draw('Cormac McCarthy, Blood Meridian', 70, body + len(lines) * leading + 40, 24, '#7fd8cf')
out.append('</svg>'); (root / 'docs/specimen.svg').write_text('\n'.join(out))
print(len(lines), 'lines,', height, 'px high')
