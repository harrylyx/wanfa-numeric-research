"""Post-screen algebraic diagnostics, no new battles or gates."""

from experiments import *


def envelope():
    rows = []
    for tier in (1, 3, 5):
        extremes = []
        options = [[piece(j, k, tier) for k in pool] for j, pool in enumerate(POOLS)]
        for role in range(7):
            vals = []
            for g in itertools.product(*options):
                h = hero(0, role, g, 30, 30)
                vals.append(h.atk * (1 + 0.9425 * h.crit) * U / h.period)
            extremes.append((min(vals), max(vals)))
        for t in PLAN["development"]["teams"]:
            low, high = [sum(extremes[int(r)][i] for r in t) for i in [0, 1]]
            rows.append(
                dict(
                    tier=tier,
                    team=t,
                    choices_per_role=len(vals),
                    low=low,
                    high=high,
                    total=high / low - 1,
                    upper_min=(high / low) ** (1 / 18) - 1,
                    steps_at_3=math.floor(math.log(high / low) / math.log(1.03)),
                )
            )
    write("white-bounds", rows)


def rows(name):
    return list(csv.DictReader((ROOT / (name + ".csv")).open()))


def clean():
    curves = rows("curves")
    singles = rows("common-attribute-deltas")
    out = []
    for s in singles:
        if s["tier"] != "3":
            continue
        a = [
            x
            for x in curves
            if x["tier"] == "3" and x["stat"] == s["stat"] and x["p"] == s["p"]
        ]
        assert [x["depth"] for x in a] == list("123")
        r = {
            k: s[k]
            for k in (
                "stat",
                "control",
                "team",
                "enemy",
                "p",
                "wins",
                "base",
                "win",
                "hp",
                "per_h",
                "passed",
            )
        }
        for m in ["win", "hp", "per_h"]:
            for x in a:
                r[m + x["depth"]] = x[m]
        out.append(r)
    write("response", out)
    inter = []
    for v in "BR":
        facts = rows(v + "-factorial")
        for pair, p in itertools.product(
            sorted(set(r["pair"] for r in facts)), ["1.6", "2.2"]
        ):
            a = [x for x in facts if x["p"] == p and x["pair"] == pair]
            assert len(a) == 24
            inter.append(
                dict(
                    v=v,
                    p=p,
                    pair=pair,
                    **{
                        k: st.fmean(float(r[k]) for r in a)
                        for k in a[0]
                        if k.startswith(("win_", "per_h_", "hp_"))
                    },
                )
            )
    write("interactions", inter)


if __name__ == "__main__":
    envelope()
    clean()
