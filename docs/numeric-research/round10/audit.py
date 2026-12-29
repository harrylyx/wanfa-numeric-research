"""Post-screen diagnostics on the locked grids. No extra candidates."""

from collections import Counter, defaultdict
from pathlib import Path
from matrix import *
import csv, json

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / "raw" / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def signature(r):
    # Exact integer weights. One point in these units is 1/1,000,000 of a share.
    attack = life = 0
    rank = int(r["rank"])
    for j, (b, f, x) in enumerate(zip(B, FIX, r["pattern"])):
        pool = b * (76 if j < rank else 100)
        for k, n in [(f, 44), (x, 56)]:
            if k == "A":
                attack += n * pool
            else:
                life += n * pool
    assert attack + life + sum(B[:rank]) * 2400 == 600000
    return (r["tag"], rank, attack, life)


def audit():
    raw = read("matrix")
    counts = []
    for scene in TARGETS:
        groups = defaultdict(list)
        for r in raw:
            if r["task"] == scene.name:
                groups[signature(r)].append(r)
        assert sum(map(len, groups.values())) == 448
        for g in groups.values():
            assert (
                len({(x["win"], x["ms"], x["alive"], x["proc"], x["score"]) for x in g})
                == 1
            )
        peak = max(float(g[0]["score"]) for g in groups.values())
        top = [g for g in groups.values() if float(g[0]["score"]) == peak]
        counts.append(
            dict(
                task=scene.name,
                unique=len(groups),
                peak=peak,
                unique_ties=len(top),
                nominal_ties=sum(map(len, top)),
            )
        )
    # Count complete routes. Speeds versus the same three objectives only.
    scores = defaultdict(dict)
    for r in raw:
        scores[signature(r)][r["task"]] = float(r["score"])
    triples = {k: tuple(d[x.name] for x in TARGETS) for k, d in scores.items()}
    frontier = [
        k
        for k, x in triples.items()
        if not any(
            y != x and all(b >= a for a, b in zip(x, y)) for y in triples.values()
        )
    ]
    fronts = Counter(k[0] + str(k[1]) for k in frontier)
    worlds = read("worlds")
    timing = read("timing")
    groups = defaultdict(list)
    for r in worlds:
        groups[tuple(r[k] for k in ("tag", "policy", "low", "owned"))].append(r)
    deviations = []
    for r in timing:
        g = groups[tuple(r[k] for k in ("tag", "policy", "low", "owned"))]
        assert len({x["seed"] for x in g}) == 1024
        assert all(
            1 <= int(x["drops"]) <= 260 and int(x["battles"]) >= int(x["drops"])
            for x in g
        )
        assert sum(int(x["censored"]) for x in g) == int(r["censored"])
        a = sorted(float(x["hours"]) for x in g)
        assert math.isclose(sum(a) / 1024, float(r["sample_h"]))
        assert [a[511], a[921]] == [float(r["p50"]), float(r["p90"])]
        deviations.append(
            abs(float(r["sample_h"]) - float(r["analytic_h"])) / float(r["se_h"])
        )
    # A fixed node-rank comparison can be read from the transfer grid without
    # rerunning battles. Each listed arm still optimizes its ordinary affixes.
    transfer = read("transfer_best")
    ranks = {}
    for t, k in zip(TARGETS, "MKS"):
        pairs = []
        for seed in range(4910301, 4910313):
            g = {
                r["arm"]: float(r["score"])
                for r in transfer
                if int(r["seed"]) == seed and r["task"] == t.name
            }
            pairs.append(g[k + "4"] - g[k + "2"])
        ranks[k] = dict(
            better=sum(y > 0 for y in pairs),
            equal=pairs.count(0),
            worse=sum(y < 0 for y in pairs),
        )
    return dict(
        unique=counts,
        frontier=fronts,
        rank4_vs_rank2=ranks,
        max_se=max(deviations),
        swaps_same=sum(r["from_ms"] == r["to_ms"] for r in read("swaps")),
    )


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
