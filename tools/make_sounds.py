#!/usr/bin/env python3
"""Makes Willow's sound effects from scratch, so every sound is our own.

They follow how Minecraft's sounds work, without using any of its audio:
every material (grass, gravel/soil, sand, stone, wood, glass, snow) has a
set of short footstep sounds (6 versions) and a set of dig sounds (4
versions). The game plays the dig set when a block breaks or is placed (a
little lower, at 0.8 speed), the step set when you walk (quietly), and the
step set at half speed, very quietly, every 0.2 s while you hold to break.
Everything is dry, short and noisy, like foley recorded close up: crunchy
grains for grass and gravel, a soft hiss for sand, a hard click for stone,
a hollow knock for wood. No echo and no musical ringing.

    python3 tools/make_sounds.py [out_dir] [names...]

Writes out_dir/<name>_<n>.wav (44.1 kHz, 16 bit, mono) and manifest.json.
Only needs numpy.
"""
import json
import os
import sys
import wave

import numpy as np

RATE = 44100
VARIANTS = 4


# ------------------------------------------------------------------ helpers

def t_axis(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def band(signal, low, high, soft=0.25):
    """Keeps frequencies between low and high, with soft edges (FFT based)."""
    n = len(signal)
    spec = np.fft.rfft(signal)
    f = np.fft.rfftfreq(n, 1 / RATE)
    lo = 1.0 if low <= 0 else 1 / (1 + (low / np.maximum(f, 1)) ** (2 / soft))
    hi = 1.0 if high is None else 1 / (1 + (f / high) ** (2 / soft))
    return np.fft.irfft(spec * lo * hi, n)


def tilt(signal, db_per_octave):
    """Darker (negative) or brighter (positive) overall."""
    n = len(signal)
    spec = np.fft.rfft(signal)
    f = np.maximum(np.fft.rfftfreq(n, 1 / RATE), 20)
    return np.fft.irfft(spec * (f / 1000) ** (db_per_octave / 6.02), n)


def env(t, attack, decay):
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-np.maximum(t - attack, 0) / decay)


def modes(t, rng, freqs, decays, amps, spread=0.04):
    """A struck object: a few ringing tones, each fading at its own speed."""
    out = np.zeros_like(t)
    for f, d, a in zip(freqs, decays, amps):
        f *= 1 + rng.uniform(-spread, spread)
        phase = rng.uniform(0, 2 * np.pi)
        out += a * np.sin(2 * np.pi * f * t + phase) * np.exp(-t / d)
    return out


def grains(t, rng, count, start, length, low, high, size=(0.0008, 0.004), shape=None):
    """Many tiny clicks of filtered noise: dirt, sand, leaves, gravel."""
    out = np.zeros_like(t)
    n = len(t)
    times = start + rng.random(count) ** (shape or 1.0) * length
    for at in times:
        s = int(at * RATE)
        g = int(rng.uniform(*size) * RATE)
        if s + g >= n or g < 4:
            continue
        burst = rng.standard_normal(g) * np.hanning(g) * rng.uniform(0.3, 1.0)
        out[s:s + g] += burst
    return band(out, low, high)


def room(signal, rng, size=0.18, wet=0.12):
    """A small, soft room so sounds don't feel dry and flat."""
    n = int(size * RATE)
    ir_t = np.arange(n) / RATE
    ir = rng.standard_normal(n) * np.exp(-ir_t / (size / 5))
    ir = band(ir, 200, 6000)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    padded = np.concatenate([signal, np.zeros(n)])
    m = len(padded)
    verb = np.fft.irfft(np.fft.rfft(padded) * np.fft.rfft(ir, m), m)
    return padded * (1 - wet) + verb * wet


def finish(signal, peak_db=-3.0, fade=0.01):
    signal = signal - np.mean(signal)
    k = int(fade * RATE)
    if k and len(signal) > 2 * k:
        signal[-k:] *= np.linspace(1, 0, k)
    # Trim trailing silence.
    loud = np.where(np.abs(signal) > np.max(np.abs(signal)) * 0.002)[0]
    if len(loud):
        signal = signal[: loud[-1] + int(0.02 * RATE)]
    return signal / (np.max(np.abs(signal)) + 1e-9) * 10 ** (peak_db / 20)


def noise(t, rng):
    return rng.standard_normal(len(t))


# --------------------------------------------------------------- building

def resonator(signal, freq, q):
    """A two-pole resonant filter: makes a burst of noise 'knock' at freq."""
    w = 2 * np.pi * freq / RATE
    r = np.exp(-w / (2 * q))
    a1, a2 = -2 * r * np.cos(w), r * r
    out = np.zeros_like(signal)
    y1 = y2 = 0.0
    g = 1 - r
    for i, x in enumerate(signal):
        y = g * x - a1 * y1 - a2 * y2
        out[i] = y
        y2, y1 = y1, y
    return out


def crunch(t, rng, at, count, length, low, high, size=(0.0005, 0.0025), amp=1.0):
    """A footfall or dig in something crumbly: a quick swell of grains."""
    return grains(t, rng, count, at, length, low, high, size, shape=1.6) * amp


def puff(t, rng, at, attack, decay, low, high, amp=1.0):
    """A soft burst of filtered noise."""
    tt = np.maximum(t - at, 0)
    return band(noise(t, rng), low, high) * env(tt, attack, decay) * (t >= at) * amp


def thud(t, rng, at, decay, amp=1.0, low=60, high=320):
    return puff(t, rng, at, 0.0015, decay, low, high, amp)


def click(t, rng, at, decay, low, high, amp=1.0):
    return puff(t, rng, at, 0.0002, decay, low, high, amp)


def knock(t, rng, at, freq, q, decay, amp=1.0):
    """A hollow wooden knock: a click through a body resonance."""
    tt = np.maximum(t - at, 0)
    exc = noise(t, rng) * env(tt, 0.0003, 0.004) * (t >= at)
    body = resonator(exc, freq, q) * 8.0
    body *= np.exp(-tt / decay)
    return body * amp


# ---------------------------------------------------------- material sets

def grass_step(rng):
    t = t_axis(0.22)
    heel = crunch(t, rng, 0.0, 260, 0.07, 1000, 7000)
    toe = crunch(t, rng, rng.uniform(0.04, 0.06), 160, 0.06, 1300, 7500, amp=0.7)
    swish = puff(t, rng, 0.0, 0.006, 0.05, 2500, 8000, 0.25)
    return heel + toe + swish + thud(t, rng, 0, 0.02, 0.25)


def grass_dig(rng):
    t = t_axis(0.3)
    tear = crunch(t, rng, 0.0, 900, 0.16, 700, 7000, (0.0006, 0.003))
    tear2 = crunch(t, rng, rng.uniform(0.05, 0.08), 400, 0.1, 1200, 9000, amp=0.6)
    return tear + tear2 + thud(t, rng, 0, 0.05, 0.6, 70, 260) + puff(t, rng, 0, 0.01, 0.07, 2000, 7000, 0.2)


def gravel_step(rng):
    t = t_axis(0.22)
    a = crunch(t, rng, 0.0, 220, 0.08, 350, 5200, (0.001, 0.005))
    b = crunch(t, rng, rng.uniform(0.04, 0.065), 130, 0.07, 450, 5500, (0.001, 0.004), 0.7)
    return a + b + thud(t, rng, 0, 0.025, 0.45, 60, 250)


def gravel_dig(rng):
    t = t_axis(0.32)
    a = crunch(t, rng, 0.0, 700, 0.18, 250, 5000, (0.0012, 0.006))
    b = crunch(t, rng, rng.uniform(0.06, 0.1), 300, 0.12, 400, 6000, (0.001, 0.004), 0.6)
    return a + b + thud(t, rng, 0, 0.06, 0.9, 50, 220)


def sand_step(rng):
    t = t_axis(0.24)
    shuffle = puff(t, rng, 0.0, 0.018, 0.06, 700, 6000, 0.8)
    fine = crunch(t, rng, 0.005, 300, 0.11, 1500, 7000, (0.0004, 0.0015), 0.5)
    return shuffle + fine + thud(t, rng, 0, 0.02, 0.2, 60, 240)


def sand_dig(rng):
    t = t_axis(0.34)
    pour = puff(t, rng, 0.0, 0.02, 0.11, 500, 5500, 1.0)
    fine = crunch(t, rng, 0.0, 700, 0.2, 1200, 6500, (0.0004, 0.0018), 0.6)
    return pour + fine + thud(t, rng, 0, 0.04, 0.4, 50, 220)


def stone_step(rng):
    t = t_axis(0.16)
    tap = click(t, rng, 0.0, 0.006, 500, 6000, 1.0)
    body = thud(t, rng, 0.0, 0.022, 0.9, 120, 700)
    grit = crunch(t, rng, 0.002, 40, 0.03, 2500, 9000, (0.0003, 0.001), 0.35)
    return tilt(tap + grit, -1.5) + body


def stone_dig(rng):
    t = t_axis(0.3)
    out = np.zeros_like(t)
    at = 0.0
    for i in range(rng.integers(2, 4)):
        out += click(t, rng, at, 0.008, 400, 5500, 1.0 - i * 0.25)
        out += thud(t, rng, at, 0.03, 0.9 - i * 0.2, 100, 600)
        at += rng.uniform(0.018, 0.04)
    grit = crunch(t, rng, 0.004, 110, 0.07, 1500, 7000, (0.0004, 0.0016), 0.35)
    return tilt(out + grit, -1.0)


def wood_step(rng):
    t = t_axis(0.2)
    f = rng.uniform(220, 300)
    return knock(t, rng, 0.0, f, 9, 0.035) + knock(t, rng, 0.0, f * 2.4, 7, 0.02, 0.5) \
        + click(t, rng, 0, 0.004, 1500, 6000, 0.3)


def wood_dig(rng):
    t = t_axis(0.3)
    f = rng.uniform(170, 240)
    out = knock(t, rng, 0.0, f, 10, 0.05) + knock(t, rng, 0.0, f * 2.3, 8, 0.03, 0.5)
    lag = rng.uniform(0.02, 0.04)
    out += knock(t, rng, lag, f * 1.1, 9, 0.04, 0.6) + click(t, rng, 0, 0.005, 1200, 6000, 0.4)
    out += crunch(t, rng, 0.004, 80, 0.06, 1500, 6000, (0.0006, 0.002), 0.25)
    return out


def glass_dig(rng):
    """Glass breaking: a crash and a spray of little tinkles."""
    t = t_axis(0.45)
    out = puff(t, rng, 0.0, 0.001, 0.05, 2000, 11000, 0.9)
    for i in range(36):
        at = rng.random() ** 1.8 * 0.3
        f = rng.uniform(2500, 7500)
        tt = np.maximum(t - at, 0)
        out += np.sin(2 * np.pi * f * tt) * np.exp(-tt / rng.uniform(0.004, 0.025)) * (t >= at) * rng.uniform(0.1, 0.35)
    return out + thud(t, rng, 0, 0.03, 0.4, 100, 500)


def snow_step(rng):
    t = t_axis(0.24)
    squeak = crunch(t, rng, 0.0, 300, 0.1, 900, 5000, (0.0008, 0.003))
    return band(squeak, 0, 4500) + puff(t, rng, 0, 0.01, 0.05, 400, 3000, 0.3)


def snow_dig(rng):
    t = t_axis(0.3)
    return band(crunch(t, rng, 0.0, 700, 0.17, 700, 5000, (0.001, 0.004)), 0, 4500) + thud(t, rng, 0, 0.05, 0.4)


# ---------------------------------------------------------------- others

def leaves_rustle(rng):
    """Shaking a tree: a swell of leaves that settles down."""
    t = t_axis(0.7)
    flutter = (0.55 + 0.45 * np.sin(2 * np.pi * rng.uniform(9, 14) * t + rng.uniform(0, 6))) * env(t, 0.06, 0.22)
    hiss = band(noise(t, rng), 1800, 9500) * flutter * 0.6
    ticks = grains(t, rng, 700, 0.0, 0.5, 2500, 10000, (0.0003, 0.0012), shape=1.4) * 0.7
    return hiss + ticks


def tree_creak(rng):
    """The trunk giving way: a short, dry wooden creak."""
    t = t_axis(0.55)
    pitch = rng.uniform(140, 190) * (1 - 0.25 * t)
    phase = np.cumsum(2 * np.pi * pitch / RATE)
    pulses = (np.sin(phase) > 0.97).astype(float)
    body = band(pulses, 250, 3500) * env(t, 0.06, 0.18)
    return body + knock(t, rng, 0.42, 160, 9, 0.06, 0.8)


def tree_fall(rng):
    """The tree hitting the ground: a whoosh, a heavy thump and a leafy crash."""
    t = t_axis(0.9)
    whoosh = puff(t, rng, 0.0, 0.12, 0.08, 300, 2500, 0.25)
    hit = 0.15
    boom = thud(t, rng, hit, 0.12, 1.6, 40, 200) + knock(t, rng, hit, 110, 6, 0.09, 1.0)
    crash = crunch(t, rng, hit, 1600, 0.35, 900, 6500, (0.0005, 0.0025), 0.8)
    return whoosh + boom + crash


def wood_hit(rng):
    """An axe biting into a trunk."""
    t = t_axis(0.22)
    return knock(t, rng, 0.0, rng.uniform(260, 330), 8, 0.04) + click(t, rng, 0, 0.003, 2500, 9000, 0.6) \
        + crunch(t, rng, 0.002, 60, 0.03, 2000, 8000, (0.0003, 0.001), 0.3)


def pickup(rng):
    """Minecraft-style item pop: a tiny, round, rising blip."""
    t = t_axis(0.08)
    f0 = rng.uniform(520, 600)
    f = f0 * (1 + 0.9 * np.clip(t / 0.03, 0, 1))
    phase = np.cumsum(2 * np.pi * f / RATE)
    return np.sin(phase) * env(t, 0.002, 0.018) + click(t, rng, 0, 0.002, 1500, 6000, 0.15)


def splash(rng):
    t = t_axis(0.6)
    out = puff(t, rng, 0.0, 0.004, 0.13, 300, 7000, 1.0)
    for i in range(14):
        at = 0.03 + rng.random() * 0.35
        tt = np.maximum(t - at, 0)
        f = rng.uniform(450, 1300) * (1 + 3 * tt)
        out += np.sin(2 * np.pi * np.cumsum(f / RATE)) * np.exp(-tt / 0.015) * (t >= at) * 0.25
    return out


def swim(rng):
    t = t_axis(0.35)
    return puff(t, rng, 0.0, 0.05, 0.1, 250, 2600, 1.0) + puff(t, rng, 0.08, 0.03, 0.06, 600, 3500, 0.3)


def craft(rng):
    """Two quick wooden taps and a soft pop."""
    t = t_axis(0.3)
    return knock(t, rng, 0.0, 300, 9, 0.03) + knock(t, rng, 0.07, 340, 9, 0.03, 0.8) \
        + _at(pickup(rng), 0.14, len(t)) * 0.7


def _at(signal, seconds, length):
    """Places a short sound `seconds` into a buffer of `length` samples."""
    out = np.zeros(length)
    s = int(seconds * RATE)
    n = min(len(signal), length - s)
    out[s:s + n] = signal[:n]
    return out


def ui_click(rng):
    t = t_axis(0.06)
    return click(t, rng, 0, 0.004, 800, 5000, 1.0) + knock(t, rng, 0, 900, 6, 0.01, 0.4)


def door_open(rng):
    t = t_axis(0.45)
    latch = click(t, rng, 0, 0.004, 1500, 8000, 0.7)
    pitch = rng.uniform(300, 380) * (1 + 0.3 * t)
    pulses = band((np.sin(np.cumsum(2 * np.pi * pitch / RATE)) > 0.96).astype(float), 300, 4000)
    creak = pulses * env(np.maximum(t - 0.05, 0), 0.04, 0.15) * (t >= 0.05) * 0.5
    return latch + creak + knock(t, rng, 0.0, 240, 8, 0.03, 0.4)


def door_close(rng):
    t = t_axis(0.35)
    return knock(t, rng, 0.0, 170, 9, 0.06, 1.0) + thud(t, rng, 0, 0.05, 0.8) + click(t, rng, 0.015, 0.004, 1800, 8000, 0.4)


GROUPS = ["grass", "gravel", "sand", "stone", "wood", "snow"]
SOUNDS = {}
VARIANTS_OF = {}
for _g in GROUPS:
    SOUNDS[_g + "_step"] = globals()[_g + "_step"]
    SOUNDS[_g + "_dig"] = globals()[_g + "_dig"]
    VARIANTS_OF[_g + "_step"] = 6
SOUNDS.update({
    "glass_dig": glass_dig, "leaves_rustle": leaves_rustle, "tree_creak": tree_creak,
    "tree_fall": tree_fall, "wood_hit": wood_hit, "pickup": pickup, "splash": splash,
    "swim": swim, "craft": craft, "ui_click": ui_click, "door_open": door_open, "door_close": door_close,
})

# How loud each sound file is in the game, before the per-use volume (dB).
VOLUME = {"ui_click": -10, "pickup": -6, "leaves_rustle": -5, "craft": -6, "swim": -8, "splash": -3}


def write_wav(path, signal):
    data = (np.clip(signal, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "sounds"
    names = sys.argv[2:] or list(SOUNDS)
    os.makedirs(out, exist_ok=True)
    manifest = {}
    for name in SOUNDS:
        files = [f"{name}_{i + 1}.wav" for i in range(VARIANTS_OF.get(name, VARIANTS))]
        manifest[name] = {"files": files, "volume_db": VOLUME.get(name, 0)}
        if name not in names:
            continue
        for i, file in enumerate(files):
            rng = np.random.default_rng(sum(map(ord, name)) * 31 + i)
            write_wav(os.path.join(out, file), finish(SOUNDS[name](rng), peak_db=-1.5, fade=0.004))
        print("made", name)
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)


if __name__ == "__main__":
    main()
