"""Real loadouts evaluated under distinct progression and challenge anchors."""

from experiments import *
from journey import unpack


def runs():
    raw = Raw("owned")
    rows = []
    diff = []
    for policy in ["active", "low", "alternate", "enhance", "historical"]:
        old = policy == "historical"
        d = json.loads(
            (
                (ROOT.parent / "round8/raw/low-2240002.json")
                if old
                else OUT / (policy + "-3140001.json")
            ).read_text()
        )
        for key, s in d["loadouts"].items():
            if old and key != "2":
                continue
            kinds = (
                ["actual", "exact2"]
                if old
                else (["exact2"] if key == "2" else ["actual"])
            )
            for label in kinds:
                g = [[unpack(x) for x in row] for row in s["gear"]]
                if label == "exact2":
                    tag = "E" if policy == "alternate" else "F"
                    for j in [x.slot for x in g[0] if x.q == 4 and x.tag == tag][2:]:
                        g[0][j] = unpack(s["spares"][j])
                    assert node(g[0])[:2] == (2, tag)
                assert len({x.uid for row in g for x in row}) == 18
                level, f, pet = s["level"], s["best"], s["pet"]
                t = "".join(map(str, s["roles"]))

                def ordinary(i):
                    return ("melee", "pack", "armor", "ward", "healer", "burst")[
                        (i - 1) % 6
                    ]

                loc = [("current", f, "ward", p) for p in [1.6, 2.2]]
                if not old:
                    loc.extend(
                        (k, level + delta, "ward", p)
                        for k, delta in [("aligned", 0), ("up5", 5), ("up15", 15)]
                        for p in [1.6, 2.2]
                    )
                    if key == "day7":
                        loc.extend(
                            [
                                ("farm", f - 1, ordinary(f - 1), 0),
                                (
                                    "push",
                                    f + 1,
                                    "burst" if (f + 1) % 5 == 0 else ordinary(f + 1),
                                    int((f + 1) % 5 == 0),
                                ),
                            ]
                        )
                for v in ["W", "R"] if old else ["R"]:
                    model.VAR = v
                    model.FORGE = "legacy" if v == "W" else "step"
                    for where, anchor, enemy, p in loc:
                        rescue = where not in ("push", "farm")
                        sides = {}
                        prefix = dict(
                            policy=policy,
                            v=v,
                            key=key,
                            load=label,
                            team=t,
                            pet=pet,
                            where=where,
                            lv=level,
                            f=anchor,
                            p=p,
                            enemy=enemy,
                        )
                        for arm in (
                            ["on"] if key == "day7" else ["on", "mute", "refund"]
                        ):

                            def star(uid):
                                return s["stars"].get(str(uid), 0)

                            party = tuple(
                                hero(
                                    uid,
                                    int(t[i]),
                                    g[i],
                                    level,
                                    anchor,
                                    star(uid),
                                    want=""
                                    if (
                                        arm == "refund"
                                        and i == 0
                                        or policy == "alternate"
                                        and any(x.tag == "F" for x in g[i])
                                    )
                                    else None,
                                    off=arm == "mute" and i == 0,
                                )
                                for i, uid in enumerate(s["ids"])
                            )
                            z = []
                            for seed in (
                                range(2260001, 2260257)
                                if old
                                else range(3150001, 3150033)
                            ):
                                r = fight(
                                    party,
                                    enemy,
                                    seed,
                                    p,
                                    CFG,
                                    pet,
                                    True,
                                    rescue,
                                    star(pet),
                                    scale(level, anchor),
                                )
                                raw.w.writerow(
                                    [
                                        "-".join([policy, v, key, label, where]),
                                        arm,
                                        t,
                                        enemy,
                                        p,
                                        pet,
                                        1,
                                        int(rescue),
                                        seed,
                                        *r,
                                    ]
                                )
                                z.append(r)
                            sides[arm] = z
                            rows.append(
                                dict(
                                    **prefix,
                                    arm=arm,
                                    tag=party[0].effect,
                                    tier=party[0].tier,
                                    **stat(z),
                                )
                            )
                        for arm in list(sides)[1:]:
                            diff.append(
                                dict(
                                    **prefix,
                                    vs=arm,
                                    **compare(sides["on"], sides[arm], 432),
                                )
                            )
    raw.close()
    write("owned", rows)
    write("owned-deltas", diff)
    reference = list(csv.DictReader((ROOT.parent / "round8/owned.csv").open()))
    for r in rows:
        if r["v"] != "W":
            continue
        prev = next(
            x
            for x in reference
            if x["path"] == "low-2240002"
            and x["key"] == "2"
            and x["arm"] == "current-" + r["load"] + "-" + r["arm"]
            and float(x["p"]) == r["p"]
        )
        assert int(prev["wins"]) == r["wins"] and math.isclose(
            float(prev["seconds"]), r["seconds"]
        )


if __name__ == "__main__":
    runs()
