"""A small, self-made soundtrack (no rights to worry about): warm pads, soft beat, no high tones."""
import wave
import numpy as np

SR = 44100
CHORDS = [(57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62)]
ROOTS = [33, 29, 36, 31]


def band(x, lo, hi):
    f = np.fft.rfft(x); w = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f / (1 + (w / hi) ** 6) * (1 - 1 / (1 + (w / max(lo, 1)) ** 6)), len(x))


def make(path, dur, hits=(), start=2.6, end=6.0, seed=3):
    """hits: moments (s) that deserve an accent, such as the start of a trip."""
    rng = np.random.default_rng(seed); n = int(dur * SR); mix = np.zeros(n + SR)
    T = lambda d: np.arange(int(d * SR)) / SR
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def put(t, x, g=1.0):
        i = int(max(0, t) * SR); k = min(len(x), len(mix) - i)
        if k > 0: mix[i:i + k] += x[:k] * g

    def kick(): t = T(.3); return np.sin(2 * np.pi * (48 * t + 5.5 * (1 - np.exp(-t * 28)))) * np.exp(-t * 10)
    def snap(): t = T(.2); return band(rng.normal(size=len(t)), 400, 1500) * np.exp(-t * 20)
    def pluck(m): t = T(.7); f = hz(m); return (np.sin(2 * np.pi * f * t) + .2 * np.sin(4 * np.pi * f * t) * np.exp(-t * 14)) * np.exp(-t * 6) * np.minimum(1, t / .012)
    def pad(ms, d): t = T(d); return sum(np.sin(2 * np.pi * hz(m) * (1 + q) * t + rng.random() * 6) for m in ms for q in (-.002, .002)) / len(ms) * np.minimum(1, t / .3) * np.minimum(1, (d - t) / .3)
    def bass(m): t = T(.42); return np.tanh(1.7 * np.sin(2 * np.pi * hz(m) * t)) * np.minimum(1, t / .006) * np.minimum(1, (.42 - t) / .05)

    K, S = kick(), snap()
    put(0, pad(CHORDS[0], start + .6), .32); put(start, K, 1.0)
    t = start; b = 0; stop = dur - end
    while t < stop - .01:                         # 120 bpm
        c = (b // 4) % 4
        if b % 4 == 0: put(t, pad(CHORDS[c], min(2.3, stop - t + .4)), .20)
        put(t, K, .75); put(t + .25, bass(ROOTS[c]), .20); put(t, bass(ROOTS[c]), .22)
        if b % 2 == 1: put(t, S, .16)
        if b >= 8: put(t, pluck(CHORDS[c][b % 3]), .13); put(t + .25, pluck(CHORDS[c][(b + 1) % 3]), .09)
        t += .5; b += 1
    for h in hits: put(h, S, .3); put(h, pad((57, 64, 69), 1.4), .16)
    put(stop, K, 1.1); put(stop, pad((45, 52, 57, 60, 64), end - .1), .42)
    for q in range(int(end) - 1): put(stop + .5 + q * .75, pluck((57, 60, 64, 69)[q % 4]), .15)
    x = band(mix[:n], 28, 2400); x *= np.minimum(1, np.arange(n) / (.05 * SR)) * np.minimum(1, (n - np.arange(n)) / (.9 * SR))
    x = np.tanh(x / np.percentile(np.abs(x), 99.5) * .9) * .8
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
