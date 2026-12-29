from experiments import *
from journey import price


def run():
    rows = []
    raw = Raw("forge")
    for t in ["012", "312", "510", "350"]:
        g = [list(kit(int(r), i, 20, 2)) for i, r in enumerate(t)]
        for e, p in [("ward8", 1), ("rot8", 1.6), ("flank8", 1.3)]:

            def sample(name, gear):
                return raw.collect(
                    "basket", name, t, e, p, team(t, gear), start=3130001, n=256
                )

            base = sample("none", g)
            for rule, op in [
                ("legacy", "enhance"),
                ("step", "enhance"),
                ("step", "inherit"),
                ("step", "wash"),
            ]:
                model.FORGE = rule
                for slots in [[0], [0, 6, 12]] + (
                    [[0, 0, 0]] if op == "enhance" else []
                ):
                    gear = [a.copy() for a in g]
                    used = Counter()
                    for pos in slots:
                        k, s = divmod(pos, 6)
                        x = gear[k][s]
                        used.update(price(30 if op == "inherit" else x.level, op, x))
                        y = (
                            replace(x, enh=x.enh + 1)
                            if op == "enhance"
                            else replace(x, level=30)
                            if op == "inherit"
                            else refit(x, 0)
                        )
                        gear[k][s] = y.check()
                    assert (
                        used["stone"] <= 850
                        and used["iron"] <= 340
                        and used["essence"] <= 520
                    )
                    arm = (
                        rule
                        + "-"
                        + op
                        + "-"
                        + (
                            "one"
                            if len(slots) == 1
                            else "wide"
                            if slots[-1]
                            else "deep"
                        )
                    )
                    z = sample(arm, gear)
                    if arm == "legacy-enhance-wide":
                        same = z
                        fee = used

                    def add(vs, b):
                        d = compare(z, b, 396)
                        good = (
                            stat(z)["wins"] > 0
                            and d["win"] >= 0
                            and (d["per_h"] is None or d["per_h"] >= -0.1)
                            and any(
                                d[k] is not None and d[k] >= 0.03
                                for k in ["win", "hp", "per_h"]
                            )
                        )
                        rows.append(
                            dict(
                                team=t,
                                enemy=e,
                                p=p,
                                arm=arm,
                                vs=vs,
                                stone=used["stone"],
                                iron=used["iron"],
                                essence=used["essence"],
                                wins=stat(z)["wins"],
                                base=stat(b)["wins"],
                                useful=good,
                                **d,
                            )
                        )

                    add("none", base)
                    if arm == "step-enhance-one":
                        assert fee == used
                        add("legacy-wide", same)
    raw.close()
    write("forge", rows)


if __name__ == "__main__":
    run()
