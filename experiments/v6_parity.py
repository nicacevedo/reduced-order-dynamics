"""Regression: the rod-composed reference plant equals the frozen v6 code bit for bit.

python -m experiments.v6_parity > docs/results/v6_parity.txt

Loads dc_plant.py as committed at the v6 revision (git show REV:dc_plant.py),
runs plant_point and check_point of both versions over a grid of loads,
weather, pressures and commands, and compares every returned value exactly
(infeasible points must raise the same exception class and message).
"""
from __future__ import annotations

import importlib.util
import itertools
import math
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import dc_plant as new

REV = "d9e69106b8d6e7ca9d3b3c405739de9ad4d3a1e2"   # main, spec v6 (docs/evidence/pinned_sources.md)
ROOT = Path(__file__).resolve().parents[1]


def load_v6():
    src = subprocess.run(["git", "show", f"{REV}:dc_plant.py"], cwd=ROOT, check=True,
                         capture_output=True, text=True).stdout
    path = Path(tempfile.mkdtemp()) / "dc_plant_v6.py"
    path.write_text(src)
    spec = importlib.util.spec_from_file_location("dc_plant_v6", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["dc_plant_v6"] = mod
    spec.loader.exec_module(mod)
    return mod


def flatten(d, prefix=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from flatten(v, f"{prefix}{k}.")
        else:
            yield f"{prefix}{k}", v


def same(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return a == b or (math.isnan(a) and math.isnan(b))
    return a == b


def run(mod, inp_kw, cmd_kw):
    P = mod.Params()
    inp = mod.Inputs(**inp_kw)
    cmd = replace(mod.Commands(), **cmd_kw)
    try:
        pt = mod.plant_point(inp, cmd, P)
        return "ok", dict(flatten(pt)), [tuple(map(str, f)) for f in mod.check_point(pt, inp, cmd, P)]
    except Exception as exc:  # noqa: BLE001  (exact exception parity is the point)
        return type(exc).__name__, str(exc), None


def main():
    old = load_v6()
    grid = itertools.product((6e6, 8e6, 10e6), (15.0, 25.0, 35.0, 38.0), (10.0, 18.0, 24.0, 29.0),
                             (85000.0, 101325.0), (24.0, 26.0), (12.0, 15.0), (22.0, 29.0, 34.0), (2, 3),
                             (400.0, 600.0))
    n = solved = values = diffs = 0
    for p_it, tdb, twb, p, tsa, tchws, tcws, n_on, m_cw in grid:
        if twb > tdb:
            continue
        inp = dict(p_it=p_it, tdb=tdb, twb=twb, p_atm=p)
        cmd = dict(tsa=tsa, tchws=tchws, tcws=tcws, n_on=n_on, m_cw=m_cw)
        a, b = run(new, inp, cmd), run(old, inp, cmd)
        n += 1
        if a[0] != b[0] or (a[0] != "ok" and a[1] != b[1]):
            diffs += 1
            print("status differs", inp, cmd, a[:2], b[:2])
            continue
        if a[0] == "ok":
            solved += 1
            if a[1].keys() != b[1].keys() or a[2] != b[2]:
                diffs += 1
                print("keys/flags differ", inp, cmd)
            for k in a[1]:
                values += 1
                if not same(a[1][k], b[1].get(k)):
                    diffs += 1
                    print("value differs", inp, cmd, k, a[1][k], b[1].get(k))
    print(f"v6 parity against {REV[:7]}: {n} points, {solved} solved, {n - solved} infeasible with identical "
          f"exceptions, {values} values compared, {diffs} differences")
    return diffs


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
