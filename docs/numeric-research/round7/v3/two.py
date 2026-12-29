"""Post hoc check for a path that jumps straight to four. No simulated loot, no new pricing."""

from paths import reconstruct
from experiments import *
from model import hero, node, scale

rows = []
w = Raw("two")
for seed in [1250001, 1250002]:
    a = reconstruct("low", seed)
    ids = [x.slot for x in a.gear[0] if x.tag == "F" and x.q == 4]
    for s in ids[2:]:
        legal = [
            u
            for u in sorted([*a.hot, *a.cold])
            if a.get(u).slot == s and not a.get(u).tag
        ]
        assert legal
        u = legal[0]
        a.gear[0][s] = a.remove(u)
    assert node(a.gear[0])[0] == 2
    for f, e, p in itertools.product([a.level, a.best], ["ward"], [1.6, 2.2]):
        data = {}
        for arm in ["on", "mute", "refund"]:
            party = a.party(f)
            first = hero(
                0,
                0,
                a.gear[0],
                a.level,
                f,
                a.stars["0"],
                off=arm == "mute",
                want="" if arm == "refund" else None,
            )
            party = (first, *party[1:])
            z = []
            for s in range(1300001, 1300257):
                r = fight(
                    party,
                    e,
                    s,
                    p,
                    CFG,
                    a.pet,
                    True,
                    True,
                    a.stars[a.pet],
                    scale(a.level, f),
                )
                w.w.writerow(
                    [
                        str(seed) + "-" + str(f),
                        arm,
                        "".join(map(str, [x.role for x in party])),
                        e,
                        p,
                        a.pet,
                        1,
                        1,
                        s,
                        *r,
                    ]
                )
                z.append(r)
            data[arm] = z
        for arm in ["mute", "refund"]:
            rows.append(
                dict(
                    seed=seed,
                    anchor=f,
                    level=a.level,
                    best=a.best,
                    gear="/".join(str(x.uid) for x in a.gear[0]),
                    p=p,
                    vs=arm,
                    wins=stat(data["on"])["wins"],
                    control=stat(data[arm])["wins"],
                    trigger=stat(data["on"])["trigger"],
                    **compare(data["on"], data[arm], 48),
                )
            )
w.close()
write("two", rows)
