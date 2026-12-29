"""Post-screen diagnostic readout. No campaign or candidate changes."""

from experiments import *
from budget import interval


def breakdown():
    groups = defaultdict(dict)
    with gzip.open(OUT / "common.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if not r["group"].endswith("-3"):
                continue
            k = r["group"][:-2]
            groups[k, r["team"], r["enemy"], r["p"], r["arm"] == k][int(r["seed"])] = r
    out = []
    for k, t, e, p, arm in groups:
        if not arm:
            continue
        x, y = [groups[k, t, e, p, j] for j in [True, False]]
        assert set(x) == set(y) and len(x) == 12
        r = dict(
            stat=k,
            team=t,
            enemy=e,
            p=p,
            wins=sum(int(a["win"]) for a in x.values()),
            base=sum(int(a["win"]) for a in y.values()),
        )
        for name, fn in {
            "removed": lambda a: 1 - float(a["enemy_hp"]),
            "seconds": lambda a: int(a["us"]) / U,
            "hero_seconds": lambda a: 3 * float(a["alive"]) * int(a["us"]) / U,
            "healed": lambda a: float(a["healed"]),
        }.items():
            r.update(
                {
                    name + "_" + j: v
                    for j, v in interval([fn(x[s]) - fn(y[s]) for s in x]).items()
                }
            )
        out.append(r)
    write("exposure", out)


if __name__ == "__main__":
    breakdown()
