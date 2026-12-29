from search import *
from statistics import median
from scenarios import unseen


def representatives():
    # Every restriction commits to a single outfit before the unseen scenarios.
    return [r for r in read("choices") if r["task"] in LABELS[3:] and r["id"]]


def rowdata(panel, combo, label, mode, battles):
    return [
        dict(
            panel=panel,
            id=encode(combo),
            gear=decode(combo),
            route=label,
            arm=mode,
            task=task,
            ms_with_rest=time_ms(r),
            **r,
        )
        for r, task in zip(battles, TASKS)
    ]


def controls():
    obs = []
    causal = []
    restr = []
    for panel in PANELS:
        grid = [r for r in read("choices") if r["panel"] == panel]

        def sample(t, k):
            return next(x for x in grid if x["task"] == t and x["scope"] == k)

        for t, w in zip(LABELS[3:], ROUTES):
            choice = sample(t, "all")
            combo = parse(choice["id"])
            g, f, fee = equip(panel, combo)
            base = full(panel, combo)
            assert costs(base)[LABELS.index(t)] == int(choice["ms"])
            benchmark = sum(k * int(sample(u, "all")["ms"]) for k, u in zip(w, TASKS))
            obs.extend(rowdata(panel, combo, t, "fixed", base))
            for mode, kw in [
                ("noPet", dict(pet=False)),
                ("silent1", dict(silent=(1,))),
                ("silent2", dict(silent=(2,))),
                ("remove1", dict(drop=1)),
                ("remove2", dict(drop=2)),
                ("muteAll", dict(modes=("mute",) * 3)),
                ("refundAll", dict(modes=("refund",) * 3)),
            ]:
                obs.extend(rowdata(panel, combo, t, mode, full(panel, combo, **kw)))
            for k in "MKS":

                def test(mode):
                    modes = tuple(mode if a.node == k else "on" for a in g)
                    z = full(panel, combo, modes=modes)
                    if any(a.node == k for a in g):
                        obs.extend(rowdata(panel, combo, t, k + mode, z))
                    return costs(z)[LABELS.index(t)]

                causal.append(
                    dict(
                        panel=panel,
                        task=t,
                        tag=k,
                        copies=sum(a.node == k for a in g),
                        fee=fee,
                        oracle_ms=benchmark,
                        fixed_ms=choice["ms"],
                        mute_ms=test("mute"),
                        refund_ms=test("refund"),
                        reselect_ms=sample(t, k + "0")["ms"],
                    )
                )
            for r in grid:
                if r["task"] == t and r["id"]:
                    results = full(panel, parse(r["id"]))
                    assert costs(results)[LABELS.index(t)] == int(r["ms"])
                    restr.append(
                        dict(
                            panel=panel,
                            task=t,
                            scope=r["scope"],
                            id=r["id"],
                            gear=r["gear"],
                            **dict(zip(TASKS, costs(results)[:3])),
                        )
                    )
    write("controls", obs)
    write("causal", causal)
    write("picks", restr)


def boundaries():
    # At zero armor on a single enemy, M and K buy no effects. For a fixed
    # front, full attack plain allies give earliest kill, hence an upper bound
    # on the total number of pulses the front has to survive (minimum count).
    rows = []
    for panel in PANELS:
        for idx, (tag, p) in enumerate(CAT):
            if tag[0] not in "-S":
                continue
            combo = (idx, 0, 0)
            assert CAT[0] == ("-0", "AAAAAA")
            g, f, _ = equip(panel, combo)
            a = g[0]
            scene = Scene("stress", 1, 1560, 0, 0)
            safe = observe(g, scene, factor=f)
            n = (safe["ms"] - 1) // 2000
            bound = min(
                (a.base.v * H + min(t - 1, a.rank) * 0.08 * H * a.base.credit() * f[0])
                / (a.base.m(0.5) * 1.2 * t)
                for t in range(1, n + 1)
            )
            limit = (math.ceil(4 * bound - 1e-8) - 1) / 4

            def run(d):
                r = observe(g, replace(scene, incoming=d), factor=f)
                if panel != "linked":
                    assert time_ms(r) == time_ms(fight(g, replace(scene, incoming=d)))
                return r

            assert time_ms(run(limit)) and not time_ms(run(limit + 0.25))
            result = run(18)
            rows.append(
                dict(
                    panel=panel,
                    front=tag,
                    pattern=p,
                    id=encode(combo),
                    pulses=n,
                    continuous_lt=bound,
                    grid_max=limit,
                    win_at18=result["win"],
                    alive=result["alive"],
                    first_death_ms=result["first_death_ms"],
                    ms=result["ms"],
                )
            )
    write("boundary", rows)


def transfer():
    picks = read("picks")
    hold = []
    tallies = []
    for seed in range(5911001, 5911013):
        config = unseen(seed)
        cache = {}
        for r in picks:
            key = (r["panel"], r["id"])
            if key not in cache:
                z = full(r["panel"], parse(r["id"]), config)
                cache[key] = (
                    costs(z),
                    "".join("C" if time_ms(a) else "D" if a["win"] else "L" for a in z),
                )
            times, result = cache[key]
            hold.append(
                dict(
                    seed=seed,
                    panel=r["panel"],
                    task=r["task"],
                    scope=r["scope"],
                    id=r["id"],
                    flags=result,
                    ms=times[LABELS.index(r["task"])],
                    pack=times[0],
                    plate=times[1],
                    stress=times[2],
                )
            )
    write("unseen", hold)
    for r in picks:
        a = [x for x in hold if x["panel"] == r["panel"] and x["task"] == r["task"]]
        fixed = [x for x in a if x["scope"] == "all"]
        restricted = [x for x in a if x["scope"] == r["scope"]]
        assert len(fixed) == len(restricted) == 12
        delta = [
            y["ms"] - x["ms"] for x, y in zip(fixed, restricted) if x["ms"] and y["ms"]
        ]
        tally = dict(
            panel=r["panel"],
            task=r["task"],
            scope=r["scope"],
            id=r["id"],
            fixed_ok=sum(x["ms"] > 0 for x in fixed),
            ok=sum(x["ms"] > 0 for x in restricted),
            casualty_win=sum(
                "D" in x["flags"] and "L" not in x["flags"] for x in restricted
            ),
            loss=sum("L" in x["flags"] for x in restricted),
            joint=len(delta),
            faster=sum(d < 0 for d in delta),
            equal=delta.count(0),
            slower=sum(d > 0 for d in delta),
            median_extra_ms=median(delta) if delta else None,
        )
        tallies.append(tally)
    write("summary", tallies)
    save("scenes", {s: unseen(s) for s in range(5911001, 5911013)})


if __name__ == "__main__":
    if sys.argv[1] == "dev":
        controls()
        boundaries()
    elif sys.argv[1] == "transfer":
        check("fixed.sha256")
        transfer()
