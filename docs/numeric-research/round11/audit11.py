"""Read-only independent checks and post-screen diagnostics on existing scenarios."""

from validate import *
from collections import defaultdict


def summarize():
    table = read("choices")
    allgroups = defaultdict(list)
    for r in read("nodes"):
        allgroups[r["panel"], r["task"]].append(r)
    for r in table:
        subset = []
        for x in allgroups[r["panel"], r["task"]]:
            a = x["nodes"][::2].replace("-", "")
            k = r["scope"]
            if (
                k == "all"
                or k == "plain"
                and not a
                or k == "mixed"
                and len(set(a)) >= 2
                or k == "noRepeat"
                and len(set(a)) == len(a)
                or k == "distinct3"
                and len(set(a)) == 3
                or k == "triple"
                and a in ["MMM", "KKK", "SSS"]
                or len(k) == 2
                and a.count(k[0]) == int(k[1])
            ):
                subset.append(x)
        assert sum(int(x["n"]) for x in subset) == int(r["n"])
        assert sum(int(x["ok"]) for x in subset) == int(r["ok"])
        times = [int(x["ms"]) for x in subset if x["id"]]
        high = min(times, default=0)
        assert int(r["ms"]) == high
        if high:
            assert sum(int(x["ties"]) for x in subset if int(x["ms"]) == high) == int(
                r["ties"]
            )
            assert min(parse(x["id"]) for x in subset if int(x["ms"]) == high) == parse(
                r["id"]
            )
    return table


def check_fixed():
    chosen = {(x["panel"], x["task"], x["scope"]): x["id"] for x in read("picks")}
    results = defaultdict(dict)
    for x in read("unseen"):
        key = (x["panel"], x["task"], x["scope"])
        assert x["id"] == chosen[key]
        seed = int(x["seed"])
        assert seed not in results[key]
        results[key][seed] = int(x["ms"])
        times = [int(x[t]) for t in TASKS]
        assert (
            sum(int(k) * v for k, v in zip(x["task"], times)) if min(times) else 0
        ) == int(x["ms"])
        assert (x["flags"] == "CCC") == bool(int(x["ms"]))
    assert chosen.keys() == results.keys()
    for x in read("summary"):
        key = x["panel"], x["task"], x["scope"]
        a = results[key]
        b = results[x["panel"], x["task"], "all"]
        assert set(a) == set(range(5911001, 5911013))
        assert sum(v > 0 for v in a.values()) == int(x["ok"])
        d = [v - b[s] for s, v in a.items() if v and b[s]]
        assert len(d) == int(x["joint"])
        if d:
            assert median(d) == float(x["median_extra_ms"])
    return len(results)


def decision():
    flags = []
    choices = summarize()
    for panel in PANELS:
        series = [x for x in choices if x["panel"] == panel and x["task"] == "111"]
        for tag in "MKS":
            live = next(x for x in series if x["scope"] == "all")
            ban = next(x for x in series if x["scope"] == tag + "0")
            if int(live["ok"]) and not int(ban["ok"]):
                flags.append((panel, tag))
    assert flags == [("old", "S"), ("linked", "S")]
    mismatches = []
    for tag in "MKS":
        cases = {
            int(r["item"]): r
            for r in read("lag")
            if r["tag"] == tag
            and r["arm"] == "on"
            and r["cheap"] == "False"
            and r["linked"] == "False"
            and r["level"] == "1700"
        }
        if (
            float(cases[1]["fee"]) < float(cases[1700]["fee"])
            and cases[1]["potency"] == cases[1700]["potency"]
        ):
            mismatches.append(tag)
    assert mismatches == list("MKS")
    plain = next(
        r
        for r in choices
        if r["panel"] == "base" and r["task"] == "plate" and r["scope"] == "plain"
    )
    equal = assemble([unit(i, "-0", "AAAAAA", 1700, 1700, False) for i in range(3)])[0]
    assert time_ms(fight(equal, scenes(stages(90))[1])) == int(plain["ms"])
    return dict(
        picks=check_fixed(),
        essential_for_no_death=flags,
        old_item_cost_mismatch=mismatches,
        approved=False,
        profession=False,
        economy=False,
        formal_holdout=False,
    )


def opportunity():
    # Same targets, comparing including lost ordinary power.
    rows = []
    for level, lv, linked in [(1700, 1700, False), (1700, 1, False), (1700, 1, True)]:
        for tag in ["K", "S", "M", "-"]:
            k = 0 if tag == "-" else 4
            g, f, fee = assemble(
                [unit(i, tag + str(k), "AVAVAV", level, lv, linked) for i in range(3)]
            )
            for e in scenes(stages(90)):
                r = observe(g, e, factor=f)
                rows.append(
                    dict(level=level, item=lv, linked=linked, tag=tag, task=e.name, **r)
                )
    return rows


if __name__ == "__main__":
    check("fixed.sha256")
    save("decision", decision())
    write("opportunity", opportunity())
