"""Paired contrasts from existing raw data. Descriptive only, no new fit."""

from experiments import compare, stat, write, OUT, Result
import statistics as st, itertools, gzip, csv, math, json
from collections import defaultdict, Counter


def rows(name):
    with gzip.open(OUT / (name + ".csv.gz"), "rt") as f:
        yield from csv.DictReader(f)


def result(r):
    return Result(
        **{
            k: (
                int(r[k])
                if k in ["win", "us"]
                else r[k]
                if k in ["failure", "opportunities", "triggers"]
                else float(r[k])
            )
            for k in Result._fields
        }
    )


def interval(a):
    m = st.mean(a)
    w = 1.96 * st.stdev(a) / math.sqrt(len(a))
    return dict(delta=m, lo=m - w, hi=m + w)


def main():
    groups = defaultdict(dict)
    for r in rows("allocation"):
        groups[(r["team"], r["enemy"], r["p"], r["arm"])][int(r["seed"])] = result(r)
    data = []
    for t, e, p in sorted(set(k[:3] for k in groups)):
        for op, base in [
            ("enhance-0-6-12", "enhance-0-0-0"),
            ("enhance-0-6-12", "enhance-0"),
            ("inherit-0-6-12", "inherit-0"),
            ("enhance-0-6-12", "inherit-0-6-12"),
        ]:
            a, b = [groups[t, e, p, k] for k in (op, base)]
            assert a.keys() == b.keys()
            x, y = [[g[s] for s in sorted(g)] for g in (a, b)]
            data.append(
                dict(
                    team=t,
                    enemy=e,
                    p=p,
                    arm=op,
                    vs=base,
                    wins=stat(x)["wins"],
                    control=stat(y)["wins"],
                    **compare(x, y, 144),
                )
            )
    write("opportunity", data)
    z = defaultdict(lambda: defaultdict(list))
    for name in ("S", "T", "W", "holdout"):
        for r in rows("paired" if name == "holdout" else f"dev-{name}-paired"):
            if r["group"] != "pressure":
                continue
            k = "support" if set(r["team"]) & set("35") else "other"
            z[name, r["p"], k][r["seed"]].append(int(r["win"]))
    data = []
    for p in ("1.6", "2.2"):
        for name in ["S", "T", "W", "holdout"]:
            a, b = [z[name, p, k] for k in ("support", "other")]
            assert a.keys() == b.keys()
            assert all(len(g) == 24 for g in [*a.values(), *b.values()])
            data.append(
                dict(
                    arm=name,
                    vs="within",
                    p=p,
                    group="support-minus-other",
                    **interval([st.mean(a[i]) - st.mean(b[i]) for i in a]),
                )
            )
        for name, base in [("T", "S"), ("W", "T"), ("W", "S")]:
            for k in ("other", "support"):
                a, b = [z[v, p, k] for v in (name, base)]
                data.append(
                    dict(
                        arm=name,
                        vs=base,
                        p=p,
                        group=k,
                        **interval([st.mean(a[i]) - st.mean(b[i]) for i in a]),
                    )
                )
    write("structure-deltas", data)
    res = []
    for f in sorted(OUT.glob("*-224000?.json")):
        a = json.loads(f.read_text())
        for k in sorted(set(a["source"]) | set(a["spent"])):
            res.append(
                dict(
                    path=f.stem,
                    asset=k,
                    source=a["source"].get(k, 0),
                    spent=a["spent"].get(k, 0),
                    balance=a["balance"][k],
                )
            )
    write("resources", res)


if __name__ == "__main__":
    main()
