"""Experiment 0 (PLAN.md §2): do R14's heal-timing gaps survive the noise MODEL_SPEC requires?

Run from this folder: python -B gaps.py. Uses every core for about two minutes and
writes raw/ (files are opened with mode "x"; delete raw/ to rerun).
"""

import csv
import json
import math
import random
from itertools import pairwise, permutations, product
from multiprocessing import Pool
from pathlib import Path
from statistics import NormalDist, median
from typing import Any

from noisy import fight

# isort: split
from policy import d, teams

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
STACK = ["".join(v) for v in product("-H", repeat=3) if "H" in v]
MIX = ["".join(v) for v in permutations("LTH")]
CONFIGS = [(p, t, r) for p in ("base", "lag") for t in teams for r in STACK + MIX]
with (HERE.parents[3] / "tools/r15-cases.csv").open(newline="") as f:
    CASES = list(csv.DictReader(f))
GRIDS = {"A": (10, 0.25, 121, 200), "B": (10, 0.5, 61, 100)}
POLICIES = ("AF", "BR", "none")
ROUTE_SEEDS = 200
EQUIVALENT = 0.25


def play(p, team, roles, policy, scene, rng=None, phase=True):
    combo, posture = teams[team]
    g, f, _ = d.party(p, combo)
    return fight(
        g,
        scene,
        posture=posture,
        roles=roles.replace("H", "-") if policy == "none" else roles,
        factor=f,
        policy="AF" if policy == "none" else policy,
        rng=rng,
        phase=phase,
    )


def outcome(r):
    return "C" if d.time_ms(r) else "D" if r["win"] else "L"


def stress(job):
    part, mode, p, team, roles, policy, level = job
    scene = d.Scene("stress", 1, 1560, 0, level)
    seeds = GRIDS[part][3]
    return job, "".join(
        outcome(
            play(
                p,
                team,
                roles,
                policy,
                scene,
                random.Random(f"r15e0:{part}:{mode}:{p}:{team}:{roles}:{level}:{k}"),
                mode == "both",
            )
        )
        for k in range(seeds)
    )


def route(job):
    p, team, roles, policy = job
    out = []
    for k in range(ROUTE_SEEDS):
        z = [
            play(
                p,
                team,
                roles,
                policy,
                e,
                random.Random(f"r15e0:route:{p}:{team}:{roles}:{e.name}:{k}"),
            )
            for e in d.scenes(d.stages(90))
        ]
        out.append((all(d.time_ms(r) for r in z), sum(r["ms"] + 3000 for r in z)))
    return job, out


def exact(job):
    p, team, roles, policy = job
    grid = "".join(
        outcome(play(p, team, roles, policy, d.Scene("stress", 1, 1560, 0, i / 4)))
        for i in range(161)
    )
    safe = next((i for i, v in enumerate(grid) if v != "C"), len(grid)) - 1
    top = grid.rfind("C")
    return job, (safe / 4, top / 4, top + 1 - grid.count("C"))


def weights(levels, step):
    return [step / 2 if i in (0, levels - 1) else step for i in range(levels)]


def mean_pressure(rows, start, step):
    """Trapezoid area under P(C); P(C) is taken as 1 below the grid and 0 above it."""
    w = weights(len(rows), step)
    return start + sum(x * s.count("C") / len(s) for x, s in zip(w, rows))


def paired(a, b, step):
    """E(a) - E(b) from common-random-number seeds, with its standard error."""
    m = v = 0.0
    for w, x, y in zip(weights(len(a), step), a, b):
        diff = [(u == "C") - (z == "C") for u, z in zip(x, y)]
        mu = sum(diff) / len(diff)
        m += w * mu
        v += w * w * sum((t - mu) ** 2 for t in diff) / (len(diff) - 1) / len(diff)
    return m, math.sqrt(v)


def rises(rows):
    """One-sided pooled z for every adjacent rise in P(C) where the test is defined."""
    z = []
    for a, b in pairwise(rows):
        n = len(a)
        pooled = (a.count("C") + b.count("C")) / (2 * n)
        if 0 < pooled < 1:
            z.append(
                (b.count("C") - a.count("C"))
                / n
                / math.sqrt(2 * pooled * (1 - pooled) / n)
            )
    return z


def save(name, rows):
    with (RAW / name).open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def main():
    RAW.mkdir()
    jobs = [
        ("A", mode, c["panel"], c["team"], c["roles"], v, 10 + i * 0.25)
        for c in CASES
        for mode, v, i in product(("both", "damage"), ("AF", "BR"), range(121))
    ] + [
        ("B", "both", *k, v, 10 + i * 0.5)
        for k, v, i in product(CONFIGS, POLICIES, range(61))
    ]
    plans = [(*k, v) for k, v in product(CONFIGS, POLICIES)]
    with Pool() as pool:
        got = dict(pool.imap_unordered(stress, jobs, chunksize=8))
        trips = dict(pool.imap_unordered(route, plans))
        det = dict(pool.imap_unordered(exact, plans))
    curve = {}
    for job in jobs:
        curve.setdefault(job[:-1], []).append(got[job])

    save(
        "curves.csv",
        [
            {
                "part": k[0],
                "mode": k[1],
                "panel": k[2],
                "team": k[3],
                "roles": k[4],
                "policy": k[5],
                "start": GRIDS[k[0]][0],
                "step": GRIDS[k[0]][1],
                "seeds": GRIDS[k[0]][3],
                "C": " ".join(str(s.count("C")) for s in rows),
                "D": " ".join(str(s.count("D")) for s in rows),
            }
            for k, rows in curve.items()
        ],
    )

    def z_test(keys):
        z = [x for k in keys for x in rises(curve[k])]
        crit = NormalDist().inv_cdf(1 - 0.05 / len(z))
        return {
            "tests": len(z),
            "z_crit": round(crit, 3),
            "significant": sum(x > crit for x in z),
            "over_3": sum(x > 3 for x in z),
            "max_z": round(max(z), 3),
        }

    cases, h1, h2 = [], {}, {}
    for mode in ("both", "damage"):
        start, step = GRIDS["A"][:2]
        keys = [("A", mode, c["panel"], c["team"], c["roles"]) for c in CASES]
        h1[mode] = z_test([k + (v,) for k in keys for v in ("AF", "BR")])
        hits = 0
        for c, k in zip(CASES, keys):
            af, br = curve[k + ("AF",)], curve[k + ("BR",)]
            gap, se = paired(br, af, step)
            swing = float(c["BR_safe"]) - float(c["AF_safe"])
            ok = abs(gap) < max(abs(swing), EQUIVALENT)
            hits += ok
            cases.append(
                {
                    "mode": mode,
                    "panel": c["panel"],
                    "team": c["team"],
                    "roles": c["roles"],
                    "reason": c["reason"],
                    "det_AF_safe": c["AF_safe"],
                    "det_BR_safe": c["BR_safe"],
                    "det_swing": swing,
                    "E_AF": round(mean_pressure(af, start, step), 3),
                    "E_BR": round(mean_pressure(br, start, step), 3),
                    "dE": round(gap, 3),
                    "dE_se": round(se, 3),
                    "shrinks": int(ok),
                    "P_first": min(s.count("C") / len(s) for s in (af[0], br[0])),
                    "P_last": max(s.count("C") / len(s) for s in (af[-1], br[-1])),
                }
            )
        h2[mode] = {
            "hits": hits,
            "cases": len(CASES),
            "passed": hits * 3 >= 2 * len(CASES),
        }
    save("cases.csv", cases)

    start, step = GRIDS["B"][:2]
    configs, diffs = [], {}
    for k in CONFIGS:
        row: dict[str, Any] = {"panel": k[0], "team": k[1], "roles": k[2]}
        rows = {v: curve[("B", "both", *k, v)] for v in POLICIES}
        for v in POLICIES:
            safe, _top, holes = det[(*k, v)]
            row.update(
                {
                    "det_safe_" + v: safe,
                    "det_holes_" + v: holes,
                    "E_" + v: round(mean_pressure(rows[v], start, step), 3),
                }
            )
            clean = [t for c, t in trips[(*k, v)] if c]
            row["route_C_" + v] = len(clean) / ROUTE_SEEDS
            row["route_s_" + v] = median(clean) / 1000 if clean else None
        for a, b in (("BR", "AF"), ("AF", "none"), ("BR", "none")):
            m, se = paired(rows[a], rows[b], step)
            diffs.setdefault((a, b), []).append((m, se))
            row[f"dE_{a}_{b}"] = round(m, 3)
            row[f"dE_{a}_{b}_se"] = round(se, 3)
        row["det_swing_BR_AF"] = row["det_safe_BR"] - row["det_safe_AF"]
        configs.append(row)
    save("configs.csv", configs)

    def average(pairs):
        m = sum(x for x, _ in pairs) / len(pairs)
        se = math.sqrt(sum(s * s for _, s in pairs)) / len(pairs)
        return {
            "mean": round(m, 4),
            "se": round(se, 4),
            "ci95": [round(m - 1.96 * se, 4), round(m + 1.96 * se, 4)],
        }

    h3 = average(diffs["BR", "AF"])
    h3["passed"] = -EQUIVALENT < h3["ci95"][0] and h3["ci95"][1] < EQUIVALENT
    summary = {
        "H1": {
            "cases": h1,
            "configs": z_test(
                [("B", "both", *k, v) for k in CONFIGS for v in POLICIES]
            ),
        },
        "H2": h2,
        "H3": h3,
        "heal_value": {
            f"{a}-{b}": average(diffs[a, b])
            for a, b in (("AF", "none"), ("BR", "none"))
        },
        "det_holes": {v: sum(det[(*k, v)][2] > 0 for k in CONFIGS) for v in POLICIES},
        "route": {
            v: {
                "P_all_C": round(
                    sum(r["route_C_" + v] for r in configs) / len(configs), 4
                ),
                "median_s": median(
                    r["route_s_" + v] for r in configs if r["route_s_" + v]
                ),
            }
            for v in POLICIES
        },
        "swing_shrinks_configs": sum(
            abs(r["dE_BR_AF"]) < max(abs(r["det_swing_BR_AF"]), EQUIVALENT)
            for r in configs
        ),
    }
    with (RAW / "summary.json").open("x") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
