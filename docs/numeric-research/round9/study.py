from experiments import *

grid = PLAN["development"]
T, E = grid["teams"], grid["enemies"]


def hits(d, keys, threshold):
    return any(d[k] is not None and d[k] >= threshold for k in keys)


def common():
    pref = "common-"
    w = Raw("common")

    def run(k, arm, t, e, p, a, rescue=False):
        return w.collect(
            k, arm, t, e, p, a, rescue=rescue, start=grid["seed"], n=grid["n"]
        )

    rows = []
    summary = {}
    for p in PLAN["pressure"]:
        groups = [[], []]
        for ix, t in enumerate(T):
            for e in E:
                x = run("pressure", "base", t, e, p, team(t))
                groups[int(ix >= 6)] += x
                rows.append(dict(team=t, enemy=e, p=p, **stat(x)))
        both = sum(groups, [])
        n = grid["n"]
        y = [st.fmean(x.win for x in both[i::n]) for i in range(n)]
        m = st.fmean(y)
        d = 1.96 * st.stdev(y) / math.sqrt(n)
        a, b = [stat(g)["win"] for g in groups]
        summary[str(p)] = dict(
            win=m,
            lo=max(0, m - d),
            hi=min(1, m + d),
            other=a,
            support=b,
            gap=abs(a - b),
            median=st.median(x.us / U for x in both if x.win)
            if any(x.win for x in both)
            else None,
        )
    write(pref + "pressure-cells", rows)
    save(pref + "pressure", summary)
    rows = []
    good = set()

    for k, c, s, idx, enemy in tests:
        t, e = T[idx], E[enemy]
        for tier, p in itertools.product([1, 3, 5], [1, 1.6, 2.2]):
            z = []
            for key in (k, c):
                gear = [list(kit(int(r), i)) for i, r in enumerate(t)]
                gear[0][s] = piece(s, key, tier)
                z.append(
                    run(KEYS[k] + "-" + str(tier), KEYS[key], t, e, p, team(t, gear))
                )
            d = compare(*z, 297)
            success = hits(d, ["win", "hp", "per_h"], 0.03)
            if success and tier == 3:
                good.add(KEYS[k])
            rows.append(
                dict(
                    stat=KEYS[k],
                    control=KEYS[c],
                    team=t,
                    enemy=e,
                    p=p,
                    tier=tier,
                    slot=s,
                    points=piece(s, k, tier).aff[0][2] * G["budget_by_slot"][s] / 1e6,
                    wins=stat(z[0])["wins"],
                    base=stat(z[1])["wins"],
                    passed=success,
                    **d,
                )
            )
    write(pref + "attribute-deltas", rows)

    save("single-pass", sorted(good))
    w.close()


def mechanism(variant):
    model.VAR = variant
    pref = variant + "-"
    w = Raw(variant + "-mechanism")

    def run(k, arm, t, e, p, a, rescue=False):
        return w.collect(
            k, arm, t, e, p, a, rescue=rescue, start=grid["seed"], n=grid["n"]
        )

    arms = []
    rows = []
    benefit = set()
    cost = set()
    for k, (i, main, alt) in zip(EFFECTS, MECH):
        t = T[i]
        gear = [
            kit(int(r), j, tag=k if j == 0 else "", form=4 if j == 0 else 0)
            for j, r in enumerate(t)
        ]
        plain = [[scatter(x) for x in g] for g in gear]
        assert team(t, plain) == team(t, gear, want="")
        for scene, p in itertools.product([main, alt], [1.6, 2.2]):
            e = E[scene]
            z = {}
            for arm, a in [
                ("on", team(t, gear)),
                ("mute", team(t, gear, off=True)),
                ("refund", team(t, plain)),
            ]:
                z[arm] = run(k, arm, t, e, p, a, True)
                arms.append(
                    dict(
                        effect=k,
                        team=t,
                        enemy=e,
                        p=p,
                        primary=scene == main,
                        arm=arm,
                        **stat(z[arm]),
                    )
                )
            triggered = stat(z["on"])["trigger"]
            win = True
            for arm in ("mute", "refund"):
                d = compare(z["on"], z[arm], 120)
                win &= hits(d, ["win", "per_h"], 0.05)
                if (
                    scene == alt
                    and arm == "refund"
                    and any(d[j] != None and d[j] <= -0.05 for j in ["win", "per_h"])
                ):
                    cost.add(k)
                rows.append(
                    dict(
                        effect=k,
                        team=t,
                        enemy=e,
                        p=p,
                        primary=scene == main,
                        vs=arm,
                        trigger=triggered,
                        **d,
                    )
                )
            if scene == main and triggered and win:
                benefit.add(k)
    write(pref + "mechanism-cells", arms)
    write(pref + "mechanism-deltas", rows)
    w.close()

    save(
        pref + "mechanism",
        dict(gain=sorted(benefit), loss=sorted(cost), joint=sorted(benefit & cost)),
    )


def curve():
    raw = Raw("curves")
    rows = []
    for k, c, s, idx, enemy in tests:
        t, e = T[idx], E[enemy]
        for tier, p in itertools.product([1, 3, 5], [1, 1.6, 2.2]):
            z = []
            for depth in range(4):
                gear = [list(kit(int(r), i)) for i, r in enumerate(t)]
                for i in range(3):
                    gear[i][s] = replace(
                        piece(s, k if i < depth else c, tier), uid=1 + 6 * i + s
                    )
                z.append(
                    raw.collect(
                        f"{KEYS[k]}-T{tier}",
                        depth,
                        t,
                        e,
                        p,
                        team(t, gear),
                        start=3111001,
                        n=12,
                    )
                )
                if not depth:
                    continue
                d = compare(z[-1], z[0], 891)
                step = compare(z[-1], z[-2], 891)
                rows.append(
                    dict(
                        stat=KEYS[k],
                        control=KEYS[c],
                        tier=tier,
                        p=p,
                        team=t,
                        enemy=e,
                        depth=depth,
                        role=t[depth - 1],
                        wins=stat(z[-1])["wins"],
                        base=stat(z[0])["wins"],
                        **d,
                        **{"step_" + k: v for k, v in step.items()},
                    )
                )
    raw.close()
    write("curves", rows)


if __name__ == "__main__":
    common()
    curve()
    for variant in ["B", "R"]:
        mechanism(variant)
