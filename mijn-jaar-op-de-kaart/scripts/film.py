"""Step 2. Turn work/config.json into a vertical film.

  python film.py preview work/config.json                  -> work/preview.jpg (12 moments, seconds)
  python film.py render  work/config.json --max-seconds 240 -> renders in parts; repeat until it prints DONE
"""
import argparse, collections, glob, json, math, multiprocessing as mp, os, shutil, subprocess, sys, time
from datetime import date, timedelta
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from analyse import ASSETS, clean, group, homes, places, private_places
from timeline import hav, load, local_date, track, world
import music

W, H, FPS, PART = 1080, 1920, 30, 150
INTRO, OUTRO = 2.6, 6.0
R = 6378137.0
PALETTE = [(255, 107, 107), (255, 190, 60), (90, 220, 150), (80, 190, 255), (200, 130, 255), (255, 140, 70), (120, 230, 230), (255, 130, 200), (190, 230, 90), (130, 150, 255), (255, 220, 120), (100, 240, 200)]
HOME_COLOR = (225, 232, 245)
MODE_COLOR = dict(bike=(255, 170, 60), walk=(110, 230, 140), ski=(235, 243, 255), boat=(90, 170, 255), car=(255, 100, 110), rail=(255, 215, 70), fly=(120, 210, 255), other=(160, 168, 185))
TEXT = {
 'nl': dict(months='januari februari maart april mei juni juli augustus september oktober november december', bike='Fiets', walk='Lopen', ski='Ski', boat='Boot', car='Auto', rail='Trein en ov', fly='Vliegtuig', other='Overig', km='kilometer', far='verste punt {} km van huis', days='{} dagen', title='Mijn reis', sub='op de kaart', dec=',', th='.'),
 'en': dict(months='January February March April May June July August September October November December', bike='Cycling', walk='Walking', ski='Skiing', boat='Boat', car='Car', rail='Train and bus', fly='Plane', other='Other', km='kilometres', far='farthest point {} km from home', days='{} days', title='My journey', sub='on the map', dec='.', th=','),
 'de': dict(months='Januar Februar März April Mai Juni Juli August September Oktober November Dezember', bike='Fahrrad', walk='Zu Fuß', ski='Ski', boat='Boot', car='Auto', rail='Bahn und Bus', fly='Flugzeug', other='Sonstiges', km='Kilometer', far='weitester Punkt {} km von zu Hause', days='{} Tage', title='Meine Reise', sub='auf der Karte', dec=',', th='.'),
 'fr': dict(months='janvier février mars avril mai juin juillet août septembre octobre novembre décembre', bike='Vélo', walk='À pied', ski='Ski', boat='Bateau', car='Voiture', rail='Train et bus', fly='Avion', other='Autre', km='kilomètres', far='point le plus loin : {} km', days='{} jours', title='Mon voyage', sub='sur la carte', dec=',', th=' '),
 'es': dict(months='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre', bike='Bici', walk='A pie', ski='Esquí', boat='Barco', car='Coche', rail='Tren y bus', fly='Avión', other='Otros', km='kilómetros', far='punto más lejano: {} km', days='{} días', title='Mi viaje', sub='en el mapa', dec=',', th='.')}

_fonts = {}
def font(weight, size):
    if (weight, size) not in _fonts:
        _fonts[weight, size] = ImageFont.truetype(os.path.join(ASSETS, 'fonts', {'x': 'InterDisplay-ExtraBold', 'b': 'Inter-Bold', 'm': 'Inter-Medium'}[weight] + '.otf'), size)
    return _fonts[weight, size]


def ease(x):
    x = min(1.0, max(0.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


def merc(p):
    p = np.asarray(p, float).reshape(-1, 2)
    return np.c_[np.radians(p[:, 1]) * R, R * np.log(np.tan(np.pi / 4 + np.radians(np.clip(p[:, 0], -84, 84)) / 2))]


def gauss(x, sigma):
    r = int(3 * sigma) + 1; k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    return np.convolve(np.pad(x, r, mode='edge'), k, 'valid')


# ---------------------------------------------------------------- map
class World:
    """Draws map tiles from free data (Natural Earth, NASA Blue Marble) at any zoom, without internet."""
    N = 768

    def __init__(s, lang):
        z = world(ASSETS); s.L = {}
        for n in ('land', 'land50', 'lakes', 'urban', 'rivers', 'borders', 'roads'):
            xy = z[n + '_xy'] / 1e4; m = merc(xy[:, ::-1]); cnt = z[n + '_n']; e = np.cumsum(cnt); st = e - cnt
            box = np.c_[np.minimum.reduceat(m, st), np.maximum.reduceat(m, st)]
            s.L[n] = (m, st, e, box, z[n + '_k'] if n + '_k' in z else None)
        e = cv2.imread(os.path.join(ASSETS, 'earth.jpg')).astype(np.float32)
        g = e.mean(2, keepdims=True); s.earth = np.clip((g + (e - g) * .85) * .80 + np.array([22, 24, 20]), 0, 255).astype(np.uint8)
        s.tiles = collections.OrderedDict()
        P = [p for p in places()['places'] if p['pop'] > 0 or True]
        m = merc([(p['lat'], p['lon']) for p in P]); pop = np.array([p['pop'] for p in P]) + 1; o = np.argsort(-pop); m = m[o]
        free = np.full(len(P), 4e7)            # distance to the nearest more important town: decides when a name appears
        for i in range(1, len(P)): free[i] = np.hypot(*(m[:i] - m[i]).T).min()
        s.city = (m, free, [P[i].get(lang, P[i]['n']) for i in o], pop[o])

    def _near(s, n, x0, y0, x1, y1):
        m, st, e, b, k = s.L[n]; i = np.where((b[:, 0] < x1) & (b[:, 2] > x0) & (b[:, 1] < y1) & (b[:, 3] > y0))[0]
        return [(m[st[j]:e[j]], k[j] if k is not None else 0) for j in i]

    @staticmethod
    def _clip(p, x0, y0, x1, y1):
        for ax, lim, sg in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
            if len(p) < 3: return p[:0]
            d = (p[:, ax] - lim) * sg; q = np.roll(p, -1, 0); dq = np.roll(d, -1); ins = d >= 0; cross = ins != (dq >= 0)
            if not cross.any():
                if not ins.all(): return p[:0]
                continue
            f = np.where(cross, d / np.where(d == dq, 1, d - dq), 0)[:, None]; r = p + (q - p) * f
            out = np.empty((2 * len(p), 2)); out[0::2] = p; out[1::2] = r; keep = np.empty(2 * len(p), bool); keep[0::2] = ins; keep[1::2] = cross; p = out[keep]
        return p

    def tile(s, lv, i, j):
        k = (lv, i, j)
        if k in s.tiles: s.tiles.move_to_end(k); return s.tiles[k]
        N, res = s.N, 2.0 ** lv; x0, y1 = i * N * res, -j * N * res; x1, y0 = x0 + N * res, y1 - N * res; pad = 12 * res
        X = x0 + (np.arange(0, N + 8, 8)) * res; Y = y1 - (np.arange(0, N + 8, 8)) * res
        lon = np.degrees(X / R); lat = np.degrees(2 * np.arctan(np.exp(np.clip(Y / R, -3.1, 3.1))) - np.pi / 2); eh, ew = s.earth.shape[:2]
        U, V = np.meshgrid(((lon + 180) / 360 * ew), ((90 - lat) / 180 * eh)); up = lambda a: cv2.resize(a.astype(np.float32), None, fx=8, fy=8, interpolation=cv2.INTER_LINEAR)[4:N + 4, 4:N + 4]
        sat = cv2.remap(s.earth, np.mod(up(U), ew).astype(np.float32), up(V), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        px = lambda p: np.round((np.c_[(p[:, 0] - x0) / res, (y1 - p[:, 1]) / res]) * 16).astype(np.int32)
        def fill(name):
            a = np.zeros((N, N), np.uint8); q = [px(c) for c in (s._clip(p, x0 - pad, y0 - pad, x1 + pad, y1 + pad) for p, _ in s._near(name, x0, y0, x1, y1)) if len(c) > 2]
            if q: cv2.fillPoly(a, q, 255, cv2.LINE_AA, 4)
            return a.astype(np.float32)[..., None] / 255
        def stroke(img, name, color, width, lim, a):
            q = [px(np.clip(p, [x0 - 40 * pad, y0 - 40 * pad], [x1 + 40 * pad, y1 + 40 * pad])) for p, r in s._near(name, x0, y0, x1, y1) if r <= lim]
            if q:
                m = np.zeros((N, N), np.uint8); cv2.polylines(m, q, False, 255, width, cv2.LINE_AA, 4); m = m.astype(np.float32)[..., None] / 255 * a; img = img * (1 - m) + np.array(color, np.float32) * m
            return img
        land = fill('land50' if res > 3000 else 'land'); water = np.array([74, 44, 20], np.float32)
        deep = np.clip(sat.mean(2, keepdims=True) / 60, .75, 1.35) if res > 1500 else 1.0
        if res < 1200: flat = np.array([74, 96, 86], np.float32); w = min(1, (1200 - res) / 1000) * .45; ground = sat * (1 - w) + flat * w
        else: ground = sat
        if res < 900: u = fill('urban') * min(1, (900 - res) / 500) * .26; ground = ground * (1 - u) + np.array([128, 124, 122], np.float32) * u
        img = ground * land + water * deep * (1 - land)
        if res < 4000: lk = fill('lakes'); img = img * (1 - lk) + water * 1.1 * lk
        if res < 1500: img = stroke(img, 'rivers', (112, 80, 48), 1 if res > 300 else 2, 5 if res > 700 else 12, .8)
        if res < 420: img = stroke(img, 'roads', (150, 152, 150), 1 if res > 90 else 2, 6 if res > 200 else 12, .42 if res > 150 else .5)
        if res < 1200:                                   # coastline
            e = cv2.morphologyEx((land[..., 0] * 255).astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)).astype(np.float32)[..., None] / 255 * .30 * min(1, (1200 - res) / 500); img = img * (1 - e) + np.array([205, 215, 205], np.float32) * e
        img = stroke(img, 'borders', (190, 200, 205), 1 if res > 2500 else 2, 99, .42)
        s.tiles[k] = np.clip(img, 0, 255).astype(np.uint8)
        while len(s.tiles) > 90: s.tiles.popitem(last=False)
        return s.tiles[k]

    def _layer(s, lv, cx, cy, sc, ox, oy):
        N, res = s.N, 2.0 ** lv; x0, y1 = cx - ox * sc, cy + oy * sc; i0, i1 = math.floor(x0 / (N * res)), math.floor((x0 + W * sc) / (N * res)); j0, j1 = math.floor(-y1 / (N * res)), math.floor((-y1 + H * sc) / (N * res))
        big = np.vstack([np.hstack([s.tile(lv, i, j) for i in range(i0, i1 + 1)]) for j in range(j0, j1 + 1)])
        A = np.float64([[res / sc, 0, (i0 * N * res - x0) / sc], [0, res / sc, (y1 + j0 * N * res) / sc]])
        return cv2.warpAffine(big, A, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def view(s, cx, cy, sc, ox, oy):
        l = math.log2(sc) - .15; lv = math.floor(l); f = l - lv; a = s._layer(lv, cx, cy, sc, ox, oy).astype(np.float32)
        if f > .8: w = (f - .8) / .2; a = a * (1 - w) + s._layer(lv + 1, cx, cy, sc, ox, oy) * w
        return a


# ---------------------------------------------------------------- story
class Story:
    """Decides what is drawn when, and where the camera looks."""

    def __init__(s, path):
        s.cfg = c = json.load(open(path, encoding='utf-8')); s.dir = os.path.dirname(os.path.abspath(path)); s.lang = c.get('language', 'en')
        s.tx = dict(TEXT.get(s.lang, TEXT['en']), **c.get('text', {})); s.months = s.tx['months'].split()
        s.d0, s.d1 = date.fromisoformat(c['start']), date.fromisoformat(c['end']); s.n = (s.d1 - s.d0).days + 1
        tl = load(c['input']); acts, _ = clean(tl, c.get('fixes', [])); s.home = homes(tl, s.d0, s.d1)
        A = [dict(a, day=local_date(a['t0'], a['off'])) for a in acts]; A = [a for a in A if s.d0 <= a['day'] <= s.d1]
        if not A: sys.exit('NO_TRIPS in this period.')
        rng = np.random.default_rng(c.get('privacy_seed', 1)); rad = c.get('hide_radius_m', 500) / 1000
        zones = [tuple(np.array(p) + rng.uniform(-.4, .4, 2) * rad / 111) for p in (private_places(tl, s.home, s.d0, s.d1) + [tuple(p) for p in c.get('hide_extra', [])])] if rad else []
        trips = [dict(t, start=date.fromisoformat(t['start']), end=date.fromisoformat(t['end'])) for t in c.get('trips', []) if not t.get('skip')]
        trips = [t for t in trips if t['end'] >= s.d0 and t['start'] <= s.d1]
        at_home = s.home is not None and any(hav(s.home, a['b']) < 25 for a in A)
        mode = c.get('color_by', 'auto')
        if mode == 'auto': mode = 'trip' if len(trips) > 1 or (trips and s.n > 45) else 'day' if s.n <= 24 else 'month' if s.n > 60 else 'week'
        s.segs = []; far = 0
        for a in A:
            k = next((i for i, t in enumerate(trips) if t['start'] <= a['day'] <= t['end']), -1)
            if mode == 'trip': col = PALETTE[k % 12] if k >= 0 else HOME_COLOR
            else: u = (a['day'] - s.d0).days; col = PALETTE[(u if mode == 'day' else u // 7 if mode == 'week' else a['day'].month - 1) % 12]
            q = track(a, tl['points'])
            if s.home: far = max(far, max(hav(s.home, p) for p in q[::max(1, len(q) // 20)]))
            s.segs.append(dict(chap=k, col=col, day=a['day'], g=group(a['type']), km=a['km'], gap=a.get('gap', False), parts=s._hide(q, zones), box=merc(q)))
        s.far = far; s.trips = trips; s._timing(c.get('duration'), at_home); s._camera(max(4, c.get('min_view_km', 30)))
        s.bars = [b for b in c.get('bars', []) if b in MODE_COLOR][:5]; s.km = np.r_[0, np.cumsum([a['km'] for a in s.segs])]
        s.gkm = {b: np.r_[0, np.cumsum([a['km'] * (a['g'] == b) for a in s.segs])] for b in MODE_COLOR}

    @staticmethod
    def _hide(q, zones):
        """Cut away the pieces near home, work and other regular addresses."""
        if not zones: return [merc(q)]
        z = np.array(zones); rad = Story.rad; d = [q[0]]
        for a, b in zip(q, q[1:]):
            near = min(np.hypot((z[:, 0] - a[0]) * 111, (z[:, 1] - a[1]) * 111 * math.cos(math.radians(a[0]))).min(), np.hypot((z[:, 0] - b[0]) * 111, (z[:, 1] - b[1]) * 111 * math.cos(math.radians(a[0]))).min())
            L = hav(a, b); n = min(400, int(L / .1)) if L < 40 or near < 5 else 0
            d += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n)] if n > 1 else []
            d.append(b)
        d = np.array(d); dist = np.full(len(d), 99.)
        for y, x in z: dist = np.minimum(dist, np.hypot((d[:, 0] - y) * 111, (d[:, 1] - x) * 111 * np.cos(np.radians(y))))
        ok = dist > rad; out = []; i = 0
        while i < len(d):
            if ok[i]:
                j = i
                while j + 1 < len(d) and ok[j + 1]: j += 1
                if j > i: out.append(merc(d[i:j + 1]))
                i = j + 1
            else: i += 1
        return out

    def _timing(s, dur, at_home):
        S = s.segs; w = np.array([min(math.sqrt(max(a['km'], .5)), 9 + .12 * math.sqrt(a['km'])) for a in S]); ch = np.array([a['chap'] for a in S])
        keys = [k for k in sorted(set(ch)) if k >= 0]; tw = {k: 1.7 + 1.1 * math.log10(1 + max(1, sum(a['km'] for a in S if a['chap'] == k)) / 80) + .12 * min(14, len({a['day'] for a in S if a['chap'] == k})) for k in keys}
        body = sum(tw.values()); hd = len({a['day'] for a in S if a['chap'] < 0}); hs = min(18, 3 + hd * .055) if hd else 0
        if hd and not keys: hs = min(34, 9 + hd * .5) if s.n < 60 else 34
        elif keys == [0] and not hd: body = tw[0] = min(36, 9 + 1.7 * s.n)
        if len(keys) == 1 and s.n < 60 and hd: tw[keys[0]] = body = min(34, 8 + 1.6 * len({a['day'] for a in S if a['chap'] == keys[0]})); hs = min(hs, 1.2 * hd, 8)      # one holiday: that is the story
        total = body + hs; goal = (dur - INTRO - OUTRO) if dur else min(46, max(12, total)); f = goal / total
        t = np.zeros(len(S))
        for k in keys:                                     # every day of a trip gets its share, long rides a bit more
            m = np.where(ch == k)[0]; days = sorted({S[i]['day'] for i in m}); sh = {d: 5 + sum(w[i] for i in m if S[i]['day'] == d) ** .8 for d in days}; tot = sum(sh.values())
            for d in days: j = [i for i in m if S[i]['day'] == d]; t[j] = w[j] / w[j].sum() * sh[d] / tot * tw[k] * f
        m = ch < 0
        if m.any():
            wd = np.array([1 / max(1, sum(b['day'] == a['day'] and b['chap'] < 0 for b in S)) for a in S]) if s.n < 0 else w; t[m] = wd[m] / wd[m].sum() * hs * f
        s.t = INTRO + np.r_[0, np.cumsum(t)]; s.body_end = float(s.t[-1]); s.dur = s.body_end + OUTRO; s.nf = int(s.dur * FPS)
        s.chaps = []
        for i, a in enumerate(S):
            if a['chap'] >= 0:
                if s.chaps and s.chaps[-1][0] == a['chap']: s.chaps[-1][2] = float(s.t[i + 1])
                else: s.chaps.append([a['chap'], float(s.t[i]), float(s.t[i + 1])])

    def _camera(s, min_km):
        hz = 10; T = np.arange(0, s.dur + .2, 1 / hz); n = len(T); C = np.zeros((n, 2)); Z = np.zeros(n); S = s.segs
        thin = [a['box'][::max(1, len(a['box']) // 12)] for a in S]; every = np.vstack(thin)
        def fit(P, lo=0, hi=100):
            a, b = np.percentile(P, lo, 0), np.percentile(P, hi, 0); c = (a + b) / 2; k = math.cosh(c[1] / R)          # mercator stretch
            return c, max((b[0] - a[0]) / 800, (b[1] - a[1]) / 860, min_km * 1000 * k / 900)
        for i, t in enumerate(T):
            tt = min(max(t, INTRO), s.body_end); home = S[min(len(S) - 1, int(np.searchsorted(s.t, tt, 'right')) - 1)]['chap'] < 0
            r = 1.5 if home else .8; a, b = np.searchsorted(s.t, [tt - r, tt + r]); a, b = max(0, a - 1), min(len(S), max(a, b))
            idx = range(a, b)
            if home: idx = [j for j in idx if S[j]['chap'] < 0] or idx
            P = np.vstack([thin[j] for j in idx]); C[i], Z[i] = fit(P, 4, 96) if home and len(P) > 60 else fit(P)
        c, z = fit(every); z = min(z, 2 * np.pi * R / 1500); z *= 1.12; e = (T > s.body_end + .1) | (T < INTRO - .5); C[e] = c; Z[e] = z
        l = np.log(Z); q = 5; l = np.max(np.stack([np.roll(np.pad(l, q, mode='edge'), k)[q:-q] for k in range(-q, q + 1)]), 0)
        s.cam = np.c_[gauss(C[:, 0], 5), gauss(C[:, 1], 5), gauss(l, 5.5)]; s.hz = hz

    def look(s, t):
        x = t * s.hz; i = min(len(s.cam) - 2, int(x)); f = min(1, x - i); a = s.cam[i] * (1 - f) + s.cam[i + 1] * f; return a[0], a[1], math.exp(a[2])


# ---------------------------------------------------------------- pictures
class Film:
    OX, OY = W / 2, H * .495

    def __init__(s, path):
        Story.rad = json.load(open(path, encoding='utf-8')).get('hide_radius_m', 500) / 1000
        s.st = Story(path); s.map = World(s.st.lang); S = s.st.segs
        s.box = np.array([[*np.min([p.min(0) for p in a['parts']], 0), *np.max([p.max(0) for p in a['parts']], 0)] if a['parts'] else [9e9, 9e9, -9e9, -9e9] for a in S])
        y = np.arange(H); s.shade = (1 - .72 * np.clip((470 - y) / 400, 0, 1) - .70 * np.clip((y - 1430) / 330, 0, 1))[:, None, None].astype(np.float32)

    def num(s, v, d=0):
        a = f'{v:,.{d}f}'; return a.replace(',', '\0').replace('.', s.st.tx['dec']).replace('\0', s.st.tx['th'])

    def day(s, d):
        m = s.st.months[d.month - 1]; return f'{m} {d.year}' if s.st.n > 62 else f'{m} {d.day}' if s.st.lang == 'en' else f'{d.day} {m}'

    def period(s):
        a, b = s.st.d0, s.st.d1; M = s.st.months
        if (a.month, a.day, b.month, b.day) == (1, 1, 12, 31): return str(a.year) if a.year == b.year else f'{a.year} - {b.year}'
        f = (lambda d: f'{M[d.month - 1]} {d.day}') if s.st.lang == 'en' else (lambda d: f'{d.day} {M[d.month - 1]}')
        return f"{f(a)} - {f(b)}{',' if s.st.lang == 'en' else ''} {b.year}" if a.year == b.year else f'{f(a)} {a.year} - {f(b)} {b.year}'

    def frame(s, fi):
        st = s.st; t = fi / FPS; cx, cy, sc = st.look(t); img = s.map.view(cx, cy, sc, s.OX, s.OY); S = st.segs; out = t > st.body_end
        k = int(np.searchsorted(st.t, min(t, st.body_end - 1e-6), 'right')) - 1; k = max(0, k); f = 0. if t < INTRO else min(1, (t - st.t[k]) / max(1e-6, st.t[k + 1] - st.t[k])); f = 1. if out else f
        px = lambda p: np.c_[(p[:, 0] - cx) / sc + s.OX, (cy - p[:, 1]) / sc + s.OY]
        x0, x1, y0, y1 = cx - s.OX * sc, cx + (W - s.OX) * sc, cy - (H - s.OY) * sc, cy + s.OY * sc
        vis = np.where((s.box[:k, 0] < x1) & (s.box[:k, 2] > x0) & (s.box[:k, 1] < y1) & (s.box[:k, 3] > y0) & (np.maximum(s.box[:k, 2] - s.box[:k, 0], s.box[:k, 3] - s.box[:k, 1]) > 1.2 * sc))[0]
        ln = np.zeros((H, W, 3), np.uint8); I = lambda p: np.round(np.clip(px(p), -9000, 9000) * 16).astype(np.int32); batch = collections.OrderedDict(); cur = S[k]['chap']
        for i in vis:
            a = S[i]; live = out or a['chap'] == cur or i > k - 12; thin = a['g'] == 'fly' or a['gap']
            batch.setdefault((a['col'], live, thin), []).extend(I(p) for p in a['parts'])
        for (c, live, thin), q in sorted(batch.items(), key=lambda b: b[0][1]):
            b = (1. if live else .62) * (.75 if thin else 1); cv2.polylines(ln, q, False, tuple(int(v * b) for v in c[::-1]), 3 if thin else 6 if live else 4, cv2.LINE_AA, 4)
        head = None
        if t >= INTRO and not out and S[k]['parts']:
            a = S[k]; L = [np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))] for p in a['parts']]; go = f * sum(l[-1] for l in L)
            for p, l in zip(a['parts'], L):
                if go <= 0: break
                n = int(np.searchsorted(l, min(go, l[-1]), 'right')); q = p[:n]
                if n < len(p): u = (go - l[n - 1]) / max(1e-9, l[n] - l[n - 1]); q = np.vstack([q, p[n - 1] + (p[n] - p[n - 1]) * u])
                cv2.polylines(ln, [I(q)], False, a['col'][::-1], 7, cv2.LINE_AA, 4); head = px(q[-1:])[0]; go -= l[-1]
        glow = cv2.GaussianBlur(cv2.resize(ln, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 5); m = np.clip(ln.max(2, keepdims=True) / 150., 0, 1); img = img * (1 - m) + ln * m + cv2.resize(glow, (W, H)) * (.45 if cur < 0 and not out else .8)
        img *= s.shade
        if t < INTRO: img *= .55 + .45 * ease((t - INTRO + .8) / .8)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); hud = ease((t - INTRO + .2) / .5)
        A = lambda c, a: (*c, int(255 * max(0, min(1, a)))); WH = (255, 255, 255)
        T = lambda x, y, tx, fn, fl, an='ma': d.text((x, y), tx, font=fn, fill=fl, anchor=an)
        def fitf(tx, w, size, wd=980):
            while size > 30 and d.textlength(tx, font=font(w, size)) > wd: size -= 4
            return font(w, size)
        m_, free, names, pop = s.map.city; q = px(m_); sel = np.where((free / sc > 150) & (q[:, 0] > 60) & (q[:, 0] < W - 60) & (q[:, 1] > 480) & (q[:, 1] < 1430))[0][:16]
        for i in sel:
            a = min(1, (free[i] / sc - 150) / 45) * (.35 + .65 * hud) * min(1, (q[i, 1] - 480) / 60, (1430 - q[i, 1]) / 60) * .92; x, y = q[i]
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=A(WH, a)); r_ = x + 24 + d.textlength(names[i], font=font('m', 27)) > W; d.text((x - 11 if r_ else x + 11, y), names[i], font=font('m', 27), fill=A(WH, a), anchor='rm' if r_ else 'lm', stroke_width=3, stroke_fill=(14, 20, 30, int(190 * a)))
        if head is not None: x, y = head; d.ellipse((x - 15, y - 15, x + 15, y + 15), fill=(255, 255, 255, 255)); d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(*S[k]['col'], 255))
        i_ = ease(t / .4) * (1 - ease((t - INTRO + .45) / .4))
        if i_ > 0:
            ti = st.cfg.get('title') or st.tx['title']; su = st.cfg.get('subtitle') or (s.period() if not ti.isdigit() else st.tx['sub'])
            T(540, 720, ti, fitf(ti, 'x', 230 if len(ti) < 7 else 170), A(WH, i_), 'mm'); T(540, 880, su, fitf(su, 'b', 62), A(WH, i_), 'mm')
        km = st.km[k] + (st.km[k + 1] - st.km[k]) * f if t >= INTRO else 0; g = lambda b: st.gkm[b][k] + (st.gkm[b][k + 1] - st.gkm[b][k]) * f if t >= INTRO else 0
        e = ease((t - st.body_end - .5) / .6)
        if hud * (1 - e) > 0:
            a = hud * (1 - e); T(540, 130, s.day(S[k]['day']), font('b', 58), A(WH, a)); T(540, 205, f'{s.num(km)} km', font('x', 150), A(WH, a))
            top = max([st.gkm[b][-1] for b in st.bars] + [1]); n = len(st.bars); hh = 74 if n < 4 else 58; y = 1800 - n * hh
            for b in st.bars:
                v = g(b); T(318, y + 24, st.tx[b], font('b', 38), A(WH, a), 'rm'); wd = 470 * v / top; d.rounded_rectangle((342, y + 4, 342 + max(8, wd), y + 44), 9, fill=A(MODE_COLOR[b], a)); T(342 + max(8, wd) + 16, y + 24, f'{s.num(v)} km', font('b', 36), A(WH, a), 'lm'); y += hh
        for c, a0, a1 in st.chaps:
            nm = st.trips[c]['name']; a = ease((t - a0) / .3) * (1 - ease((t - max(a1, a0 + 1.1) + .15) / .3))
            if a > 0 and nm and not (len(st.trips) == 1 and st.n < 60 and nm == st.cfg.get('title')): T(540, 1440 + 24 * (1 - a), nm, fitf(nm, 'x', 104), A(PALETTE[c % 12] if len(st.trips) > 1 else WH, a), 'mm')
        if e > 0:
            T(540, 130, s.num(st.km[-1]), font('x', 190), A(WH, e)); T(540, 335, st.cfg.get('closing') or f"{st.tx['km']} | {s.period()}", fitf(st.cfg.get('closing') or f"{st.tx['km']} | {s.period()}", 'b', 56), A(WH, e))
            al = sorted([b for b in MODE_COLOR if st.gkm[b][-1] >= 1], key=lambda b: -st.gkm[b][-1])[:6]; top = st.gkm[al[0]][-1]; y = 1800 - len(al) * 60
            if st.home and st.far > 30: T(540, y - 92, st.tx['far'].format(s.num(st.far)), font('b', 42), A(WH, ease((t - st.body_end - 1.6) / .5)))
            for r, b in enumerate(al):
                a = ease((t - st.body_end - .8 - .1 * r) / .5); v = st.gkm[b][-1]; wd = max(8, 440 * v / top * a); T(330, y + 24, st.tx[b], font('b', 38), A(WH, a), 'rm'); d.rounded_rectangle((354, y + 4, 354 + wd, y + 44), 9, fill=A(MODE_COLOR[b], a)); T(354 + wd + 16, y + 24, f'{s.num(v)} km', font('b', 36), A(WH, a), 'lm'); y += 60
        T(540, 1862, 'Google Timeline | Natural Earth | NASA Blue Marble', font('m', 20), A(WH, .4))
        o = np.asarray(ov).astype(np.float32); al = o[..., 3:] / 255; sh = cv2.GaussianBlur(cv2.resize(al[..., 0], (W // 4, H // 4)), (0, 0), 3); sh = np.clip(cv2.resize(sh, (W, H)) * .9, 0, .55)[..., None]
        img = np.clip(img, 0, 255) * (1 - sh) * (1 - al) + o[..., 2::-1] * al
        img *= min(1, t / .3 if t < .3 else 1, max(0, (st.dur - t) / .4))
        return np.clip(img, 0, 255).astype(np.uint8)


def ffmpeg():
    if shutil.which('ffmpeg'): return 'ffmpeg'
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def worker(path, jobs, stop):
    cv2.setNumThreads(1); fm = Film(path); d = os.path.join(fm.st.dir, 'parts')
    for p in jobs:
        if time.time() > stop: return
        o = os.path.join(d, f'{p:04d}.mp4')
        q = subprocess.Popen([ffmpeg(), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-threads', '1', o + '.tmp.mp4'], stdin=subprocess.PIPE)
        for f in range(p * PART, min(fm.st.nf, (p + 1) * PART)): q.stdin.write(fm.frame(f).tobytes())
        q.stdin.close()
        if q.wait() == 0: os.replace(o + '.tmp.mp4', o)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('what', choices=['preview', 'render']); ap.add_argument('config'); ap.add_argument('--max-seconds', type=int, default=240); ap.add_argument('--at', type=float, nargs='*'); o = ap.parse_args()
    if o.what == 'preview':
        fm = Film(o.config); st = fm.st; T = o.at or [1.2] + [INTRO + (st.body_end - INTRO) * (i + .5) / 10 for i in range(10)] + [st.dur - 1.5]; I = []
        for t in T: I.append(cv2.resize(fm.frame(int(t * FPS)), (405, 720), interpolation=cv2.INTER_AREA))
        while len(I) % 6: I.append(I[0] * 0)
        p = os.path.join(st.dir, 'preview.jpg'); cv2.imwrite(p, np.vstack([np.hstack(I[i:i + 6]) for i in range(0, len(I), 6)])); print(f'{p}  film length {st.dur:.0f} s, colours per ' + ('trip' if len(st.trips) > 1 else 'day/week/month') + f', moments {[round(t, 1) for t in T]}'); return
    st = Story_only(o.config); d = os.path.join(st.dir, 'parts'); mark = os.path.join(d, 'config'); now = open(o.config, encoding='utf-8').read(); os.makedirs(d, exist_ok=True)
    if not os.path.exists(mark) or open(mark, encoding='utf-8').read() != now:      # settings changed: start over
        for f in glob.glob(os.path.join(d, '*')): os.remove(f)
        open(mark, 'w', encoding='utf-8').write(now)
    n = math.ceil(st.nf / PART); todo = [p for p in range(n) if not os.path.exists(os.path.join(d, f'{p:04d}.mp4'))]; stop = time.time() + o.max_seconds; k = min(2, os.cpu_count() or 1, max(1, len(todo)))
    if todo:
        P = [mp.Process(target=worker, args=(o.config, todo[i::k], stop)) for i in range(k)]; [p.start() for p in P]; [p.join() for p in P]
        todo = [p for p in range(n) if not os.path.exists(os.path.join(d, f'{p:04d}.mp4'))]
        if any(p.exitcode for p in P) and todo: sys.exit(f'A part failed (exit codes {[p.exitcode for p in P]}). {len(todo)} of {n} parts left; run the same command again.')
        if todo: print(f'NOT DONE: {n - len(todo)} of {n} parts ready. Run the same command again.'); return
    lst = os.path.join(d, 'list.txt'); open(lst, 'w').write(''.join(f"file '{p:04d}.mp4'\n" for p in range(n))); out = os.path.join(st.dir, 'film.mp4'); cmd = [ffmpeg(), '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst]
    if st.cfg.get('music', True): wav = os.path.join(d, 'music.wav'); music.make(wav, st.dur, [c[1] for c in st.chaps], INTRO, OUTRO); cmd += ['-i', wav, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '160k', '-shortest']
    subprocess.run(cmd + ['-c:v', 'copy', '-movflags', '+faststart', out], check=True); print(f'DONE {out}  {st.dur:.0f} s, {os.path.getsize(out) / 1e6:.0f} MB')


def Story_only(path):
    Story.rad = json.load(open(path, encoding='utf-8')).get('hide_radius_m', 500) / 1000
    return Story(path)


if __name__ == '__main__': main()
