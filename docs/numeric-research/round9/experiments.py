"""Locked paired tests. Every raw row includes the analytical seed and actual outcomes."""

import model
import csv, gzip, itertools, json, math, statistics as st
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from model import *
from battle import *

H = PLAN["holdout"]
Q = PLAN["qd"]
CFG = json.loads((ROOT / "candidate.json").read_text())["cfg"]
OUT = ROOT / "raw"


def save(name, obj):
    (ROOT / (name + ".json")).write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)
    )


def write(name, rows):
    with (ROOT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


class Raw:
    def __init__(self, name):
        self.f = gzip.open(OUT / (name + ".csv.gz"), "wt", compresslevel=2)
        self.w = csv.writer(self.f)
        self.w.writerow(
            [
                "group",
                "arm",
                "team",
                "enemy",
                "p",
                "pet",
                "guard",
                "rescue",
                "seed",
                *Result._fields,
            ]
        )

    def collect(
        self,
        label,
        arm,
        t,
        e,
        p,
        a,
        pet="none",
        guard=True,
        rescue=False,
        start=3100001,
        n=256,
        cfg=CFG,
    ):
        z = []
        for seed in range(start, start + n):
            r = fight(a, e, seed, p, cfg, pet, guard, rescue)
            self.w.writerow(
                [label, arm, t, e, p, pet, int(guard), int(rescue), seed, *r]
            )
            z.append(r)
        return z

    def close(self):
        self.f.close()


def stat(z):
    n = len(z)
    wins = sum(x.win for x in z)
    m = wins / n
    sec = sum(x.us + REST for x in z) / U
    a = 1.96**2
    d = 1.96 * math.sqrt(n * m * (1 - m) + a / 4)
    return dict(
        n=n,
        wins=wins,
        win=m,
        lo=max(0, (wins + a / 2 - d) / (n + a)),
        hi=min(1, (wins + a / 2 + d) / (n + a)),
        per_h=3600 * wins / sec,
        hp=st.fmean(r.hp for r in z),
        alive=st.fmean(r.alive for r in z),
        seconds=sec,
        trigger=sum(int(r.triggers.split("/")[0]) for r in z),
        timeout=sum(x.failure == "timeout" for x in z),
    )


def compare(a, b, count):
    """Paired influence function for ratio of renewal rates. No relative claim with zero denominator."""
    aa = stat(a)
    bb = stat(b)
    n = len(a)
    out = {}
    z = st.NormalDist().inv_cdf(1 - 0.025 / count)
    for k in ["win", "hp", "per_h"]:
        delta = aa[k] - bb[k]
        if k == "per_h":
            if not bb[k]:
                out.update(per_h=None, per_h_lo=None, per_h_hi=None, per_h_adj_lo=None)
                continue
            ratio = aa[k] / bb[k]
            delta = ratio - 1
            ds = [
                (
                    (x.win - aa[k] * (x.us + REST) / (3600 * U)) / aa["seconds"]
                    - ratio
                    * (y.win - bb[k] * (y.us + REST) / (3600 * U))
                    / bb["seconds"]
                )
                * n
                * 3600
                / bb[k]
                for x, y in zip(a, b)
            ]
        else:
            ds = [getattr(x, k) - getattr(y, k) for x, y in zip(a, b)]
        se = st.stdev(ds) / math.sqrt(n)
        out.update(
            {
                k: delta,
                k + "_lo": delta - 1.96 * se,
                k + "_hi": delta + 1.96 * se,
                k + "_adj_lo": delta - z * se,
            }
        )
    return out


def builds(t, pair, form, profile=""):
    return tuple(
        kit(int(r), i, tag=pair[i], form=form, profile=profile)
        if i < 2
        else kit(int(r), i)
        for i, r in enumerate(t)
    )


# Slot, school and enemy match between panels. Within-team positions of the back two are reversed.
tests = [
    (0, 4, 0, 0, 1),
    (1, 3, 2, 0, 2),
    (2, 3, 1, 6, 1),
    (3, 2, 1, 6, 0),
    (4, 0, 0, 0, 3),
    (5, 0, 0, 2, 1),
    (6, 0, 0, 2, 0),
    (7, 3, 1, 6, 2),
    (8, 1, 3, 8, 2),
    (9, 0, 4, 3, 3),
    (10, 0, 4, 1, 0),
]
# effect wearer, main enemy, cost enemy. No scene search.
MECH = [(0, 1, 0), (2, 0, 2), (6, 2, 0), (1, 3, 1), (3, 2, 3)]


def piece(slot, key, tier):
    # Use the same rounding, tier and roll support as model.item.
    class Fixed:
        def choices(self, *args):
            return [tier]

        def uniform(self, a, b):
            return 0.95

    return item(slot + 1, slot, 30, 0, [key], rng=Fixed())
