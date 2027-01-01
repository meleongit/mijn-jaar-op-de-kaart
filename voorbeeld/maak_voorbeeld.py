"""Makes a completely invented timeline (iPhone format) so anyone can try the skill first."""
import json, math, random
from datetime import datetime, timedelta, timezone
random.seed(7); TZ = timezone(timedelta(hours=2)); out = []
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M:%S.000+02:00'); geo = lambda p: f'geo:{p[0]:.6f},{p[1]:.6f}'
def km(a, b): return math.hypot((a[0] - b[0]) * 111.2, (a[1] - b[1]) * 111.2 * math.cos(math.radians(a[0])))
def stay(t0, t1, p, kind='Unknown'): out.append(dict(startTime=iso(t0), endTime=iso(t1), visit=dict(hierarchyLevel='0', probability='0.9', topCandidate=dict(probability='0.9', semanticType=kind, placeID='demo', placeLocation=geo(p)))))
def move(t, a, b, how, v, wob=.12):
    d = km(a, b); L = d * (1.0 if how == 'flying' else 1.12); t1 = t + timedelta(hours=L / v); n = max(2, min(60, int(d / (.4 if d < 30 else 5)))); w = random.uniform(-wob, wob); pts = []
    for i in range(1, n):
        f = i / n; o = math.sin(math.pi * f) * w + math.sin(f * 17) * w * .12; pts.append(dict(point=geo((a[0] + (b[0] - a[0]) * f + (b[1] - a[1]) * o, a[1] + (b[1] - a[1]) * f - (b[0] - a[0]) * o)), durationMinutesOffsetFromStartTime=str(int(f * (t1 - t).total_seconds() / 60))))
    out.append(dict(startTime=iso(t), endTime=iso(t1), activity=dict(probability='0.9', start=geo(a), end=geo(b), distanceMeters=f'{L * 1000:.1f}', topCandidate=dict(type=how, probability='0.9'))))
    if how != 'flying': out.append(dict(startTime=iso(t), endTime=iso(t1), timelinePath=pts))
    return t1
HOME, WORK, SHOP = (52.0400, 5.6660), (51.9850, 5.9050), (52.0300, 5.6500)
day = datetime(2025, 5, 1, tzinfo=TZ); end = datetime(2025, 9, 30, tzinfo=TZ); holiday = datetime(2025, 7, 12, tzinfo=TZ)
def journey(d, stops):
    here = HOME; t = d + timedelta(hours=8)
    for how, v, there, hours, walks in stops:
        t = move(t, here, there, how, v); here = there; t0 = t
        for i in range(walks):
            q = (here[0] + random.uniform(-.03, .03), here[1] + random.uniform(-.03, .03)); s = d + timedelta(days=(t.date() - d.date()).days, hours=10 + 24 * i) if i else t + timedelta(hours=1); s = max(s, t + timedelta(minutes=30)); stay(t, s, here); t = move(s, here, q, random.choice(['walking', 'walking', 'cycling']), 6); stay(t, t + timedelta(hours=2), q); t = move(t + timedelta(hours=2), q, here, 'walking', 5)
        e = max(t + timedelta(hours=1), t0 + timedelta(hours=hours)); stay(t, e, here); t = e
    return t
while day < end:
    if day == holiday:
        t = journey(day, [('in train', 90, (52.3100, 4.7680), 2, 0), ('flying', 720, (41.2480, -8.6810), 1, 0), ('in subway', 35, (41.1500, -8.6100), 70, 3), ('in train', 85, (40.2100, -8.4290), 26, 1), ('in train', 100, (38.7170, -9.1400), 74, 3), ('in passenger vehicle', 80, (37.0190, -7.9300), 72, 2), ('flying', 740, (52.3100, 4.7680), 1, 0), ('in train', 90, HOME, 8, 0)]); day = datetime(t.year, t.month, t.day, tzinfo=TZ) + timedelta(days=1); continue
    if day.weekday() < 4:
        a = day + timedelta(hours=8, minutes=random.randint(0, 20)); stay(day, a, HOME, 'Home'); how, v = ('cycling', 19) if random.random() < .6 else ('in passenger vehicle', 48); t = move(a, HOME, WORK, how, v, .06); b = day + timedelta(hours=17); stay(t, b, WORK, 'Work'); t = move(b, WORK, HOME, how, v, .06); stay(t, day + timedelta(hours=24), HOME, 'Home')
    elif day.weekday() == 5 and random.random() < .5:
        c = random.choice([(52.09, 5.12), (51.84, 5.86), (52.37, 4.90), (52.51, 6.09)]); a = day + timedelta(hours=10); stay(day, a, HOME, 'Home'); t = move(a, HOME, c, 'in train', 80); stay(t, t + timedelta(hours=1), c); u = move(t + timedelta(hours=1), c, (c[0] + .02, c[1] + .02), 'walking', 5); stay(u, u + timedelta(hours=2), (c[0] + .02, c[1] + .02)); t = move(u + timedelta(hours=2), (c[0] + .02, c[1] + .02), HOME, 'in train', 80); stay(t, day + timedelta(hours=24), HOME, 'Home')
    else:
        a = day + timedelta(hours=11); stay(day, a, HOME, 'Home'); t = move(a, HOME, SHOP, 'walking', 5); stay(t, t + timedelta(hours=1), SHOP); t = move(t + timedelta(hours=1), SHOP, HOME, 'walking', 5); stay(t, day + timedelta(hours=24), HOME, 'Home')
    day += timedelta(days=1)
json.dump(out, open('voorbeeld-tijdlijn.json', 'w')); print(len(out))
