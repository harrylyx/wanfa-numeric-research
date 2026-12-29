"""Matched resource basket, same available 18 items and same seeds in every arm."""

from experiments import *
from journey import price

BASKET = dict(stone=850, iron=340, essence=520)


def test():
    raw = Raw("allocation")
    rows = []
    for t in ["012", "312", "510", "350"]:
        g = [list(kit(int(r), i, level=20, q=2)) for i, r in enumerate(t)]
        for e, p in [("ward2", 1), ("rot2", 1.6), ("flank2", 1.3)]:
            base = raw.collect(
                "basket", "none", t, e, p, team(t, g), start=2110001, n=256
            )
            for op, slots in [
                ("enhance", [0]),
                ("enhance", [0] * 3),
                ("enhance", [0, 6, 12]),
                ("inherit", [0]),
                ("inherit", [0, 6, 12]),
                ("wash", [0, 6, 12]),
            ]:
                gear = [x[:] for x in g]
                used = Counter()
                for slot in slots:
                    i, s = divmod(slot, 6)
                    x = gear[i][s]
                    used.update(price(30 if op == "inherit" else x.level, op, x))
                    if op == "enhance":
                        y = replace(x, enh=x.enh + 1)
                    elif op == "inherit":
                        y = replace(x, level=30)
                    else:
                        y = refit(x, 0)
                    assert y and y.check()
                    gear[i][s] = y
                assert all(used[k] <= BASKET[k] for k in used)
                arm = op + "-" + "-".join(map(str, slots))
                z = raw.collect(
                    "basket", arm, t, e, p, team(t, gear), start=2110001, n=256
                )
                rows.append(
                    dict(
                        arm=arm,
                        team=t,
                        enemy=e,
                        p=p,
                        stone=used["stone"],
                        iron=used["iron"],
                        essence=used["essence"],
                        base=stat(base)["wins"],
                        wins=stat(z)["wins"],
                        **compare(z, base, 216),
                    )
                )
    raw.close()
    write("allocation", rows)


if __name__ == "__main__":
    test()
