#!/usr/bin/env python3
"""Strings the game's sounds together into one file to listen to.

    python3 tools/make_sound_demo.py sounds out.wav
"""
import json
import sys
import wave

import numpy as np

ORDER = [("Footsteps on grass", "step_grass"), ("Footsteps on sand", "step_sand"), ("Footsteps on dirt", "step_soil"),
         ("Footsteps on stone", "step_stone"), ("Footsteps on wood floor", "step_wood"), ("Shaking a tree", "leaves_rustle"),
         ("Chopping a trunk", "wood_hit"), ("Tree creaking", "tree_creak"), ("Tree falling", "tree_fall"),
         ("Placing wood", "wood_place"), ("Breaking wood", "wood_break"), ("Placing stone or brick", "stone_place"),
         ("Breaking stone", "stone_break"), ("Placing glass", "glass_place"), ("Breaking glass", "glass_break"),
         ("Digging dirt", "soil_dig"), ("Placing dirt", "soil_place"), ("Digging sand", "sand_dig"),
         ("Picking things up", "pickup"), ("Crafting", "craft"), ("Menu tap", "ui_click"),
         ("Door opening", "door_open"), ("Door closing", "door_close")]
R = 44100


def main():
    folder, out_path = sys.argv[1], sys.argv[2]
    man = json.load(open(f"{folder}/manifest.json"))

    def load(f):
        w = wave.open(f"{folder}/{f}")
        return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767

    parts, pos, lines = [], 0, []
    for label, name in ORDER:
        lines.append(f"{pos // R // 60}:{pos // R % 60:02d} {label}")
        vol = 10 ** (man[name]["volume_db"] / 20)
        for rnd in range(2 if name.startswith("step") else 1):
            for f in man[name]["files"]:
                x = load(f) * vol
                if name.startswith("step"):
                    gap = int(0.42 * R)
                    x = np.concatenate([x, np.zeros(gap)])[:gap]
                else:
                    x = np.concatenate([x, np.zeros(int(0.35 * R))])
                parts.append(x)
                pos += len(x)
        parts.append(np.zeros(R))
        pos += R
    d = np.concatenate(parts)
    d = d / np.max(np.abs(d)) * 0.89
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(R)
        w.writeframes((d * 32767).astype("<i2").tobytes())
    print("\n".join(lines))


if __name__ == "__main__":
    main()
