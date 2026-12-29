from study import *
from statistics import median
from collections import defaultdict


def record(name, rows):
    if sys.argv[1:] == ["record"]:
        save(name, rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows]


def audit(stage):
    dev = stage == "dev"
    raw = read(stage)
    index = {(x["seed"], *key(x), x["policy"]): x for x in raw}
    assert len(index) == len(raw) == (1020 if dev else 4752)
    for x in raw:
        assert bool(int(x["route"])) == (x["flags"] == "CCC")
        assert bool(int(x["completion"])) == ("L" not in x["flags"])
        if dev:
            g = x["grid"]
            assert len(g) == 161
            assert float(x["safe"]) == (len(g) - len(g.lstrip("C")) - 1) / 4
            assert float(x["top"]) == g.rfind("C") / 4
    groups = defaultdict(list)
    for r in read(stage + "_pairs"):
        seed, p, t, a, v = r["seed"], *key(r), r["policy"]
        x = index[seed, p, t, a, v]
        assert r["ref"] != "old" or key(x) == key(r)
        w = "AF" if r["ref"] == "old" else v if "H" in r["other"] else "--"
        y = index[seed, p, t, r["other"], w]
        ok = x["flags"] == "CCC"
        base = y["flags"] == "CCC"
        assert int(r["change"]) == int(ok) - int(base)
        assert (r["extra_ms"] != "") == (ok and base)
        if dev:
            assert x["grid"].count("C") - y["grid"].count("C") == int(r["saved"]) - int(
                r["lost"]
            )
        name = str(a.count("H")) if a in STACK else "mix"
        ref = "add" if r["ref"].startswith("drop") else r["ref"]
        groups[v, name, ref].append((r, x, y))
        if key(r) in CASES:
            groups[v, "nine", ref].append((r, x, y))
    out = []
    for (v, k, ref), z in sorted(groups.items()):
        rows = [a for a, x, y in z]

        def total(key):
            return sum(int(r[key]) for r in rows)

        ms = [int(r["extra_ms"]) for r in rows if r["extra_ms"]]
        allms = [int(r["extra_completion"]) for r in rows if r["extra_completion"]]
        e = dict(
            policy=v,
            group=k,
            ref=ref,
            n=len(rows),
            gained=sum(r["change"] == "1" for r in rows),
            lost=sum(r["change"] == "-1" for r in rows),
            common=len(ms),
            neither=total("neither"),
            both_loss=total("both_loss"),
            slower=sum(m > 0 for m in ms),
            faster=sum(m < 0 for m in ms),
            median_ms=median(ms) if ms else "",
            total_ms=sum(ms) if ms else "",
            both_complete=len(allms),
            median_completion=median(allms) if allms else "",
            casts=total("cast_delta"),
        )
        assert e["n"] == sum(e[j] for j in ("gained", "lost", "common", "neither"))
        if dev:
            e.update(
                improved=sum(float(r["safe_delta"]) > 0 for r in rows),
                worse=sum(float(r["safe_delta"]) < 0 for r in rows),
                min_delta=min(float(r["safe_delta"]) for r in rows),
                rescued=total("rescued_holes"),
                grid_gain=total("saved"),
                grid_loss=total("lost"),
                holes=sum(int(x["holes"]) for r, x, y in z),
                grid_both_loss=total("both_fail_grid"),
            )
        out.append(e)
    record(stage + "_summary", out)
    if dev:
        focus = []
        for p, t, a in sorted(CASES):
            for v in POLICIES:
                row = index["0", p, t, a, v]
                focus.append(
                    {
                        k: row[k]
                        for k in (
                            "panel",
                            "team",
                            "roles",
                            "policy",
                            "route",
                            "casts",
                            "spent",
                            "safe",
                            "top",
                            "holes",
                        )
                    }
                )
        record("focus", focus)
    print(stage, len(index), len(out))


if __name__ == "__main__":
    for name in ("dev", "hold"):
        audit(name)
