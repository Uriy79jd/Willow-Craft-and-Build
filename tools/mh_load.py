"""Load the MakeHuman base mesh (CC0) and apply targets. Coordinates come out in Blender
metres, Z up, character facing -Y."""
import os
from collections import defaultdict

import numpy as np

MH_DIR = os.path.join(os.path.dirname(__file__), "..", "art", "makehuman")


def load_obj(path=None):
    path = path or os.path.join(MH_DIR, "base.obj")
    V, VT, faces = [], [], defaultdict(list)
    group = None
    with open(path) as f:
        for line in f:
            if line.startswith("v "):
                V.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                VT.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("g "):
                group = line.split()[1]
            elif line.startswith("f "):
                vs, ts = [], []
                for tok in line.split()[1:]:
                    a = tok.split("/")
                    vs.append(int(a[0]) - 1)
                    ts.append(int(a[1]) - 1 if len(a) > 1 and a[1] else -1)
                faces[group].append((vs, ts))
    return np.array(V), np.array(VT), faces


def load_target(name):
    p = os.path.join(MH_DIR, name)
    idx, d = [], []
    with open(p) as f:
        for line in f:
            if line[0] in "#\n":
                continue
            a = line.split()
            idx.append(int(a[0]))
            d.append([float(a[1]), float(a[2]), float(a[3])])
    return np.array(idx, int), np.array(d)


def target_delta(n, name, w=1.0):
    out = np.zeros((n, 3))
    if w == 0:
        return out
    i, d = load_target(name)
    if len(i):
        out[i] += d * w
    return out


def to_blender(V):
    """MakeHuman decimetres, Y up, facing +Z  ->  metres, Z up, facing -Y."""
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1) * 0.1
