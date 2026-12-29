from design import *
from grid import LABELS
from pricing import check_prices, upper, pack_bound
from scenes12 import panel as newscene
from collections import defaultdict


def dev():
    lock("grid.sha256")
    lock("price.sha256")
    lock("protocol.sha256")
    dif = read("checks")
    assert len(dif) == 4096
    assert len(read("rechecked")) == 16
    by = read("by_posture")
    pool = read("pool")
    pooled = {(r["panel"], r["task"], r["scope"], r["ban"]): r for r in pool}
    separate = {(r["panel"], r["formation"], r["task"], r["scope"]): r for r in by}
    tests = []
    picks = []
    margin = []

    def gate(case, ok, detail):
        tests.append(dict(case=case, met=bool(ok), detail=detail))

    for panel in PANELS:

        def get(task, scope="all", ban="none"):
            return pooled[panel, task, scope, ban]

        for task in LABELS[3:]:
            for scope in (
                "plain",
                "M0",
                "K0",
                "S0",
                "noRepeat",
                "all",
                "mixed",
                "triple",
                "distinct3",
            ):
                r = get(task, scope)
                if scope in ("plain", "M0", "K0", "S0"):
                    gate(f"{panel}.{task}.{scope}", int(r["ok"]) > 0, r["ok"])
                if r["id"]:
                    picks.append(
                        dict(
                            panel=panel,
                            task=task,
                            scope=scope,
                            formation=r["formation"],
                            id=r["id"],
                            gear=r["gear"],
                            dev_ms=r["ms"],
                        )
                    )
            for k in POSTURES:
                r = get(task, "all", k)
                gate(f"{panel}.{task}.without{k}", int(r["ok"]) > 0, r["ok"])
            g = [
                k for k in POSTURES[1:] if int(separate[panel, k, task, "plain"]["ok"])
            ]
            gate(f"{panel}.{task}.paid", len(g) >= 2, "/".join(g))
            gate(
                f"{panel}.{task}.original",
                int(separate[panel, "0", task, "all"]["ok"]) > 0,
                separate[panel, "0", task, "all"]["ok"],
            )
        for task, ban in [("pack", "M0"), ("plate", "K0")]:
            x, y = [int(get(task, k)["ms"]) for k in ["all", ban]]
            gate(f"{panel}.{task}.specialist", 0 < x < y, f"{x}/{y}")
        r = play(panel, (14, 0, 0), "12")
        gate(f"{panel}.plainPreset", all(map(time_ms, r)), costs(r)[3])
        picks.append(
            dict(
                panel=panel,
                task="111",
                scope="preset",
                formation="12",
                id="14.0.0",
                gear=decode((14, 0, 0)),
                dev_ms=costs(r)[3],
            )
        )
        frontiers = []
        for j in [14, 113, 140]:
            g, f, _ = party(panel, (j, 0, 0))
            scores = []
            for step in range(161):
                x = arena.fight(g, Scene("stress", 1, 1560, 0, step / 4), factor=f)
                if time_ms(x):
                    scores.append(step / 4)
            assert len(scores) == scores[-1] * 4 + 1
            frontiers.append(scores[-1])
            margin.append(
                dict(panel=panel, id=j, front=CAT[j][0], max_incoming=scores[-1])
            )
        gate(f"{panel}.S", frontiers[0] < frontiers[1] < frontiers[2], frontiers)
    for x in picks:
        r = play(x["panel"], parse(x["id"]), x["formation"])
        assert costs(r)[LABELS.index(x["task"])] == int(x["dev_ms"])
    write("margin", margin)
    write("dev", tests)
    write("picks", picks)
    print(len(tests), [r for r in tests if not r["met"]])
    assert all(r["met"] for r in tests)


def transfer(start=6912001):
    lock("picks.sha256")
    assert all(x["met"] == "True" for x in read("dev"))
    picks = read("picks")
    worlds = {}
    records = []
    prices = []
    for seed in range(start, start + 24):
        cfg, lv, old, levels = newscene(seed)
        worlds[seed] = dict(scenes=cfg, level=lv, item=old, mixed=levels)
        n = check_prices(lv, levels)
        ar = cfg[1]
        prices.append(
            dict(
                seed=seed,
                checks=n,
                **upper(lv, old, ar[2], ar[1]),
                **{"pack_" + k: v for k, v in pack_bound(lv, old).items()},
            )
        )
        replay = {}
        for x in picks:
            # The same unseen grid is used for high/base. They are training
            # policies, not four independent sets of worlds.
            key = x["panel"], x["formation"], x["id"]
            if key not in replay:
                replay[key] = play(x["panel"], parse(x["id"]), x["formation"], cfg)
            z = replay[key]
            records.append(
                dict(
                    seed=seed,
                    **x,
                    elapsed=costs(z)[LABELS.index(x["task"])],
                    flags="".join(
                        "C" if time_ms(y) else "D" if y["win"] else "L" for y in z
                    ),
                    times=[y["ms"] for y in z],
                    deaths=z[-1]["deaths"],
                    left=z[-1]["lead_hp"],
                )
            )
    totals = []
    for x in picks:
        a = [
            r for r in records if all(x[k] == r[k] for k in ("panel", "task", "scope"))
        ]
        assert len(a) == 24
        totals.append(
            dict(
                **x,
                success=sum(r["elapsed"] > 0 for r in a),
                loss=sum("L" in r["flags"] for r in a),
                casualty=sum("D" in r["flags"] and "L" not in r["flags"] for r in a),
            )
        )
    failures = [
        r["seed"] for r in records if r["scope"] == "preset" and not r["elapsed"]
    ]
    save("worlds", worlds)
    write("hold", records)
    write("summary", totals)
    write("level_hold", prices)
    save(
        "decision",
        dict(
            formal=False,
            dev=True,
            worlds=24,
            blocked=sorted(set(failures)),
            structural=not failures,
        ),
    )
    print("holdout failed worlds", sorted(set(failures)))


if __name__ == "__main__":
    if sys.argv[1] == "dev":
        dev()
    elif sys.argv[1] == "transfer":
        transfer()
