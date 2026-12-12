#!/usr/bin/env python3
"""Strings the game's sounds together into one file to listen to, played the
way the game plays them: walking on each ground, holding to break (the quiet
low taps) and then the block breaking, placing, and the rest.

    python3 tools/make_sound_demo.py sounds out.wav
"""
import json
import sys
import wave

import numpy as np

R = 44100


def main():
    folder, out_path = sys.argv[1], sys.argv[2]
    man = json.load(open(f"{folder}/manifest.json"))

    def load(f):
        w = wave.open(f"{folder}/{f}")
        return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767

    def speed(x, rate):
        """Plays a sound slower (rate < 1, lower) or faster, like pitch_scale."""
        n = int(len(x) / rate)
        return np.interp(np.arange(n) * rate, np.arange(len(x)), x)

    rng = np.random.default_rng(3)
    track = []

    def gap(seconds):
        track.append(np.zeros(int(seconds * R)))

    def at(name, rate=1.0, vol=1.0, spread=0.05):
        files = man[name]["files"]
        x = load(files[rng.integers(len(files))])
        x = speed(x, rate * (1 + rng.uniform(-spread, spread)))
        return x * vol * 10 ** (man[name]["volume_db"] / 20)

    def seq(parts):
        length = max(int(t * R) + len(x) for t, x in parts)
        out = np.zeros(length)
        for t, x in parts:
            s0 = int(t * R)
            out[s0:s0 + len(x)] += x
        track.append(out)

    for g in ["grass", "gravel", "sand", "stone", "wood", "snow"]:
        # Walking: a quiet step every 0.42 s (about Minecraft's walking pace).
        seq([(i * 0.42, at(g + "_step", 1.0, 0.55)) for i in range(6)])
        gap(0.5)
        # Holding to break: the step sound low and quiet every 0.2 s, then it breaks.
        seq([(i * 0.2, at(g + "_step", 0.5, 0.4)) for i in range(6)] + [(1.25, at(g + "_dig", 0.8, 1.0))])
        gap(0.6)
        # Placing a block of it.
        seq([(i * 0.45, at(g + "_dig", 0.8, 0.9)) for i in range(3)])
        gap(1.0)
    for name, rate, vol in [("glass_dig", 1.0, 1.0), ("leaves_rustle", 1.0, 1.0), ("wood_hit", 1.0, 1.0),
                            ("tree_creak", 1.0, 1.0), ("tree_fall", 1.0, 1.0), ("splash", 1.0, 1.0),
                            ("swim", 1.0, 1.0), ("craft", 1.0, 1.0), ("ui_click", 1.0, 1.0),
                            ("door_open", 1.0, 1.0), ("door_close", 1.0, 1.0)]:
        seq([(0, at(name, rate, vol))])
        gap(0.7)
    seq([(i * 0.09, at("pickup", 1.0 + rng.uniform(-0.25, 0.25), 0.9, 0)) for i in range(5)])
    gap(0.4)
    mix = np.concatenate(track)
    mix = mix / max(1.0, np.abs(mix).max() / 0.95)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(R)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    print("saved", out_path, f"{len(mix) / R:.0f} s")


if __name__ == "__main__":
    main()
