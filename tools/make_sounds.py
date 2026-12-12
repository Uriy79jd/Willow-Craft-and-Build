#!/usr/bin/env python3
"""Makes Willow's sound effects from scratch, so every sound is our own.

Each sound is built from simple physical ideas: a knock rings the material's
own tones (wood low and warm, stone short and dull, glass high and long),
crumbly things are thousands of tiny grains, leaves are many little ticks
inside a soft rustle. A small room echo glues it together.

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


# --------------------------------------------------------------- materials

def wood_knock(t, rng, weight=1.0, bright=1.0):
    """A plank or log being set down or struck."""
    base = rng.uniform(150, 210) / weight ** 0.3
    ring = modes(t, rng, [base, base * 2.32, base * 3.9, base * 5.6, base * 8.1],
                 [0.09, 0.055, 0.035, 0.022, 0.012], [1.0, 0.6, 0.35 * bright, 0.2 * bright, 0.1 * bright])
    hit = band(noise(t, rng), 400, 4000 * bright) * env(t, 0.0005, 0.006) * 0.9
    body = band(noise(t, rng), 80, 400) * env(t, 0.001, 0.03) * 0.6
    return ring + hit + body


def stone_knock(t, rng, weight=1.0):
    base = rng.uniform(380, 520) / weight ** 0.2
    ring = modes(t, rng, [base, base * 1.71, base * 2.66, base * 4.1, base * 5.9],
                 [0.03, 0.022, 0.016, 0.01, 0.007], [0.7, 0.5, 0.4, 0.25, 0.15], spread=0.08)
    grit = band(noise(t, rng), 1200, 8000) * env(t, 0.0005, 0.01) * 0.45
    thud = band(noise(t, rng), 60, 300) * env(t, 0.001, 0.04) * 1.4
    scrape = grains(t, rng, 60, 0.003, 0.05, 2000, 9000, shape=2.0) * 0.3
    return tilt(ring + grit + scrape, -1.0) + thud


def glass_ring(t, rng, size=1.0):
    base = rng.uniform(1800, 2400) / size
    ring = modes(t, rng, [base, base * 2.08, base * 2.94, base * 4.3, base * 5.2],
                 [0.35, 0.22, 0.16, 0.09, 0.06], [0.5, 0.35, 0.25, 0.15, 0.1], spread=0.03)
    tick = band(noise(t, rng), 3000, 12000) * env(t, 0.0003, 0.003) * 0.8
    thud = band(noise(t, rng), 100, 600) * env(t, 0.001, 0.02) * 0.6
    return ring * 0.6 + tick + thud


# ------------------------------------------------------------------ sounds
# Each returns one variant, given its own random generator.

def wood_place(rng):
    t = t_axis(0.45)
    return room(wood_knock(t, rng) + 0.25 * wood_knock(np.maximum(t - rng.uniform(0.012, 0.02), 0), rng, 0.8), rng)


def wood_break(rng):
    t = t_axis(0.6)
    knock = wood_knock(t, rng, 0.9, 1.4)
    crack = grains(t, rng, 140, 0.0, 0.08, 600, 7000, size=(0.0004, 0.002), shape=2.5) * 1.6
    splinter = grains(t, rng, 40, 0.03, 0.25, 1500, 9000, size=(0.0003, 0.0012), shape=1.8) * 0.8
    return room(knock + crack + splinter, rng)


def wood_hit(rng):
    """An axe biting into a trunk."""
    t = t_axis(0.5)
    chop = band(noise(t, rng), 300, 6000) * env(t, 0.0003, 0.01) * 1.5
    trunk = modes(t, rng, [rng.uniform(95, 120), 240, 410, 690], [0.12, 0.07, 0.04, 0.02], [1.0, 0.6, 0.3, 0.15])
    bark = grains(t, rng, 70, 0.0, 0.05, 800, 6000, shape=2.0)
    return room(chop + trunk + bark, rng, 0.25, 0.15)


def stone_place(rng):
    t = t_axis(0.35)
    return room(stone_knock(t, rng), rng)


def stone_break(rng):
    t = t_axis(0.55)
    hit = stone_knock(t, rng, 1.2)
    rubble = grains(t, rng, 260, 0.01, 0.35, 900, 9000, size=(0.001, 0.006), shape=2.2) * 1.2
    chunks = sum(stone_knock(np.maximum(t - d, 0), rng, 0.6) * (t > d) * 0.25
                 for d in rng.uniform(0.05, 0.3, 4))
    return room(hit + rubble + chunks, rng)


def glass_place(rng):
    t = t_axis(0.9)
    return room(glass_ring(t, rng), rng, 0.25, 0.18)


def glass_break(rng):
    t = t_axis(1.2)
    smash = band(noise(t, rng), 1500, 14000) * env(t, 0.0005, 0.05) * 1.2
    shards = np.zeros_like(t)
    for d in rng.uniform(0.0, 0.5, 26) ** 1.6:
        shard = glass_ring(t, rng, rng.uniform(0.5, 1.4)) * rng.uniform(0.1, 0.4)
        shards += np.roll(shard, int(d * RATE)) * (t >= d)
    tinkle = grains(t, rng, 300, 0.05, 0.8, 4000, 14000, size=(0.0002, 0.001), shape=2.0) * 0.5
    thud = band(noise(t, rng), 80, 400) * env(t, 0.001, 0.03)
    return room(smash + shards + tinkle + thud, rng, 0.3, 0.2)


def soil_dig(rng):
    t = t_axis(0.45)
    crumble = grains(t, rng, 500, 0.0, 0.22, 150, 3000, size=(0.002, 0.009), shape=1.8) * 1.5
    thump = band(noise(t, rng), 50, 250) * env(t, 0.002, 0.05) * 1.6
    trickle = grains(t, rng, 160, 0.08, 0.3, 1500, 6000, size=(0.0005, 0.002)) * 0.3
    return room(tilt(crumble, -1.5) + thump + trickle, rng)


def soil_place(rng):
    t = t_axis(0.35)
    pat = band(noise(t, rng), 60, 900) * env(t, 0.002, 0.035) * 1.5
    crumble = grains(t, rng, 220, 0.0, 0.12, 200, 2500, size=(0.002, 0.007), shape=2.0)
    return room(pat + crumble, rng)


def sand_dig(rng):
    t = t_axis(0.5)
    hiss = grains(t, rng, 1400, 0.0, 0.3, 1500, 9000, size=(0.0003, 0.0015), shape=1.5)
    pour = band(noise(t, rng), 2000, 8000) * env(t, 0.03, 0.12) * 0.25
    soft = band(noise(t, rng), 80, 500) * env(t, 0.003, 0.04) * 0.7
    return room(hiss + pour + soft, rng)


def leaves_rustle(rng):
    """Shaking a tree: a swell of leaves that settles down."""
    length = rng.uniform(1.1, 1.4)
    t = t_axis(length + 0.3)
    swell = np.clip(t / 0.18, 0, 1) * np.exp(-np.maximum(t - 0.25, 0) / (length * 0.38))
    shimmer = band(noise(t, rng), 1800, 9000) * swell * 0.35
    shimmer *= 1 + 0.6 * np.sin(2 * np.pi * rng.uniform(5, 7) * t) * swell
    ticks = grains(t, rng, 2600, 0.0, length, 1500, 10000, size=(0.0003, 0.0018), shape=1.6) * 1.1
    ticks *= swell + 0.1
    branch = modes(t, rng, [rng.uniform(70, 90), 180, 310], [0.15, 0.08, 0.05], [0.5, 0.3, 0.2]) * 0.5
    # Leaves are bright but not hissy: roll off the very top.
    return room(tilt(band(shimmer + ticks, 0, 9000), -2.0) + branch * env(t, 0.01, 0.2), rng, 0.3, 0.15)


def step_grass(rng):
    t = t_axis(0.3)
    crunch = grains(t, rng, 420, 0.0, 0.12, 900, 8000, size=(0.0004, 0.002), shape=1.7)
    swish = band(noise(t, rng), 2000, 7000) * env(t, 0.01, 0.05) * 0.3
    heel = band(noise(t, rng), 60, 300) * env(t, 0.002, 0.025) * 0.9
    return room(crunch + swish + heel, rng, 0.12, 0.08)


def step_sand(rng):
    t = t_axis(0.32)
    shh = grains(t, rng, 900, 0.0, 0.16, 1200, 8000, size=(0.0003, 0.0012), shape=1.4)
    slide = band(noise(t, rng), 2500, 7000) * env(t, 0.02, 0.07) * 0.25
    heel = band(noise(t, rng), 60, 250) * env(t, 0.003, 0.03) * 0.6
    return room(shh + slide + heel, rng, 0.12, 0.08)


def step_stone(rng):
    t = t_axis(0.25)
    click = band(noise(t, rng), 1200, 7000) * env(t, 0.0004, 0.005) * 0.5
    thud = band(noise(t, rng), 70, 500) * env(t, 0.001, 0.025) * 1.4
    grit = grains(t, rng, 70, 0.0, 0.05, 2000, 8000, shape=2.0) * 0.3
    return room(tilt(click + grit, -1.5) + thud, rng, 0.2, 0.12)


def step_wood(rng):
    t = t_axis(0.3)
    knock = wood_knock(t, rng, 1.6, 0.6) * 0.7
    heel = band(noise(t, rng), 60, 300) * env(t, 0.001, 0.02)
    return room(knock + heel, rng, 0.2, 0.12)


def step_soil(rng):
    t = t_axis(0.28)
    pat = band(noise(t, rng), 60, 700) * env(t, 0.002, 0.03) * 1.3
    crumble = grains(t, rng, 200, 0.0, 0.08, 300, 3500, size=(0.001, 0.005), shape=2.0) * 0.8
    return room(pat + crumble, rng, 0.12, 0.08)


def tree_creak(rng):
    """The trunk giving way: a stretched, groaning creak."""
    length = rng.uniform(0.9, 1.3)
    t = t_axis(length)
    pitch = rng.uniform(70, 95) * (1 + 0.5 * t / length + 0.15 * np.sin(2 * np.pi * 1.3 * t))
    phase = np.cumsum(2 * np.pi * pitch / RATE)
    # Stick-slip: sharp little pulses, like a door hinge or a bending branch.
    pulses = (np.sin(phase) > 0.92).astype(float)
    pulses = band(pulses, 100, 3000)
    body = modes(t, rng, [210, 340, 560, 820], [0.03, 0.03, 0.02, 0.015], [1, 0.7, 0.5, 0.3])
    tone = np.fft.irfft(np.fft.rfft(pulses) * np.fft.rfft(body, len(t)), len(t))
    shape = np.clip(t / 0.15, 0, 1) * np.clip((length - t) / 0.2, 0, 1)
    snaps = grains(t, rng, 30, length * 0.5, length * 0.5, 800, 6000, size=(0.0005, 0.002), shape=0.6) * 1.5
    return room(tone / (np.max(np.abs(tone)) + 1e-9) * shape + snaps, rng, 0.35, 0.2)


def tree_fall(rng):
    """The tree hitting the ground: a whoosh, a heavy thump and a leafy crash."""
    t = t_axis(2.2)
    whoosh_env = np.clip(t / 0.5, 0, 1) ** 2 * (t < 0.55)
    whoosh = band(noise(t, rng), 300, 2500) * whoosh_env * 0.35
    hit_at = 0.55
    th = np.maximum(t - hit_at, 0) * (t >= hit_at)
    thump = band(noise(t, rng), 30, 160) * env(th, 0.003, 0.18) * (t >= hit_at) * 4.5
    boom = np.sin(2 * np.pi * rng.uniform(42, 55) * th) * np.exp(-th / 0.3) * (t >= hit_at) * 2.6
    trunk = modes(th, rng, [90, 160, 255, 420], [0.25, 0.15, 0.08, 0.05], [0.8, 0.5, 0.3, 0.2]) * (t >= hit_at)
    crash = grains(t, rng, 3500, hit_at, 1.1, 1200, 9000, size=(0.0004, 0.002), shape=2.4) * 0.6
    twigs = grains(t, rng, 160, hit_at, 0.6, 700, 6000, size=(0.0005, 0.003), shape=2.0) * 1.0
    bounce = band(noise(t, rng), 40, 200) * env(np.maximum(t - hit_at - 0.22, 0), 0.003, 0.08) * (t >= hit_at + 0.22) * 1.0
    leafy = tilt(band(crash + twigs, 0, 9000), -2.0)
    return room(whoosh + thump + boom + trunk + leafy + bounce, rng, 0.5, 0.2)


def pickup(rng):
    """A soft, round pop as something lands in your pockets."""
    t = t_axis(0.18)
    f0 = rng.uniform(520, 640)
    sweep = f0 * (1 + 0.9 * (1 - np.exp(-t / 0.03)))
    tone = np.sin(np.cumsum(2 * np.pi * sweep / RATE)) * env(t, 0.003, 0.045)
    tone += 0.3 * np.sin(np.cumsum(2 * np.pi * sweep * 2 / RATE)) * env(t, 0.002, 0.025)
    puff = band(noise(t, rng), 800, 5000) * env(t, 0.001, 0.008) * 0.2
    return room(tone + puff, rng, 0.15, 0.1)


def craft(rng):
    """Two quick wooden taps and a warm little chime."""
    t = t_axis(0.9)
    taps = wood_knock(t, rng, 1.3, 0.8) * 0.6
    second = rng.uniform(0.09, 0.12)
    taps += np.roll(wood_knock(t, rng, 1.1, 0.9) * 0.7, int(second * RATE)) * (t >= second)
    chime_t = np.maximum(t - 0.22, 0)
    note = rng.choice([523.25, 587.33, 659.25])
    chime = (np.sin(2 * np.pi * note * chime_t) + 0.4 * np.sin(2 * np.pi * note * 2 * chime_t)
             + 0.15 * np.sin(2 * np.pi * note * 3.01 * chime_t)) * env(chime_t, 0.004, 0.25) * (t >= 0.22) * 0.35
    return room(taps + chime, rng, 0.3, 0.2)


def ui_click(rng):
    t = t_axis(0.08)
    tick = modes(t, rng, [rng.uniform(1800, 2100), 3400], [0.012, 0.006], [0.6, 0.3])
    tap = band(noise(t, rng), 1000, 6000) * env(t, 0.0003, 0.003) * 0.4
    return tick + tap


def door_open(rng):
    t = t_axis(0.7)
    latch = band(noise(t, rng), 1500, 8000) * env(t, 0.0004, 0.005) * 0.8
    latch += modes(t, rng, [2400, 3700], [0.02, 0.012], [0.4, 0.2])
    hinge_t = np.maximum(t - 0.06, 0)
    pitch = rng.uniform(320, 400) * (1 + 0.25 * hinge_t)
    pulses = band((np.sin(np.cumsum(2 * np.pi * pitch / RATE)) > 0.95).astype(float), 300, 5000)
    hinge = pulses * np.clip(hinge_t / 0.05, 0, 1) * np.exp(-hinge_t / 0.3) * (t >= 0.06) * 0.6
    swing = band(noise(t, rng), 200, 1500) * env(hinge_t, 0.05, 0.2) * 0.12
    return room(latch + hinge + swing, rng, 0.25, 0.15)


def door_close(rng):
    t = t_axis(0.6)
    thud = wood_knock(t, rng, 1.8, 0.7) * 1.2
    frame = band(noise(t, rng), 50, 250) * env(t, 0.002, 0.06) * 1.2
    latch_t = np.maximum(t - 0.02, 0)
    latch = modes(latch_t, rng, [2600, 4100], [0.025, 0.012], [0.35, 0.2]) * (t >= 0.02)
    return room(thud + frame + latch, rng, 0.25, 0.15)


SOUNDS = {
    "wood_place": wood_place, "wood_break": wood_break, "wood_hit": wood_hit,
    "stone_place": stone_place, "stone_break": stone_break,
    "glass_place": glass_place, "glass_break": glass_break,
    "soil_dig": soil_dig, "soil_place": soil_place, "sand_dig": sand_dig,
    "leaves_rustle": leaves_rustle,
    "step_grass": step_grass, "step_sand": step_sand, "step_stone": step_stone,
    "step_wood": step_wood, "step_soil": step_soil,
    "tree_creak": tree_creak, "tree_fall": tree_fall,
    "pickup": pickup, "craft": craft, "ui_click": ui_click,
    "door_open": door_open, "door_close": door_close,
}

# How loud each plays in the game (decibels), so footsteps sit under knocks.
VOLUME = {
    "step_grass": -10, "step_sand": -11, "step_stone": -11, "step_wood": -10, "step_soil": -11,
    "ui_click": -12, "pickup": -8, "leaves_rustle": -4, "tree_fall": 0, "tree_creak": -5,
    "craft": -6, "glass_break": -3,
}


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
        files = [f"{name}_{i + 1}.wav" for i in range(VARIANTS)]
        manifest[name] = {"files": files, "volume_db": VOLUME.get(name, -2)}
        if name not in names:
            continue
        for i, file in enumerate(files):
            rng = np.random.default_rng(sum(map(ord, name)) * 31 + i)
            write_wav(os.path.join(out, file), finish(SOUNDS[name](rng)))
        print("made", name)
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)


if __name__ == "__main__":
    main()
