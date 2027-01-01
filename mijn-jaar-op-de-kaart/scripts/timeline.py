"""Read a Google Maps Timeline export (Android, iPhone or older Takeout) into one simple shape.

load(path) -> dict with
  acts   : list of dicts  t0, t1, off, type, km, a, b      (a trip with one means of transport)
  points : array [t, lat, lon] sorted by time
  visits : list of dicts  t0, t1, off, lat, lon, kind      (a stay at a place)
All times are epoch seconds; `off` is the local UTC offset in seconds.
"""
import io, json, math, os, re, zipfile
from datetime import datetime, timezone
import numpy as np

EARTH = 6371.0


def hav(a, b):
    """Distance in km between two (lat, lon) pairs."""
    p, q = math.radians(a[0]), math.radians(b[0])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * EARTH * math.asin(min(1, math.sqrt(h)))


def _time(s):
    d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp(), d.utcoffset().total_seconds()


def _latlng(v):
    """Accepts '52.1°, 5.1°', 'geo:52.1,5.1' or {'latLng': ...}."""
    if isinstance(v, dict):
        v = v.get('latLng') or v.get('point')
    m = re.findall(r'-?\d+(?:\.\d+)?', str(v or ''))
    return (float(m[0]), float(m[1])) if len(m) >= 2 else None


def _kind(s):
    return re.sub(r'[\s-]+', '_', str(s or 'UNKNOWN_ACTIVITY_TYPE').strip()).upper()


def _new_format(segs, out):
    for s in segs:
        if 'startTime' not in s:
            continue
        t0, off = _time(s['startTime'])
        t1 = _time(s.get('endTime', s['startTime']))[0]
        if s.get('startTimeTimezoneUtcOffsetMinutes') is not None:
            off = float(s['startTimeTimezoneUtcOffsetMinutes']) * 60
        if 'activity' in s:
            a = s['activity']
            p, q = _latlng(a.get('start')), _latlng(a.get('end'))
            if p and q:
                out['acts'].append(dict(t0=t0, t1=t1, off=off, type=_kind((a.get('topCandidate') or {}).get('type')),
                                        km=float(a.get('distanceMeters') or 0) / 1000, a=p, b=q))
        elif 'visit' in s:
            v = s['visit']
            if int(float(v.get('hierarchyLevel') or 0)) > 0:
                continue
            c = v.get('topCandidate') or {}
            p = _latlng(c.get('placeLocation'))
            if p:
                out['visits'].append(dict(t0=t0, t1=t1, off=off, lat=p[0], lon=p[1], kind=_kind(c.get('semanticType') or 'UNKNOWN')))
        elif 'timelinePath' in s:
            for x in s['timelinePath']:
                p = _latlng(x.get('point'))
                if not p:
                    continue
                t = _time(x['time'])[0] if 'time' in x else t0 + 60 * float(x.get('durationMinutesOffsetFromStartTime') or 0)
                out['points'].append((t, p[0], p[1]))


def _old_format(objs, out):
    def dur(d):
        if 'startTimestamp' in d:
            return _time(d['startTimestamp'])[0], _time(d['endTimestamp'])[0]
        return float(d['startTimestampMs']) / 1000, float(d['endTimestampMs']) / 1000

    def loc(d):
        return (d['latitudeE7'] / 1e7, d['longitudeE7'] / 1e7) if d and 'latitudeE7' in d else None
    for o in objs:
        if 'activitySegment' in o:
            a = o['activitySegment']
            p, q = loc(a.get('startLocation')), loc(a.get('endLocation'))
            if not (p and q and a.get('duration')):
                continue
            t0, t1 = dur(a['duration'])
            off = round(p[1] / 15) * 3600
            out['acts'].append(dict(t0=t0, t1=t1, off=off, type=_kind(a.get('activityType')), km=float(a.get('distance') or 0) / 1000, a=p, b=q))
            raw = (a.get('simplifiedRawPath') or {}).get('points') or []
            way = (a.get('waypointPath') or {}).get('waypoints') or []
            for x in raw:
                t = _time(x['timestamp'])[0] if 'timestamp' in x else float(x.get('timestampMs', t0 * 1000)) / 1000
                out['points'].append((t, x['latE7'] / 1e7, x['lngE7'] / 1e7))
            if not raw:
                for i, x in enumerate(way):
                    out['points'].append((t0 + (t1 - t0) * (i + 1) / (len(way) + 1), x['latE7'] / 1e7, x['lngE7'] / 1e7))
        elif 'placeVisit' in o:
            v = o['placeVisit']
            p = loc(v.get('location'))
            if p and v.get('duration'):
                t0, t1 = dur(v['duration'])
                k = _kind((v['location'].get('semanticType') or 'UNKNOWN').replace('TYPE_', ''))
                out['visits'].append(dict(t0=t0, t1=t1, off=round(p[1] / 15) * 3600, lat=p[0], lon=p[1], kind=k))


def _feed(data, out):
    if isinstance(data, list):
        _new_format(data, out)
    elif 'semanticSegments' in data:
        _new_format(data['semanticSegments'], out)
    elif 'timelineObjects' in data:
        _old_format(data['timelineObjects'], out)
    else:
        return False
    return True


def load(path):
    out = dict(acts=[], points=[], visits=[])
    found = False
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith('.json'):
                    try:
                        found |= _feed(json.load(io.TextIOWrapper(z.open(n), 'utf-8')), out)
                    except (ValueError, KeyError, TypeError, AttributeError):
                        pass
    else:
        with open(path, encoding='utf-8') as f:
            found = _feed(json.load(f), out)
    if not found or not out['acts']:
        raise SystemExit('NO_TIMELINE: this file holds no trips. Ask for the Timeline export made on the phone (see references/export.md).')
    seen = set()
    acts = []
    for a in sorted(out['acts'], key=lambda a: a['t0']):
        k = (round(a['t0']), round(a['t1']))
        if a['t1'] >= a['t0'] and k not in seen:
            seen.add(k)
            acts.append(a)
    out['acts'] = acts
    out['visits'].sort(key=lambda v: v['t0'])
    p = np.array(sorted(set(out['points'])), float).reshape(-1, 3)
    out['points'] = p
    return out


def local_date(t, off):
    return datetime.fromtimestamp(t + off, timezone.utc).date()


def track(a, points):
    """[(lat, lon), ...] for one trip. A flight is a great circle; everything else follows the measured points."""
    if a['type'] == 'FLYING':
        return arc(a['a'], a['b'])
    i, j = np.searchsorted(points[:, 0], [a['t0'], a['t1']])
    q = [a['a']] + [(r[1], r[2]) for r in points[i:j]] + [a['b']]
    keep = [q[0]]
    for k in range(1, len(q) - 1):           # drop lone spikes: far out and straight back
        d1, d2, d3 = hav(keep[-1], q[k]), hav(q[k], q[k + 1]), hav(keep[-1], q[k + 1])
        if not (d1 + d2 > 4 * d3 + 6):
            keep.append(q[k])
    return keep + [q[-1]]


def arc(a, b, step=60):
    v = lambda p: np.array([math.cos(math.radians(p[0])) * math.cos(math.radians(p[1])), math.cos(math.radians(p[0])) * math.sin(math.radians(p[1])), math.sin(math.radians(p[0]))])
    A, B = v(a), v(b)
    w = math.acos(max(-1, min(1, float(A @ B))))
    if w < 1e-4:
        return [a, b]
    n = max(2, int(w * EARTH / step))
    o = []
    for k in range(n + 1):
        x = (math.sin(w * (1 - k / n)) * A + math.sin(w * k / n) * B) / math.sin(w)
        o.append((math.degrees(math.asin(x[2])), math.degrees(math.atan2(x[1], x[0]))))
    return o


def world(assets):
    """The bundled map: three files with land, water and lines, read as one."""
    out = {}
    for part in ('land', 'water', 'lines'):
        with np.load(os.path.join(assets, f'map-{part}.npz')) as z: out.update({k: z[k] for k in z.files})
    return out
