"""Build Crusted Cheese from the pen skeletons in tools/skeletons.py.

Each glyph's centerlines are stamped with a rounded-square nib, slanted, nudged by a
fixed-seed wobble field, softened, and traced back to TrueType outlines. Builds are
reproducible: seeds come from glyph names and font timestamps are fixed.
"""
from pathlib import Path
import json, math, sys, unicodedata, zlib
import numpy as np, cv2
from skimage.measure import find_contours
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).parent))
from skeletons import CAPS, UNICASE, DIGITS, PUNCT, ACCENTS, st  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FAMILY, PS, VERSION = 'Crusted Cheese', 'CrustedCheese-Regular', '1.001'
CAP, RX, RY, NIB_EXP, ROUND_EXP = 700, 118, 82, 3.6, 2.2
# Wobble: (wavelength sigma in units, amplitude in units) layers, then the softening blur.
WOBBLE = [(200, 20), (70, 7), (18, 1.6), (6, 1.9)]   # last layer is the fine edge grain
SOFTEN = 2.6
SLANT = math.tan(math.radians(7))
GRAVITY = .18      # strokes swell toward the baseline, like a brush pressed down at the end of each pull
FLARE_GAIN = 1.5
PX = 2.0            # raster pixels per font unit while shaping
FLARE = 55          # how far a terminal swell reaches along the stroke, in units
SPACE, TAB = 300, 820
KERN_STRENGTH = .4

# ---------------------------------------------------------------- skeleton sampling

def polylines(svg, step=5.0):
    rec = RecordingPen(); parse_path(svg, rec)
    lines, cur, at, start = [], None, None, None
    def flush():
        if cur and len(cur) > 1: lines.append(cur)
    for op, args in rec.value:
        if op == 'moveTo':
            flush(); at = start = args[0]; cur = [(*at, 0)]
        elif op == 'lineTo':
            e = args[0]; n = max(1, math.ceil(math.dist(at, e) / step))
            cur += [(at[0] + (e[0] - at[0]) * i / n, at[1] + (e[1] - at[1]) * i / n, 0) for i in range(1, n + 1)]; at = e
        elif op == 'qCurveTo':
            c, e = args[-2], args[-1]; n = max(4, math.ceil((math.dist(at, c) + math.dist(c, e)) / step))
            for i in range(1, n + 1):
                t = i / n; cur.append(tuple((1 - t) ** 2 * at[k] + 2 * (1 - t) * t * c[k] + t * t * e[k] for k in (0, 1)) + (1,))
            at = e
        elif op == 'curveTo':
            c1, c2, e = args; n = max(4, math.ceil((math.dist(at, c1) + math.dist(c1, c2) + math.dist(c2, e)) / step))
            for i in range(1, n + 1):
                t = i / n; u = 1 - t
                cur.append(tuple(u ** 3 * at[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k] + t ** 3 * e[k] for k in (0, 1)) + (1,))
            at = e
        elif op == 'closePath':
            if math.dist(at, start) > .5:
                n = max(1, math.ceil(math.dist(at, start) / step))
                cur += [(at[0] + (start[0] - at[0]) * i / n, at[1] + (start[1] - at[1]) * i / n, 0) for i in range(1, n + 1)]
            flush(); cur = None
        elif op == 'endPath':
            flush(); cur = None
    flush()
    return lines


def stamps(strokes):
    out = []
    for s in strokes:
        for line in polylines(s['svg']):
            d = [0.0]
            for p, q in zip(line, line[1:]): d.append(d[-1] + math.dist(p[:2], q[:2]))
            total = max(d[-1], 1e-6)
            for (x, y, curved), di in zip(line, d):
                t = di / total
                k = (s['a'] + (s['b'] - s['a']) * t) * (1 + FLARE_GAIN * (s['f'] * math.exp(-di / FLARE) + s['g'] * math.exp(-(total - di) / FLARE)))
                k *= 1 + GRAVITY * (CAP / 2 - y) / CAP
                out.append((x, y, k, curved))
    return out


def nib(exp, n=56):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** (2 / exp), np.sign(np.sin(a)) * np.abs(np.sin(a)) ** (2 / exp)], 1)
# Straight pulls use a squarish nib (blunt ends, crisp corners); curves use a rounder one (oval counters).
NIBS = [nib(NIB_EXP), nib(ROUND_EXP)]

# ---------------------------------------------------------------- shaping

def smooth_field(rng, h, w, sigma_px):
    f = max(1, int(sigma_px / 4))
    small = rng.standard_normal((h // f + 4, w // f + 4)).astype(np.float32)
    small = cv2.GaussianBlur(small, (0, 0), sigma_px / f)
    small /= small.std() + 1e-6
    return cv2.resize(small, ((w // f + 4) * f, (h // f + 4) * f), interpolation=cv2.INTER_CUBIC)[:h, :w]


def shape(name, strokes, wobble=1.0, tilt=True):
    seed = zlib.crc32(name.encode())
    st_ = stamps(strokes)
    pts = np.array([(x, y) for x, y, *_ in st_], float)
    ks = np.array([k for _, _, k, _ in st_], float)
    rounds = [r for *_, r in st_]
    # A small per-letter tilt (about +/-1.2 degrees) around the letter's middle, then the forward lean.
    ang = math.radians(((seed % 97) / 96 - .5) * 5) if tilt else 0
    cx = (pts[:, 0].min() + pts[:, 0].max()) / 2
    x, y = pts[:, 0] - cx, pts[:, 1] - CAP / 2
    pts = np.stack([x * math.cos(ang) - y * math.sin(ang) + cx, x * math.sin(ang) + y * math.cos(ang) + CAP / 2], 1)
    pts[:, 0] += pts[:, 1] * SLANT
    pad = RX * 1.4 + 70
    x0, x1 = pts[:, 0].min() - pad, pts[:, 0].max() + pad
    y0, y1 = pts[:, 1].min() - pad, pts[:, 1].max() + pad
    W, H = int((x1 - x0) * PX) + 2, int((y1 - y0) * PX) + 2
    img = np.zeros((H, W), np.uint8)
    for (px, py), k, r in zip(pts, ks, rounds):
        N = NIBS[r]
        poly = np.stack([(px + N[:, 0] * RX * k - x0) * PX, (y1 - (py + N[:, 1] * RY * k)) * PX], 1)
        cv2.fillPoly(img, [np.round(poly * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    field = img.astype(np.float32) / 255
    if wobble:
        rng = np.random.default_rng(seed)
        gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        dx = sum(smooth_field(rng, H, W, sg * PX) * amp for sg, amp in WOBBLE) * PX * wobble
        dy = sum(smooth_field(rng, H, W, sg * PX) * amp for sg, amp in WOBBLE) * PX * wobble
        field = cv2.remap(field, gx + dx, gy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    field = cv2.GaussianBlur(field, (0, 0), SOFTEN * PX)
    contours = []
    for c in find_contours(field, .5):
        xy = np.stack([x0 + c[:, 1] / PX, y1 - c[:, 0] / PX], 1)[:-1]
        if len(xy) < 8: continue
        simp = cv2.approxPolyDP(xy.astype(np.float32).reshape(-1, 1, 2), .7, True).reshape(-1, 2)
        poly = [(int(round(a)), int(round(b))) for a, b in simp]
        poly = [p for i, p in enumerate(poly) if p != poly[i - 1]]
        if len(poly) >= 3 and abs(area(poly)) > 40: contours.append(poly)
    return orient(contours)


def area(p):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1])) / 2


def orient(contours):
    out = []
    for i, c in enumerate(contours):
        arr = np.array(c, np.float32)
        depth = sum(1 for j, o in enumerate(contours) if j != i and
                    cv2.pointPolygonTest(np.array(o, np.float32), (float(c[0][0]), float(c[0][1])), False) > 0)
        clockwise = area(c) < 0
        if (depth % 2 == 0) != clockwise: c = c[::-1]   # TrueType: outer clockwise, holes counter-clockwise
        out.append(c)
    return out


def bounds(contours):
    pts = [p for c in contours for p in c]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else (0, 0, 0, 0)


def shift(contours, dx, dy=0):
    return [[(x + dx, y + dy) for x, y in c] for c in contours]

# ---------------------------------------------------------------- spacing and kerning

def profile(contours, step=10):
    """Left and right ink edges per 10-unit band from the baseline to cap height."""
    x0, y0, x1, y1 = bounds(contours)
    off = 300
    mask = np.zeros((1300 // step, (x1 + 2 * off) // step + 2), np.uint8)
    polys = [np.array([((x + off) / step * 16, (1000 - y) / step * 16) for x, y in c], np.int32) for c in contours]
    cv2.fillPoly(mask, polys, 1, cv2.LINE_8, shift=4)
    rows = [(1000 - yb) // step for yb in range(0, CAP, step)]
    left, right = [], []
    for r in rows:
        xs = np.nonzero(mask[r])[0]
        if len(xs): left.append(xs[0] * step - off); right.append(xs[-1] * step - off + step)
        else: left.append(None); right.append(None)
    return left, right


def side_depth(edges, extreme, sign):
    vals = [min(160, abs(e - extreme)) if e is not None else 160 for e in edges[5:-5]]
    return sum(vals) / len(vals)

# ---------------------------------------------------------------- glyph set

def uni(c): return f'uni{ord(c):04X}'

def main():
    outlines, adv, comp = {}, {}, {}
    def add(name, contours, lsb_r=None, width=None, centre_in=None):
        x0, _, x1, _ = bounds(contours) if contours else (0, 0, 0, 0)
        if centre_in:
            ink = x1 - x0; contours = shift(contours, (centre_in - ink) // 2 - x0); adv[name] = centre_in
        else:
            l, r = lsb_r; contours = shift(contours, l - x0); adv[name] = l + (x1 - x0) + r
        outlines[name] = contours

    drawn = {}
    for c, s in {**CAPS, **{k: v for k, v in UNICASE.items()}}.items():
        drawn[uni(c)] = shape(uni(c), s)
    for c, s in PUNCT.items():
        drawn[uni(c)] = shape(uni(c), s, tilt=False)
    # Extra letters drawn as their own skeletons.
    extra = {
        'Æ': [st('M 100 86 L 470 614 L 1100 614', .96, f=.12), st('M 480 614 L 480 86 L 1110 86', g=.14),
                   st('M 480 352 L 1010 352', g=.14), st('M 250 290 L 480 290', .9)],
        'Œ': [st('M 520 614 C 265 614 108 505 108 350 C 108 180 265 86 520 86 L 1140 86', g=.14),
                   st('M 1120 614 L 520 614 L 520 86'), st('M 520 352 L 1030 352', g=.14)],
        'Ø': CAPS['O'] + [st('M 160 -30 L 850 730', .62, f=.1)],
        'Ð': [st('M 108 86 L 108 614 L 530 614 C 790 614 900 505 900 350 C 900 185 790 86 530 86 Z'), st('M -40 350 L 260 350', .8, f=.1)],
        'Þ': [st('M 108 86 L 108 614', f=.08), st('M 108 500 L 560 500 C 770 500 850 450 850 350 C 850 250 770 200 560 200 L 120 200')],
        'æ': [st('M 760 450 C 720 585 600 614 460 614 C 250 614 108 505 108 350 C 108 180 235 86 440 86 C 600 86 720 170 760 320'),
                   st('M 770 600 L 780 100'),
                   st('M 780 355 L 1500 355 C 1500 530 1370 614 1150 614 C 940 614 830 520 790 420 M 790 260 C 840 150 960 86 1150 86 C 1320 86 1440 95 1510 150', g=.14)],
    }
    for c, s in extra.items(): drawn[uni(c)] = shape(uni(c), s)
    for c, s in DIGITS.items(): drawn[uni(c)] = shape(uni(c), s)
    marks = {k: shape('mark.' + k, s, tilt=False) for k, s in ACCENTS.items()}

    # Sidebearings from each side's shape: flat sides get more room, rounds and diagonals less.
    BASE = 28
    for name, cs in drawn.items():
        ch = chr(int(name[3:], 16))
        if ch in DIGITS: add(name, cs, centre_in=TAB); continue
        x0, _, x1, _ = bounds(cs)
        left, right = profile(cs)
        if ch.isalpha():
            dl = side_depth(left, x0, 1); dr = side_depth(right, x1, -1)
            l = round(max(6, BASE - .3 * dl)); r = round(max(6, BASE - .3 * dr))
        else:
            l = r = 40
        add(name, cs, (l, r))
    for k, cs in marks.items(): add('mark.' + k, cs, (0, 0))
    outlines['space'] = []; adv['space'] = SPACE

    # Composite accented letters from the drawn bases.
    base_for = {}
    for code in range(0xC0, 0x180):
        ch = chr(code)
        if uni(ch) in outlines: continue
        dec = unicodedata.normalize('NFD', ch)
        if len(dec) != 2: continue
        b, m = dec
        markname = {'̀': 'grave', '́': 'acute', '̂': 'circumflex', '̃': 'tilde', '̈': 'dieresis',
                    '̊': 'ring', '̌': 'caron', '̧': 'cedilla', '̄': 'macron'}.get(m)
        if not markname: continue
        bname = uni(b) if uni(b) in outlines else uni(b.upper()) if b.islower() and uni(b.upper()) in outlines else None
        if not bname: continue
        if b.islower() and b not in UNICASE:
            base_for[ch] = ch.upper()   # lowercase accented shows the capital accented glyph
            continue
        comp[uni(ch)] = (bname, 'mark.' + markname)
    for ch in ['Š', 'š', 'Ž', 'ž', 'Ÿ']:
        pass

    def place(bname, mname):
        bc, mc = outlines[bname], outlines['mark.' + mname] if not mname.startswith('mark.') else outlines[mname]
        mx0, my0, mx1, my1 = bounds(mc)
        below = my1 < 100
        band = [p for c in bc for p in c if (p[1] < 140 if below else p[1] > CAP - 140)]
        bx = (min(p[0] for p in band) + max(p[0] for p in band)) / 2
        by = 60 if below else CAP - 70
        mcx, mcy = (mx0 + mx1) / 2, (my0 + my1) / 2
        dx = bx + SLANT * (mcy - by) - mcx
        return round(dx)
    glyph_order = ['.notdef', 'space'] + sorted(n for n in outlines if n not in ('space',)) + sorted(comp)

    # ---------------------------------------------------------------- kerning
    letters = [uni(c) for c in CAPS] + [uni(c) for c in UNICASE] + [uni('Æ'), uni('Œ'), uni('æ')]
    punct = [uni(c) for c in '.,-’”\'"…']
    prof = {n: profile(outlines[n]) for n in letters + punct}
    def gaps(a, b):
        ra = prof[a][1]; lb = prof[b][0]; res = []
        for e1, e2 in zip(ra, lb):
            if e1 is None or e2 is None: res.append(None)
            else: res.append(adv[a] - e1 + e2)
        return res
    ref = [g for g in gaps(uni('H'), uni('H')) if g is not None]
    ref_mean = sum(ref) / len(ref)
    kern = {}
    for a in letters + punct:
        for b in letters + punct:
            if a in punct and b in punct: continue
            g = gaps(a, b)
            real = [v for v in g if v is not None]
            if not real: continue
            if a in punct or b in punct:
                # Punctuation only tucks in where a letter leaves a big hole (T. P, L' and so on).
                k = 80 - min(real) if min(real) > 130 else 0
                k = max(k, -180)
            else:
                capped = [min(v, 230) if v is not None else 230 for v in g]
                k = (ref_mean - sum(capped) / len(capped)) * KERN_STRENGTH
                k = max(k, 26 - min(real), -220)        # never closer than 26 units anywhere
            k = int(round(k / 5) * 5)
            if k <= -20: kern[(a, b)] = k

    # ---------------------------------------------------------------- font assembly
    glyphs, metrics = {}, {}
    def ttglyph(contours):
        pen = TTGlyphPen(None)
        for c in contours:
            pen.moveTo(c[0])
            for p in c[1:]: pen.lineTo(p)
            pen.closePath()
        return pen.glyph()
    nd = [[(50, 0), (50, 700), (550, 700), (550, 0)], [(130, 80), (470, 80), (470, 620), (130, 620)]]
    glyphs['.notdef'] = ttglyph(orient(nd)); metrics['.notdef'] = (600, 50)
    for n, cs in outlines.items():
        glyphs[n] = ttglyph(cs); metrics[n] = (adv[n], bounds(cs)[0] if cs else 0)
    for n, (b, m) in comp.items():
        pen = TTGlyphPen(glyphs)
        pen.addComponent(b, (1, 0, 0, 1, 0, 0))
        pen.addComponent(m, (1, 0, 0, 1, place(b, m), 0))
        glyphs[n] = pen.glyph(); metrics[n] = (adv[b], 0)
    # Sharp s shows as SS (two S components); œ ø ð þ fall through to their capitals below.
    for n, parts in {uni('\u00DF'): [uni('S'), uni('S')]}.items():
        pen = TTGlyphPen(glyphs); cursor = 0
        for p in parts: pen.addComponent(p, (1, 0, 0, 1, cursor, 0)); cursor += adv[p]
        glyphs[n] = pen.glyph(); metrics[n] = (cursor, 0); glyph_order.append(n)
    for n in ['Š', 'Ž', 'Ÿ']:
        b = {'Š': 'S', 'Ž': 'Z', 'Ÿ': 'Y'}[n]; m = {'Š': 'caron', 'Ž': 'caron', 'Ÿ': 'dieresis'}[n]
        pen = TTGlyphPen(glyphs); pen.addComponent(uni(b), (1, 0, 0, 1, 0, 0)); pen.addComponent('mark.' + m, (1, 0, 0, 1, place(uni(b), 'mark.' + m), 0))
        glyphs[uni(n)] = pen.glyph(); metrics[uni(n)] = (adv[uni(b)], 0); glyph_order.append(uni(n))

    # Spacing accents, ordinals, superscripts and fractions as composites of drawn glyphs.
    def composite(name, parts, width):
        pen = TTGlyphPen(glyphs)
        for g, (sx, dx, dy) in parts: pen.addComponent(g, (sx, 0, 0, sx, dx, dy))
        glyphs[name] = pen.glyph(); metrics[name] = (round(width), 0); glyph_order.append(name)
    for ch, m in {'\u00A8': 'dieresis', '\u00B4': 'acute', '\u00B8': 'cedilla'}.items():
        w = bounds(outlines['mark.' + m])[2]
        composite(uni(ch), [('mark.' + m, (1, 40, -130 if m != 'cedilla' else 0))], w + 80)
    SUP = .56
    for ch, d in {'\u00B9': '1', '\u00B2': '2', '\u00B3': '3'}.items():
        composite(uni(ch), [(uni(d), (SUP, 0, 310))], TAB * SUP)
    for ch, base in {'\u00AA': 'a', '\u00BA': 'O'}.items():
        composite(uni(ch), [(uni(base), (.5, 20, 350))], adv[uni(base)] * .5 + 40)
    FR = .5; slash = uni('\u2044')
    for ch, (n, d) in {'\u00BC': ('1', '4'), '\u00BD': ('1', '2'), '\u00BE': ('3', '4')}.items():
        sx = TAB * FR - 40; dx = sx + adv[slash] - 60
        composite(uni(ch), [(uni(n), (FR, 0, 350)), (slash, (1, sx, 0)), (uni(d), (FR, dx, 0))], dx + TAB * FR)

    cmap = {}
    for n in glyphs:
        if n.startswith('uni'): cmap[int(n[3:], 16)] = n
    cmap[0x20] = 'space'; cmap[0xA0] = 'space'
    # Unicase: lowercase letters without their own drawing show the capital.
    for code in list(range(0x61, 0x7B)) + list(range(0xE0, 0x180)):
        ch = chr(code)
        if code in cmap: continue
        up = ch.upper()
        if len(up) == 1 and ord(up) in cmap: cmap[code] = cmap[ord(up)]
    for a, b in {'\u2010': '-', '\u2011': '-', '\u00AD': '-', '\u2215': '/', '\u02BC': '\u2019'}.items():
        if ord(b) in cmap: cmap[ord(a)] = cmap[ord(b)]

    glyph_order = list(dict.fromkeys(['.notdef', 'space'] + [n for n in glyph_order if n in glyphs] + [n for n in glyphs]))
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(glyph_order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
    font = fb.font
    hm = {}
    for n in glyph_order:
        g = font['glyf'][n]; g.recalcBounds(font['glyf'])
        hm[n] = (metrics[n][0], getattr(g, 'xMin', 0) if g.numberOfContours else 0)
    fb.setupHorizontalMetrics(hm)
    fb.setupHorizontalHeader(ascent=1050, descent=-260, lineGap=0)
    fb.setupNameTable({'familyName': FAMILY, 'styleName': 'Regular', 'uniqueFontIdentifier': f'{PS}-{VERSION}',
                       'fullName': f'{FAMILY} Regular', 'psName': PS, 'version': f'Version {VERSION}',
                       'copyright': 'Copyright 2026 Andrew White.',
                       'description': 'Heavy, wide, wobbly display capitals with unicase a and e.',
                       'licenseDescription': 'This Font Software is licensed under the SIL Open Font License, Version 1.1.',
                       'licenseInfoURL': 'https://openfontlicense.org/'})
    fb.setupOS2(version=4, sTypoAscender=1050, sTypoDescender=-260, sTypoLineGap=0, usWinAscent=1050, usWinDescent=260,
                sxHeight=CAP, sCapHeight=CAP, usWeightClass=900, fsType=0, fsSelection=0xC0,
                achVendID='AWHT')
    fb.setupPost(); fb.setupMaxp()
    fea = 'languagesystem DFLT dflt; languagesystem latn dflt;\nfeature kern {\n' + \
          ''.join(f'  pos {a} {b} {v};\n' for (a, b), v in sorted(kern.items())) + '} kern;\n'
    addOpenTypeFeaturesFromString(font, fea)
    font['head'].created = font['head'].modified = 3878064000; font.recalcTimestamp = False
    for d in ['ttf', 'woff2']: (ROOT / 'fonts' / d).mkdir(parents=True, exist_ok=True)
    font.save(ROOT / 'fonts/ttf' / f'{PS}.ttf')
    w = TTFont(ROOT / 'fonts/ttf' / f'{PS}.ttf'); w.recalcTimestamp = False; w.flavor = 'woff2'
    w.save(ROOT / 'fonts/woff2' / f'{PS}.woff2')
    (ROOT / 'fonts/characters.json').write_text(json.dumps({
        'family': FAMILY, 'version': VERSION, 'mappedCodePoints': len(cmap), 'glyphs': len(glyph_order),
        'kerningPairs': len(kern), 'unicase': 'a and e have their own cap-height forms; other lowercase letters show capitals',
        'characters': ''.join(chr(c) for c in sorted(cmap))}, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'family': FAMILY, 'glyphs': len(glyph_order), 'codepoints': len(cmap), 'kern': len(kern),
                      'missingASCII': [chr(i) for i in range(32, 127) if i not in cmap],
                      'missingLatin1': [chr(i) for i in range(160, 256) if i not in cmap]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
