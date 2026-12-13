#!/usr/bin/env python3
"""The day-and-night sounds, strung together the way the game plays them:
eating an apple (a munch every 4 ticks, then a burp), getting hurt, a zombie
groaning, getting hit and falling, a skeleton rattling and shooting, a
monster burning in the sun, and lying down to sleep.

    python3 tools/make_life_sound_demo.py sounds out.wav
"""
import json
import sys
import wave

import numpy as np

R = 44100


def main():
    folder, out_path = sys.argv[1], sys.argv[2]
    man = json.load(open(f"{folder}/manifest.json"))
    rng = np.random.default_rng(5)
    track = []

    def load(f):
        w = wave.open(f"{folder}/{f}")
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(axis=1)
        return x

    def at(name, rate=1.0, vol=1.0, spread=0.06):
        files = man[name]["files"]
        x = load(files[rng.integers(len(files))])
        r = rate * (1 + rng.uniform(-spread, spread))
        n = int(len(x) / r)
        x = np.interp(np.arange(n) * r, np.arange(len(x)), x)
        return x * vol * 10 ** (man[name].get("volume_db", 0.0) / 20)

    def seq(parts):
        length = max(int(t * R) + len(x) for t, x in parts)
        out = np.zeros(length)
        for t, x in parts:
            s0 = int(t * R)
            out[s0:s0 + len(x)] += x
        track.append(out)

    def gap(s):
        track.append(np.zeros(int(s * R)))

    # Eating an apple: munches from 0.35 s, every 0.2 s, then a burp at 1.6 s.
    seq([(0.35 + i * 0.2, at("eat", 1.0, 0.8)) for i in range(7)] + [(1.65, at("burp", 1.0, 0.7))])
    gap(1.0)
    # Getting hurt three times.
    seq([(i * 0.9, at("player_hurt")) for i in range(3)])
    gap(1.0)
    # A zombie: groans, gets hit twice, then falls.
    seq([(0.0, at("zombie_say")), (2.0, at("zombie_say"))])
    gap(0.6)
    seq([(0.0, at("attack", 1.0, 0.8)), (0.0, at("zombie_hurt")), (0.8, at("attack", 1.0, 0.8)), (0.8, at("zombie_hurt")),
         (1.6, at("attack", 1.0, 0.8)), (1.6, at("zombie_death"))])
    gap(1.0)
    # A skeleton: rattles, then shoots twice; one arrow hits you, one the ground.
    seq([(0.0, at("skeleton_say")), (1.6, at("skeleton_say"))])
    gap(0.5)
    seq([(0.0, at("bow_shoot")), (0.45, at("arrow_hit")), (0.5, at("player_hurt")),
         (2.0, at("bow_shoot")), (2.5, at("arrow_hit", 1.0, 0.7))])
    gap(0.6)
    seq([(0.0, at("skeleton_hurt")), (0.9, at("skeleton_death"))])
    gap(1.0)
    # Burning in the sunrise: a crackle a second, a hurt grunt with each.
    seq([(i * 1.0, at("burn", 1.0, 0.8)) for i in range(3)] + [(i * 1.0 + 0.05, at("zombie_hurt", 1.0, 0.7)) for i in range(3)])
    gap(1.0)
    # Lying down to sleep.
    seq([(0.0, at("sleep"))])
    gap(0.8)

    x = np.concatenate(track)
    peak = np.max(np.abs(x))
    if peak > 0.98:
        x *= 0.98 / peak
    w = wave.open(out_path, "w")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(R)
    w.writeframes((x * 32767).astype("<i2").tobytes())
    w.close()


if __name__ == "__main__":
    main()
