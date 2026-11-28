"""Check the TTF and WOFF2 agree and keep the advertised coverage, unicase mapping, metrics and names."""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.boundsPen import BoundsPen

root = Path(__file__).resolve().parents[1]
ttf, woff = (TTFont(root / p) for p in ['fonts/ttf/CrustedCheese-Regular.ttf', 'fonts/woff2/CrustedCheese-Regular.woff2'])
for f in (ttf, woff):
    cmap = f.getBestCmap()
    assert f['name'].getDebugName(1) == 'Crusted Cheese' and f['name'].getDebugName(6) == 'CrustedCheese-Regular'
    assert 'Open Font License' in f['name'].getDebugName(13) and f['OS/2'].fsType == 0
    assert all(c in cmap for c in range(32, 127)), 'ASCII'
    assert all(c in cmap for c in range(160, 256)), 'Latin-1'
    for ch in 'bcdfghijklmnopqrstuvwxyzçñöüÿšžœ':
        assert cmap[ord(ch)] == cmap[ord(ch.upper())], f'{ch} should show its capital'
    for ch in 'aeàáâãäåèéêë':
        assert cmap[ord(ch)] != cmap[ord(ch.upper())], f'{ch} should keep its unicase form'
    assert len({f['hmtx'][cmap[ord(d)]][0] for d in '0123456789'}) == 1, 'tabular digits'
    assert f['OS/2'].sCapHeight == 700 and f['hhea'].ascent == 1050 and f['hhea'].descent == -260
    assert len(f['GPOS'].table.LookupList.Lookup) >= 1
gs = ttf.getGlyphSet()
for name in ttf.getGlyphOrder():
    bp = BoundsPen(gs); gs[name].draw(bp)
    if bp.bounds:
        x0, y0, x1, y1 = bp.bounds
        assert y0 >= -ttf['OS/2'].usWinDescent and y1 <= ttf['OS/2'].usWinAscent, (name, bp.bounds)
    a, b = DecomposingRecordingPen(gs), DecomposingRecordingPen(woff.getGlyphSet())
    gs[name].draw(a); woff.getGlyphSet()[name].draw(b); assert a.value == b.value, name
assert ttf.getBestCmap() == woff.getBestCmap() and ttf['hmtx'].metrics == woff['hmtx'].metrics
print(f'PASS: {len(ttf.getBestCmap())} code points, {len(ttf.getGlyphOrder())} glyphs, unicase a and e, '
      'capitals for other lowercase, tabular digits, bounds, names and TTF/WOFF2 parity.')
