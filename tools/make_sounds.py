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


def _pail_clank(t, rng, at, amp):
    """The iron pail's handle and rim: two small, bright metal rings."""
    out = np.zeros_like(t)
    for f, d, a in ((1180, 0.09, 1.0), (1730, 0.06, 0.6), (2650, 0.04, 0.35)):
        tt = np.maximum(t - at, 0)
        out += np.sin(2 * np.pi * f * rng.uniform(0.97, 1.03) * tt) * np.exp(-tt / d) * a * (t >= at)
    return out * amp + click(t, rng, at, 0.003, 2000, 7000, amp * 0.3)


def bucket_fill(rng):
    """Scooping water: a quick dip, a deep gulp and a few rising bubbles."""
    t = t_axis(0.7)
    out = _pail_clank(t, rng, 0.0, 0.25)
    out += puff(t, rng, 0.04, 0.01, 0.1, 200, 2400, 0.8)
    # The gulp: a low pitch sliding up as the pail fills.
    tt = np.maximum(t - 0.08, 0)
    f = 140 + 260 * np.clip(tt / 0.35, 0, 1)
    out += np.sin(2 * np.pi * np.cumsum(f / RATE)) * env(tt, 0.02, 0.18) * (t >= 0.08) * 0.5
    for i in range(7):
        at = 0.12 + rng.random() * 0.4
        b = np.maximum(t - at, 0)
        bf = rng.uniform(500, 1100) * (1 + 2.5 * b)
        out += np.sin(2 * np.pi * np.cumsum(bf / RATE)) * np.exp(-b / 0.02) * (t >= at) * 0.18
    return out


def bucket_empty(rng):
    """Pouring water out: a soft glug, then a short splashing pour."""
    t = t_axis(0.8)
    out = _pail_clank(t, rng, 0.0, 0.2)
    for i in range(3):
        at = 0.04 + i * 0.09
        tt = np.maximum(t - at, 0)
        f = rng.uniform(180, 240) * (1 + 1.5 * tt)
        out += np.sin(2 * np.pi * np.cumsum(f / RATE)) * env(tt, 0.01, 0.06) * (t >= at) * 0.4
    pour = band(rng.standard_normal(len(t)), 400, 5000) * np.clip((t - 0.1) / 0.05, 0, 1) * np.exp(-np.maximum(t - 0.35, 0) / 0.12)
    out += pour * 0.35
    return out + _at(splash(rng), 0.18, len(t)) * 0.5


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
    """A wooden door swinging open, Minecraft style: the latch lifts with a small
    metal tick, the hinge gives a short dry wooden creak, and the door knocks
    softly as it stops. Short (under half a second) and close up."""
    t = t_axis(0.5)
    out = latch(t, rng, 0.0, 0.35)
    out += creak(t, rng, 0.03, 0.26, rng.uniform(55, 70), rng.uniform(95, 120), 0.8)
    f = rng.uniform(160, 200)
    out += knock(t, rng, 0.27, f, 8, 0.05, 0.35) + knock(t, rng, 0.27, f * 2.3, 7, 0.03, 0.18)
    return room(out, rng, 0.12, 0.08)


def door_close(rng):
    """A wooden door shutting: a solid, hollow wooden thump with a little
    rattle, and the latch clicking home right after."""
    t = t_axis(0.4)
    f = rng.uniform(120, 150)
    out = knock(t, rng, 0.0, f, 7, 0.09, 1.0) + knock(t, rng, 0.0, f * 2.2, 8, 0.05, 0.55)
    out += knock(t, rng, 0.0, f * 3.9, 7, 0.025, 0.25) + thud(t, rng, 0.0, 0.05, 0.8, 50, 260)
    out += knock(t, rng, rng.uniform(0.028, 0.04), f * 1.1, 8, 0.03, 0.25)
    out += latch(t, rng, rng.uniform(0.012, 0.02), 0.5)
    return room(out, rng, 0.12, 0.08)


def latch(t, rng, at, amp):
    """A small metal latch: a bright tick with two short metal rings."""
    tt = np.maximum(t - at, 0)
    ring = modes(tt, rng, [rng.uniform(2900, 3300), rng.uniform(4600, 5200)], [0.012, 0.008], [0.5, 0.3]) * (t >= at)
    return (click(t, rng, at, 0.002, 2000, 9000, 1.0) + ring) * amp


def creak(t, rng, at, length, rate0, rate1, amp):
    """A dry wooden creak: the hinge sticks and slips, each slip a tiny knock
    through the door's wooden body, faster as it gives."""
    exc = np.zeros_like(t)
    time = at
    while time < at + length:
        u = (time - at) / length
        rate = rate0 + (rate1 - rate0) * u
        k = int(time * RATE)
        if k < len(t):
            exc[k] += np.sin(np.pi * u) ** 0.6 * rng.uniform(0.5, 1.0)
        time += 1.0 / rate * rng.uniform(0.85, 1.15)
    body = resonator(exc, rng.uniform(380, 460), 7) * 6 + resonator(exc, rng.uniform(950, 1150), 6) * 4 \
        + resonator(exc, rng.uniform(2100, 2500), 5) * 2
    return band(body, 150, 5000) * amp


# ------------------------------------------------------------------ critters

def bee_buzz(rng):
    """A bumblebee drifting past your ear: soft wing hum, no harsh edges. It
    swells and fades like something flying by, with a gentle pitch drop as it
    passes (Doppler), and wobbles a little as it flies. Played very quietly
    and only within a few blocks."""
    dur = rng.uniform(1.3, 1.7)
    t = t_axis(dur)
    u = t / dur
    f0 = rng.uniform(150, 175) * (1 + 0.03 * np.tanh((0.5 - u) * 6))
    wobble = band(rng.standard_normal(len(t)), 0, 6, 1.0)
    wobble /= np.max(np.abs(wobble)) + 1e-9
    f0 = f0 * (1 + 0.015 * wobble)
    phase = np.cumsum(f0 / RATE)
    # Wing beats: a soft, rounded pulse rather than a sharp saw.
    wings = np.sin(2 * np.pi * phase) + 0.5 * np.sin(4 * np.pi * phase + 0.6) + 0.22 * np.sin(6 * np.pi * phase + 1.1) \
        + 0.1 * np.sin(8 * np.pi * phase + 2.0)
    air = band(rng.standard_normal(len(t)), 200, 1800) * 0.05
    hum = band(wings + air, 90, 2600)
    hum = tilt(hum, -3)
    swell = np.sin(np.pi * u) ** 1.6 * (1 + 0.15 * wobble)
    return hum * swell


def voice(t, rng, f0, formants, rough=0.0, breath=0.05):
    """An animal's voice: a pulse at f0 (Hz, per sample) shaped by the mouth's
    resonances. formants: [(freq, q, gain)]. rough adds a growl (pulses every
    other cycle), breath a bit of air."""
    jitter = band(rng.standard_normal(len(t)), 0, 30, 1.0)
    jitter /= np.max(np.abs(jitter)) + 1e-9
    phase = np.cumsum(f0 * (1 + 0.012 * jitter) / RATE)
    src = 2 * (phase % 1.0) - 1
    src = band(src, 0, 4500)
    if rough:
        src *= 1 + rough * np.sign(np.sin(np.pi * phase))
    src += band(rng.standard_normal(len(t)), 300, 5000) * breath
    out = np.zeros_like(t)
    for f, q, g in formants:
        out += resonator(src, f, q) * g
    return out


def glide(t, points):
    """A smooth line through (time, value) points."""
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


def cow_say(rng):
    """A long, warm moo: lips closed (mmm), opening to a round 'ooo', pitch
    rising a little and sinking as it trails off."""
    dur = rng.uniform(1.2, 1.6)
    t = t_axis(dur)
    base = rng.uniform(88, 104)
    f0 = glide(t, [(0, base * 0.95), (dur * 0.3, base * 1.25), (dur * 0.7, base * 1.1), (dur, base * 0.8)])
    open_ = np.clip((t - 0.15) / 0.3, 0, 1)
    closed = voice(t, rng, f0, [(230, 4, 3.0), (900, 6, 0.3)], 0.0, 0.02)
    mouth = voice(t, rng, f0, [(420, 5, 3.0), (820, 6, 2.0), (2400, 8, 0.4)], 0.0, 0.04)
    out = closed * (1 - open_) + mouth * open_
    return room(out * env(t, 0.12, dur * 0.9) * np.clip((dur - t) / 0.25, 0, 1), rng, 0.2, 0.1)


def cow_hurt(rng):
    """A short, startled moo, higher and sharper than its call."""
    dur = rng.uniform(0.45, 0.6)
    t = t_axis(dur)
    base = rng.uniform(135, 160)
    f0 = glide(t, [(0, base), (0.1, base * 1.15), (dur, base * 0.75)])
    out = voice(t, rng, f0, [(500, 5, 3.0), (950, 6, 2.2), (2500, 8, 0.6)], 0.15, 0.08)
    return room(out * env(t, 0.02, dur * 0.6), rng, 0.15, 0.08)


def _grunt(t, rng, at, length, base, squeal=False):
    tt = t - at
    on = (tt >= 0) & (tt < length)
    if squeal:
        f0 = np.interp(tt, [0, length * 0.3, length], [base, base * 1.3, base * 0.8])
        form = [(950, 5, 2.5), (1900, 6, 2.0), (3000, 7, 0.8)]
        rough, breath = 0.1, 0.12
    else:
        f0 = np.interp(tt, [0, length * 0.4, length], [base, base * 1.1, base * 0.85])
        form = [(560, 4, 3.0), (1250, 5, 1.6), (2600, 6, 0.5)]
        rough, breath = 0.6, 0.25
    v = voice(t, rng, np.maximum(f0, 40), form, rough, breath)
    shape = np.where(on, np.sin(np.pi * np.clip(tt / length, 0, 1)) ** 0.7, 0)
    return v * shape


def pig_say(rng):
    """Oink: one to three quick, snorty nasal grunts."""
    t = t_axis(0.8)
    base = rng.uniform(110, 135)
    out = np.zeros_like(t)
    at = 0.0
    for i in range(rng.integers(1, 4)):
        length = rng.uniform(0.12, 0.2)
        out += _grunt(t, rng, at, length, base * rng.uniform(0.95, 1.1))
        at += length + rng.uniform(0.04, 0.08)
    return room(out, rng, 0.15, 0.08)


def pig_hurt(rng):
    """A short squeal."""
    t = t_axis(0.45)
    return room(_grunt(t, rng, 0.0, rng.uniform(0.28, 0.38), rng.uniform(420, 520), True), rng, 0.15, 0.08)


def pig_death(rng):
    """A longer squeal that falls away."""
    t = t_axis(0.9)
    return room(_grunt(t, rng, 0.0, rng.uniform(0.65, 0.8), rng.uniform(380, 450), True), rng, 0.2, 0.1)


def _baa(t, rng, length, base, tremble):
    f0 = glide(t, [(0, base * 0.9), (0.06, base * 1.05), (length, base * 0.88)])
    f0 = f0 * (1 + tremble * np.sin(2 * np.pi * rng.uniform(7.5, 9.5) * t))
    b = np.clip((t - 0.03) / 0.06, 0, 1)
    closed = voice(t, rng, f0, [(300, 4, 2.0)], 0.0, 0.02)
    open_ = voice(t, rng, f0, [(720, 5, 3.0), (1450, 6, 2.2), (2700, 7, 0.8)], 0.05, 0.06)
    out = closed * (1 - b) + open_ * b
    shake = 1 + 0.35 * np.sin(2 * np.pi * rng.uniform(7.5, 9.5) * t)
    return out * shake * env(t, 0.02, length * 0.7) * np.clip((length - t) / 0.12, 0, 1)


def sheep_say(rng):
    """Baa: a bleat that trembles, opening from a soft 'b' to 'aa'."""
    length = rng.uniform(0.65, 0.9)
    t = t_axis(length)
    return room(_baa(t, rng, length, rng.uniform(250, 300), 0.06), rng, 0.15, 0.08)


def sheep_hurt(rng):
    """A short, high, startled bleat."""
    length = rng.uniform(0.35, 0.45)
    t = t_axis(length)
    return room(_baa(t, rng, length, rng.uniform(330, 380), 0.08), rng, 0.15, 0.08)


def hoof_step(rng):
    """A hoof on soft ground: a dull thump and a little crunch of grass."""
    t = t_axis(0.18)
    return thud(t, rng, 0.0, 0.03, 1.0, 50, 260) + crunch(t, rng, 0.003, 60, 0.05, 1200, 5000, (0.0006, 0.002), 0.12)


def attack(rng):
    """Your arm swinging and landing a hit, like Minecraft's attack sound: a
    short whoosh and a soft, padded thump."""
    t = t_axis(0.25)
    u = np.clip(t / 0.12, 0, 1)
    sweep = np.zeros_like(t)
    whoosh = rng.standard_normal(len(t))
    for lo, hi, a, b in [(300, 900, 0.0, 0.5), (700, 1800, 0.3, 0.8), (1400, 3200, 0.6, 1.0)]:
        w = np.clip((u - a) / (b - a), 0, 1)
        sweep += band(whoosh, lo, hi) * np.sin(np.pi * w) * ((u >= a) & (u <= b))
    sweep *= np.where(t < 0.12, 1, np.exp(-(t - 0.12) / 0.02)) * 0.6
    hit = thud(t, rng, 0.1, 0.04, 1.0, 60, 400) + click(t, rng, 0.1, 0.006, 600, 3000, 0.3)
    return sweep + hit


# ------------------------------------------------- survival: you and monsters

def player_hurt(rng):
    """Getting hurt: a soft, short 'oof' with a padded thump, gentle rather
    than gory (our cozy take on Minecraft's hurt sound)."""
    dur = rng.uniform(0.28, 0.36)
    t = t_axis(dur)
    base = rng.uniform(190, 230)
    f0 = glide(t, [(0, base * 1.15), (0.05, base), (dur, base * 0.72)])
    v = voice(t, rng, f0, [(640, 5, 3.0), (1150, 6, 1.6), (2500, 8, 0.4)], 0.05, 0.25)
    v *= env(t, 0.008, dur * 0.4)
    hit = thud(t, rng, 0.0, 0.04, 0.9, 60, 380)
    return room(v + hit, rng, 0.12, 0.08)


def eat(rng):
    """One bite while eating: a quick, wet crunch (played every 4 ticks)."""
    t = t_axis(0.16)
    c = crunch(t, rng, 0.0, 90, 0.08, 700, 5200, (0.0004, 0.0018))
    body = thud(t, rng, 0.0, 0.03, 0.5, 120, 600)
    return room(c + body, rng, 0.08, 0.05)


def burp(rng):
    """A small, cute burp after you finish eating."""
    dur = rng.uniform(0.35, 0.45)
    t = t_axis(dur)
    base = rng.uniform(95, 115)
    f0 = glide(t, [(0, base), (dur * 0.4, base * 1.15), (dur, base * 0.85)])
    v = voice(t, rng, f0, [(420, 4, 3.0), (900, 5, 1.6)], 0.8, 0.15)
    return room(v * env(t, 0.03, dur * 0.5), rng, 0.12, 0.08)


def _moan(t, rng, dur, base, rise, growl, shape=1.0):
    f0 = glide(t, [(0, base * 0.9), (dur * 0.35, base * rise), (dur, base * 0.75)]) * shape
    shut = voice(t, rng, f0, [(300, 4, 2.6), (800, 6, 0.6)], growl, 0.15)
    open_ = voice(t, rng, f0, [(520, 4, 3.0), (980, 5, 1.8), (2300, 7, 0.4)], growl, 0.2)
    o = np.clip((t - dur * 0.15) / (dur * 0.3), 0, 1) * np.clip((dur - t) / (dur * 0.3), 0, 1)
    return (shut * (1 - o) + open_ * o) * env(t, dur * 0.12, dur * 0.7) * np.clip((dur - t) / 0.12, 0, 1)


def zombie_say(rng):
    """A zombie: a slow, hollow, groaning 'uuurgh', low and wobbly."""
    dur = rng.uniform(1.0, 1.4)
    t = t_axis(dur)
    wob = 1 + 0.04 * np.sin(2 * np.pi * rng.uniform(4, 6) * t)
    out = _moan(t, rng, dur, rng.uniform(78, 92), 1.2, 0.7, wob)
    return room(out, rng, 0.25, 0.14)


def zombie_hurt(rng):
    """A zombie being hit: a short, gruff grunt."""
    dur = rng.uniform(0.35, 0.45)
    t = t_axis(dur)
    out = _moan(t, rng, dur, rng.uniform(105, 120), 1.15, 0.9)
    return room(out + thud(t, rng, 0.0, 0.03, 0.4), rng, 0.15, 0.1)


def zombie_death(rng):
    """A long groan that sinks away."""
    dur = rng.uniform(1.3, 1.6)
    t = t_axis(dur)
    sink = glide(t, [(0, 1.0), (dur, 0.6)])
    return room(_moan(t, rng, dur, rng.uniform(85, 95), 1.25, 0.8, sink), rng, 0.25, 0.14)


def _rattle(t, rng, at, count, spread, freq=(900, 1600)):
    out = np.zeros_like(t)
    times = at + np.sort(rng.random(count)) * spread
    for a in times:
        out += knock(t, rng, a, rng.uniform(*freq), 12, 0.02, rng.uniform(0.4, 1.0))
    return out


def skeleton_say(rng):
    """A skeleton: a dry, hollow clatter of bones knocking together."""
    t = t_axis(0.7)
    out = _rattle(t, rng, 0.0, rng.integers(9, 15), 0.45)
    return room(out, rng, 0.12, 0.1)


def skeleton_hurt(rng):
    """A skeleton being hit: a sharp knock and a quick rattle."""
    t = t_axis(0.45)
    out = knock(t, rng, 0.0, rng.uniform(600, 800), 8, 0.05, 1.5) + _rattle(t, rng, 0.03, 8, 0.25, (1100, 2000))
    return room(out, rng, 0.12, 0.1)


def skeleton_death(rng):
    """Bones tumbling into a heap."""
    t = t_axis(1.0)
    out = _rattle(t, rng, 0.0, 26, 0.75, (500, 1700)) + thud(t, rng, 0.05, 0.06, 0.6)
    return room(out, rng, 0.18, 0.12)


def bow_shoot(rng):
    """A bow: the string's twang and the arrow's whoosh."""
    t = t_axis(0.5)
    f = rng.uniform(150, 175)
    string = modes(t, rng, [f, f * 2.01, f * 3.03, f * 4.1], [0.09, 0.06, 0.04, 0.03], [1.0, 0.5, 0.25, 0.12], 0.01)
    string *= env(t, 0.001, 0.08)
    whoosh = band(noise(t, rng), 900, 4000) * np.sin(np.pi * np.clip(t / 0.25, 0, 1)) ** 2 * 0.35
    return room(string + whoosh + click(t, rng, 0.0, 0.004, 1500, 6000, 0.4), rng, 0.1, 0.06)


def arrow_hit(rng):
    """An arrow landing: a hard, short thunk."""
    t = t_axis(0.25)
    out = knock(t, rng, 0.0, rng.uniform(380, 480), 6, 0.05, 1.2) + click(t, rng, 0.0, 0.003, 2000, 7000, 0.4)
    return room(out, rng, 0.08, 0.05)


def burn(rng):
    """A monster caught in the sun: a soft fizzing crackle."""
    t = t_axis(0.6)
    fizz = band(noise(t, rng), 2500, 9000) * (0.6 + 0.4 * np.sin(np.pi * t / 0.6)) * 0.3
    pops = grains(t, rng, 26, 0.0, 0.55, 800, 6000, (0.0004, 0.0015))
    return room(fizz + pops, rng, 0.1, 0.06)


def sleep(rng):
    """Lying down in bed: a soft rustle of blankets."""
    t = t_axis(0.8)
    return puff(t, rng, 0.0, 0.25, 0.25, 300, 2400, 0.8) + grains(t, rng, 80, 0.05, 0.6, 900, 4000)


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
    "bee_buzz": bee_buzz, "cow_say": cow_say, "cow_hurt": cow_hurt, "pig_say": pig_say, "pig_hurt": pig_hurt,
    "pig_death": pig_death, "sheep_say": sheep_say, "sheep_hurt": sheep_hurt, "hoof_step": hoof_step,
    "attack": attack, "bucket_fill": bucket_fill, "bucket_empty": bucket_empty,
    "player_hurt": player_hurt, "eat": eat, "burp": burp, "zombie_say": zombie_say, "zombie_hurt": zombie_hurt,
    "zombie_death": zombie_death, "skeleton_say": skeleton_say, "skeleton_hurt": skeleton_hurt,
    "skeleton_death": skeleton_death, "bow_shoot": bow_shoot, "arrow_hit": arrow_hit, "burn": burn, "sleep": sleep,
})
VARIANTS_OF.update({"bucket_fill": 2, "bucket_empty": 2, "bee_buzz": 3, "cow_hurt": 3, "pig_hurt": 3, "pig_death": 2, "sheep_say": 3,
                    "sheep_hurt": 3, "hoof_step": 4, "attack": 3, "player_hurt": 3, "eat": 3, "burp": 1,
                    "zombie_say": 3, "zombie_hurt": 2, "zombie_death": 1, "skeleton_say": 3, "skeleton_hurt": 2,
                    "skeleton_death": 1, "bow_shoot": 2, "arrow_hit": 3, "burn": 2, "sleep": 1})

# How loud each sound file is in the game, before the per-use volume (dB).
VOLUME = {"bee_buzz": -14, "hoof_step": -12, "attack": -6, "cow_say": -4, "pig_say": -3, "sheep_say": -4,
          "ui_click": -10, "pickup": -6, "leaves_rustle": -5, "craft": -6, "swim": -8, "splash": -3,
          "bucket_fill": -5, "bucket_empty": -5, "eat": -7, "burp": -6, "zombie_say": -4, "skeleton_say": -6,
          "burn": -10, "sleep": -8, "arrow_hit": -5, "bow_shoot": -4, "player_hurt": -3}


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
