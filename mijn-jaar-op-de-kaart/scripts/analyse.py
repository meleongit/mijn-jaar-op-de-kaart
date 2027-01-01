"""Step 1. Look at the timeline, pick the period, find the trips and flag what looks wrong.

  python analyse.py FILE                                   -> which years/months are in the file
  python analyse.py FILE --start 2026-01-01 --end 2026-12-31 --lang nl --out work
                                                           -> work/config.json + a readable report
"""
import argparse, collections, json, math, os, secrets, sys
from datetime import date, timedelta
import numpy as np
from timeline import load, hav, local_date, track, arc, world

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
ON_FOOT = ('WALKING', 'RUNNING', 'HIKING', 'ON_FOOT')
MOTOR = {'IN_PASSENGER_VEHICLE', 'IN_VEHICLE', 'IN_TAXI', 'MOTORCYCLING'}
RAIL = {'IN_TRAIN', 'IN_SUBWAY', 'IN_TRAM', 'IN_BUS', 'IN_FUNICULAR', 'IN_CABLECAR', 'IN_GONDOLA_LIFT'}


def group(t):
    if t in ON_FOOT: return 'walk'
    if t == 'CYCLING': return 'bike'
    if t in ('SKIING', 'SNOWBOARDING'): return 'ski'
    if t in ('SAILING', 'BOATING', 'KAYAKING', 'ROWING', 'IN_FERRY'): return 'boat'
    if t in MOTOR: return 'car'
    if t in RAIL: return 'rail'
    if t == 'FLYING': return 'fly'
    return 'other'


def places():
    return json.load(open(os.path.join(ASSETS, 'places.json'), encoding='utf-8'))


def nearest(P, lat, lon):
    """The town people would name: the biggest one close by, else the nearest."""
    c = math.cos(math.radians(lat))
    near = []
    for p in P['places']:
        if abs(p['lat'] - lat) < 1.6 and abs(p['lon'] - lon) * c < 1.6:
            near.append((hav((lat, lon), (p['lat'], p['lon'])), p))
    if not near: return None
    close = [x for x in near if x[0] < 12]
    return max(close, key=lambda x: x[1]['pop'])[1] if close else min(near, key=lambda x: x[0])[1]


def clean(tl, fixes=()):
    """Apply the user's corrections, fix impossible speeds and fill gaps. Returns trips and a list of doubts."""
    fx = {f['start']: f for f in fixes}
    acts, doubts, prev = [], [], None
    for a in tl['acts']:
        a = dict(a)
        a['id'] = int(a['t0'])
        a['path'] = None
        straight = hav(a['a'], a['b'])
        if a['km'] <= 0: a['km'] = straight
        h = max((a['t1'] - a['t0']) / 3600, 1 / 60)
        v = a['km'] / h
        g = group(a['type'])
        why = None
        f = fx.get(a['id'])
        if f:
            if f.get('exclude'): prev = a; continue
            a['type'] = f.get('type', a['type'])
            a['km'] = float(f.get('km', a['km']))
        elif g == 'walk' and v > 15 or g == 'bike' and v > 45 and a['km'] > 3:
            a['type'] = 'UNKNOWN_ACTIVITY_TYPE'
        elif g == 'walk' and a['km'] > 25: why = 'very long walk, maybe a boat, bike or car'
        elif g == 'bike' and a['km'] > 130: why = 'very long bike ride'
        elif g == 'ski' and a['km'] > 90: why = 'very long ski day'
        elif g in ('car', 'rail', 'other') and v > 330 and a['km'] > 300: why = 'too fast for the ground, maybe a flight'
        elif g != 'fly' and a['km'] > 40 and a['km'] > 6 * max(straight, 5) and h < 3: why = 'distance far above the straight line'
        if why: doubts.append(dict(id=a['id'], date=str(local_date(a['t0'], a['off'])), type=a['type'], km=round(a['km'], 1), hours=round(h, 1), why=why))
        if prev is not None:
            d = hav(prev['b'], a['a'])
            if d > 3:                          # the phone was off or lost its way
                k = dict(t0=prev['t1'], t1=max(a['t0'], prev['t1'] + 1), off=a['off'], type='FLYING' if d > 700 else 'GAP', km=d, a=prev['b'], b=a['a'], id=int(prev['t1']) + 1, path=None, gap=True)
                f = fx.get(k['id'])
                if f and f.get('type'): k['type'] = f['type']
                if not (f and f.get('exclude')):
                    acts.append(k)
                    if d > 150 and not f: doubts.append(dict(id=k['id'], date=str(local_date(k['t0'], k['off'])), type=k['type'], km=round(d), hours=round((k['t1'] - k['t0']) / 3600, 1), why='missing piece, drawn as a straight line'))
        acts.append(a)
        prev = a
    return acts, doubts


def water_test():
    """Returns f(lat, lon) -> True when the point is sea or a big lake."""
    import cv2
    z = world(ASSETS); layers = []
    for n in ('land', 'lakes'):
        xy = z[n + '_xy']; e = np.cumsum(z[n + '_n']); layers.append([(p.min(0), p.max(0), p.astype(np.float32).reshape(-1, 1, 2)) for p in np.split(xy, e[:-1])])
    def inside(layer, x, y):
        return sum(cv2.pointPolygonTest(p, (float(x), float(y)), False) > 0 for lo, hi, p in layer if lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]) % 2 == 1
    return lambda la, lo: not inside(layers[0], lo * 1e4, la * 1e4) or inside(layers[1], lo * 1e4, la * 1e4)


def odd_places(sel, points):
    """Walking on water is sailing, and skiing in summer usually is too."""
    wet = water_test(); out = []
    for a in sel:
        g = group(a['type']); why = None
        if g in ('walk', 'bike') and a['km'] > 3 and not a.get('gap'):
            q = track(a, points); q = q[::max(1, len(q) // 12)]
            if len(q) > 2 and np.mean([wet(*p) for p in q]) > .6: why = 'over water, probably sailing or a ferry'
        elif g == 'ski' and (5 <= local_date(a['t0'], a['off']).month <= 11) == (a['a'][0] > 0): why = 'skiing outside the winter season, often this is sailing'
        if why: out.append(dict(id=a['id'], date=str(local_date(a['t0'], a['off'])), type=a['type'], km=round(a['km'], 1), hours=round((a['t1'] - a['t0']) / 3600, 1), why=why))
    return out


def key(lat, lon): return (round(lat / .003), round(lon / .0045))


def homes(tl, d0, d1):
    """Most-slept place in the period (or in the whole file when the period is all holiday)."""
    def score(lo, hi):
        c = collections.Counter(); xy = collections.defaultdict(list)
        for v in tl['visits']:
            d = local_date(v['t0'], v['off'])
            if not lo <= d <= hi: continue
            nights = max(0, (local_date(v['t1'] - 3 * 3600, v['off']) - local_date(v['t0'] - 3 * 3600, v['off'])).days)
            k = key(v['lat'], v['lon']); w = min(nights, 21) + (3 if 'HOME' in v['kind'] else 0)
            if w: c[k] += w; xy[k].append((v['lat'], v['lon']))
        return [(n, tuple(np.median(xy[k], 0))) for k, n in c.most_common(3)]
    wide = score(d0 - timedelta(400), d1 + timedelta(400))
    return wide[0][1] if wide else None


def night_positions(tl, acts, d0, d1):
    ev = sorted([(v['t0'], v['lat'], v['lon'], v['off']) for v in tl['visits']] + [(a['t1'], *a['b'], a['off']) for a in acts])
    ts = np.array([e[0] for e in ev]); out = {}
    d = d0
    while d <= d1:
        base = (d - date(1970, 1, 1)).days * 86400 + 27 * 3600      # 03:00 the next morning, local
        i = int(np.searchsorted(ts, base - (ev[-1][3] if ev else 0), 'right')) - 1
        if i >= 0: out[d] = (ev[i][1], ev[i][2])
        d += timedelta(1)
    return out


def find_trips(tl, acts, home, d0, d1):
    if home is None: return []
    pos = night_positions(tl, acts, d0 - timedelta(1), d1)
    away = {d: hav(home, p) for d, p in pos.items()}
    runs, cur = [], None
    d = d0
    while d <= d1:
        if away.get(d, 0) > 30:
            if cur is None: cur = [d, d]
            cur[1] = d
        elif cur: runs.append(cur); cur = None
        d += timedelta(1)
    if cur: runs.append(cur)
    trips = [dict(start=a, end=min(b + timedelta(1), d1), nights=(b - a).days + 1) for a, b in runs]
    inside = lambda x: any(t['start'] <= x <= t['end'] for t in trips)
    far = collections.defaultdict(float)
    for a in acts:
        x = local_date(a['t0'], a['off'])
        if d0 <= x <= d1: far[x] = max(far[x], hav(home, a['b']))
    for x, km in far.items():
        if km > 170 and not inside(x): trips.append(dict(start=x, end=x, nights=0))
    for t in trips: t['far'] = max([far.get(t['start'] + timedelta(i), 0) for i in range((t['end'] - t['start']).days + 1)] + [0])
    trips.sort(key=lambda t: -(t['nights'] * .6 + t['far'] / 150))
    return sorted(trips[:12], key=lambda t: t['start'])


def name_trip(t, tl, acts, home, P, lang):
    w = collections.Counter(); ctry = collections.Counter(); xy = {}
    for v in tl['visits']:
        d = local_date(v['t0'], v['off'])
        if t['start'] <= d <= t['end'] and hav(home, (v['lat'], v['lon'])) > 25:
            p = nearest(P, v['lat'], v['lon'])
            if p:
                h = min(v['t1'] - v['t0'], 20 * 86400) / 3600; w[p['n']] += h; ctry[p['c']] += h; xy[p['n']] = p
    if not w:
        q = max((a['b'] for a in acts if t['start'] <= local_date(a['t0'], a['off']) <= t['end']), key=lambda b: hav(home, b), default=None)
        p = nearest(P, *q) if q else None
        return (p.get(lang, p['n']) if p else '?'), [], []
    top = [xy[n].get(lang, n) for n, _ in w.most_common(6)]
    cs = [P['countries'].get(c, {}).get(lang, c) for c, _ in ctry.most_common(5)]
    return (top[0] if list(w.values()) and max(w.values()) > .45 * sum(w.values()) else cs[0]), top, cs


def private_places(tl, home, d0, d1):
    """Home, work and other places seen so often that they should not be readable from the map."""
    days = collections.defaultdict(set); xy = collections.defaultdict(list); forced = set()
    for v in tl['visits']:
        d = local_date(v['t0'], v['off'])
        if d0 <= d <= d1:
            k = key(v['lat'], v['lon']); days[k].add(d); xy[k].append((v['lat'], v['lon']))
            if 'HOME' in v['kind'] or 'WORK' in v['kind']: forced.add(k)
    n = max(8, .08 * ((d1 - d0).days + 1))
    out = [tuple(np.median(xy[k], 0)) for k in days if k in forced or len(days[k]) >= n]
    if home: out.append(home)
    keep = []
    for p in out:
        if all(hav(p, q) > .12 for q in keep): keep.append(p)
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file'); ap.add_argument('--start'); ap.add_argument('--end'); ap.add_argument('--lang', default='en'); ap.add_argument('--out', default='work')
    o = ap.parse_args()
    tl = load(o.file)
    days = [local_date(a['t0'], a['off']) for a in tl['acts']]
    if not (o.start and o.end):
        c = collections.Counter(d.strftime('%Y-%m') for d in days); km = collections.Counter()
        for a, d in zip(tl['acts'], days): km[d.strftime('%Y-%m')] += a['km']
        print(f'FILE RANGE {min(days)} .. {max(days)}, {len(days)} trips')
        for m in sorted(c): print(f'  {m}  {c[m]:4d} trips {km[m]:8.0f} km')
        print('\nAsk which period to use, then run again with --start and --end.')
        return
    d0, d1 = date.fromisoformat(o.start), date.fromisoformat(o.end)
    if d1 < d0: sys.exit('End lies before start.')
    acts, doubts = clean(tl)
    sel = [a for a in acts if d0 <= local_date(a['t0'], a['off']) <= d1]
    if not sel: sys.exit(f'NO_TRIPS in {d0}..{d1}. The file runs from {min(days)} to {max(days)}.')
    doubts = [x for x in doubts if str(d0) <= x['date'] <= str(d1)]
    odd = odd_places(sel, tl['points']); ids = {x['id'] for x in odd}
    doubts = [x for x in doubts if x['id'] not in ids] + odd
    P = places(); home = homes(tl, d0, d1); trips = find_trips(tl, acts, home, d0, d1)
    tot = collections.Counter(); cnt = collections.Counter()
    for a in sel: tot[group(a['type'])] += a['km']; cnt[group(a['type'])] += 1
    lines = []
    for t in trips:
        t['name'], stops, cs = name_trip(t, tl, sel, home, P, o.lang)
        lines.append(f"  {t['start']} .. {t['end']}  {t['name']:<22} {t['far']:6.0f} km from home | stops: {', '.join(stops)} | countries: {', '.join(cs)}")
    n = (d1 - d0).days + 1
    act = [g for g in ('bike', 'walk', 'ski', 'boat') if tot[g] >= 3]
    bars = act if n > 60 and act else sorted([g for g in tot if tot[g] >= 1 and g != 'other'], key=lambda g: -tot[g])[:5]
    whole_year = d0.month == d0.day == 1 and (d1.month, d1.day) == (12, 31) and d0.year == d1.year
    cfg = dict(input=os.path.abspath(o.file), start=str(d0), end=str(d1), language=o.lang, title=str(d0.year) if whole_year else (trips[0]['name'] if len(trips) == 1 and n < 60 else ''), subtitle='', closing='', duration=None,
               color_by='auto', bars=bars, music=True, min_view_km=30, hide_radius_m=500, hide_extra=[], privacy_seed=secrets.randbelow(10 ** 9), trips=[dict(name=t['name'], start=str(t['start']), end=str(t['end'])) for t in trips], fixes=[], text={})
    os.makedirs(o.out, exist_ok=True)
    json.dump(cfg, open(os.path.join(o.out, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    miss = [str(d0 + timedelta(i)) for i in range(n) if (d0 + timedelta(i)) not in set(days)]
    print(f'PERIOD {d0} .. {d1} ({n} days), {len(sel)} trips, {sum(tot.values()):.0f} km; days without any trip: {len(miss)}')
    print('KM   ' + ', '.join(f'{g} {v:.0f} ({cnt[g]}x)' for g, v in tot.most_common()))
    print('TRIPS AWAY' + ('' if trips else ': none')); print('\n'.join(lines))
    print(f'DOUBTS ({len(doubts)}): ask the user about these, largest first')
    for x in sorted(doubts, key=lambda x: -x['km'])[:12]: print(f"  id {x['id']}  {x['date']}  {x['type']:<22} {x['km']:>7} km in {x['hours']} h: {x['why']}")
    print(f'\nWrote {o.out}/config.json')


if __name__ == '__main__': main()
