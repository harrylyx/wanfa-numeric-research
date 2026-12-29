"""Second pass over raw rows, independent of the experiment runner."""

from bounds import rows
from verify import check_hash, doc
from experiments import *


def load(name):
    with gzip.open(OUT / (name + ".csv.gz"), "rt") as f:
        yield from csv.DictReader(f)


def audit():
    c = Counter()
    for x in load("common"):
        if x["group"] == "pressure":
            c[x["p"]] += int(x["win"])
    for p, r in doc("common-pressure").items():
        assert math.isclose(c[p] / 576, r["win"])
    for name, file, keys in [
        ("forge", "forge", ["team", "enemy", "p", "arm"]),
        ("owned", "owned", ["group", "enemy", "p", "arm"]),
        ("B-mechanism", "B-mechanism-cells", ["group", "team", "enemy", "p", "arm"]),
        ("R-mechanism", "R-mechanism-cells", ["group", "team", "enemy", "p", "arm"]),
    ]:
        sums = defaultdict(Counter)
        for x in load(name):
            d = sums[tuple(x[k] for k in keys)]
            d["wins"] += int(x["win"])
            d["us"] += int(x["us"]) + 3000000
            d["n"] += 1
        for r in rows(file):
            if file == "owned":
                r["group"] = "-".join(
                    r[k] for k in ["policy", "v", "key", "load", "where"]
                )
            elif "mechanism" in file:
                r["group"] = r["effect"]
            d = sums[tuple(r[k] for k in keys)]
            assert d["wins"] == int(r["wins"]) and d["n"] > 0
            if file == "forge":
                b = sums[
                    r["team"],
                    r["enemy"],
                    r["p"],
                    "none" if r["vs"] == "none" else "legacy-enhance-wide",
                ]
                assert b["wins"] == int(r["base"]) and b["n"] == d["n"] == 256
                if b["wins"]:
                    assert math.isclose(
                        float(r["per_h"]),
                        d["wins"] * b["us"] / (d["us"] * b["wins"]) - 1,
                        abs_tol=1e-10,
                    )
                else:
                    assert not r["per_h"]
            else:
                assert math.isclose(d["us"] / U, float(r["seconds"]))
    for v in "BR":
        d = defaultdict(Counter)
        for r in load(v + "-archive"):
            x = d[r["team"], r["enemy"], r["p"], r["arm"]]
            x["wins"] += int(r["win"])
            x["time"] += int(r["us"]) + 3000000
        for result in doc(v + "-restricted"):
            if result["kind"] != "full":
                continue
            votes = Counter()
            zero = 0
            for t, e, p in itertools.product(Q["teams"], Q["enemies"], ["1.6", "2.2"]):
                if result["mode"] not in ("all", p):
                    continue
                scores = {
                    b: a["wins"] / a["time"]
                    for (i, j, k, b), a in d.items()
                    if (i, j, k) == (t, e, p) and set(b[:2]) <= set(result["pool"])
                }
                high = max(scores.values())
                if not high:
                    zero += 1
                    continue
                names = [b for b, x in scores.items() if x == high]
                for b in names:
                    votes[b] += 1 / len(names)
            assert result["unresolved"] == zero
            assert set(votes) == set(result["winners"])
            for b, n in votes.items():
                assert math.isclose(n / sum(votes.values()), result["winners"][b])
    for tier in "135":
        assert len([x for x in rows("white-bounds") if x["tier"] == tier]) == 12
    print(
        "Raw pressure, costs, mechanisms, loadouts, restricted winners and envelope checked."
    )


if __name__ == "__main__":
    audit()
    if (ROOT / "reproducibility.sha256").exists():
        print(check_hash("reproducibility.sha256"), "digests OK")
