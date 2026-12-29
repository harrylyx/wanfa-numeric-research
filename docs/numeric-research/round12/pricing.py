from design import *


def check_prices(level, levels):
    count = 0
    for code in CODES[1:]:
        for slots in itertools.combinations(range(6), int(code[1])):
            gear = physical(0, code, "AVAVAV", levels)
            gear = tuple(
                replace(x, tag=code[0] if x.slot in slots else "") for x in gear
            )
            a, fx, fee, ids = resolve(gear, 0, level)
            assert resolve(gear[::-1], 0, level) == (a, fx, fee, ids)
            _, plain, cost, _ = resolve(gear, 0, level, "refund")
            mute, off, paid, _ = resolve(gear, 0, level, "mute")
            assert (
                not cost
                and not mute.rank
                and paid == fee
                and plain == off == Power()
                and a.base == mute.base
            )
            ratios = []
            for idx, pair in enumerate([slots[:2], slots[2:]]):
                ratios.append(
                    min(
                        1,
                        sum(B[j] * relative(levels[j], level) for j in pair)
                        / (24 if not idx else 18),
                    )
                )
            x, y = ratios
            goal = {"M": 0.55 * x + 0.35 * y, "K": 0.4 * (x + y), "S": 28.16 * (x + y)}[
                code[0]
            ]
            assert math.isclose(power(code, fx), goal)
            for j in slots:
                better = list(gear)
                better[j] = replace(gear[j], level=gear[j].level + 1)
                b, z, _, _ = resolve(better, 0, level)
                assert b.base.a >= a.base.a - 1e-10 and b.base.v >= a.base.v - 1e-10
                assert power(code, z) >= goal - 1e-10
                if code[0] == "S":
                    assert all(u >= v - 1e-10 for u, v in zip(z.shields, fx.shields))
                count += 1
    return count


def upper(level, ilv, armor, hp):
    # One enemy, no lost targets: a per-actor damage maximum is also the earliest
    # possible kill without deaths. Compare to a real full-attack plain squad.
    scene = Scene("armor", 1, hp, armor, 7)
    choices = []
    for i in range(3):

        def strength(j):
            a, fx, _, _ = one(i, j, level, ilv)
            return a.base.a * 45 / (45 + armor * (1 - fx.pierce))

        choices.append(max(range(141), key=strength))
    g, f, _ = assemble([one(i, j, level, ilv) for i, j in enumerate(choices)])
    r = arena.fight(g, replace(scene, incoming=0), factor=f)
    g0, f0, _ = assemble([one(i, 0, level, level) for i in range(3)])
    baseline = arena.fight(g0, scene, factor=f0)
    # Stronger than just comparing kill times: each action is dominated
    # even when the old squad is allowed to ignore incoming damage.
    ratios = [
        a.base.a * (45 + armor) / ((45 + armor * (1 - z.pierce)) * b.base.a)
        for a, z, b in zip(g, f, g0)
    ]
    assert max(ratios) < 1
    assert not r["win"] or (time_ms(baseline) and r["ms"] >= baseline["ms"])
    if not baseline["win"]:
        assert not r["win"]

    return dict(
        level=level,
        item=ilv,
        armor=armor,
        hp=hp,
        old_best_bound_ms=r["ms"],
        hit=int(r["win"]),
        plain_ms=baseline["ms"],
        plain_win=baseline["win"],
        old_peak_ratio=max(ratios),
        plain_removed=baseline["removed"],
        old_removed=r["removed"],
        gear=decode(choices),
    )


def pack_bound(level, ilv):
    # Give every action a perfect, zero-overkill hit against three live enemies,
    # even when no actor could legally combine best direct and best splash.
    g, f, _ = assemble([one(i, 0, level, level) for i in range(3)])
    scene = scenes(stages(90))[0]
    target = arena.fight(g, scene, factor=f)
    before = target["ms"] - 1
    total = 16 * (before // 4000)
    for i, a in enumerate(g):
        k = before // a.period
        peak = max(one(i, j, level, ilv)[0].base.a for j in range(141))
        bonus = max(one(i, j, level, ilv)[1].splash for j in range(141))
        total += 16 * peak * a.period / 1000 * (k + 2 * bonus * (k // 2))
    assert time_ms(target) and total < 900
    return dict(
        level=level,
        item=ilv,
        plain_ms=before + 1,
        old_damage_bound_before=total,
        hp=900,
    )


def main():
    lock("price.sha256")
    lock("protocol.sha256")
    rows = []
    bounds = []
    packs = []
    tested = 0
    for level in [30, 900, 1700, 10**6]:
        for lv in sorted(set([level, level - 10, 1])):
            tested += check_prices(level, [lv] * 6)
            for code in CODES[1:]:
                g, fx, fee = assemble(
                    [
                        resolve(physical(i, code, "AVAVAV", [lv] * 6), i, level)
                        for i in range(3)
                    ]
                )
                legacy, _, _ = prev.assemble(
                    [prev.unit(i, code, "AVAVAV", level, lv, False) for i in range(3)]
                )
                e = scenes(stages(90))["MKS".index(code[0])]
                before = prev.fight(legacy, e)
                after = arena.fight(g, e, factor=fx)
                if lv == level:
                    assert all(after[k] == v for k, v in before.items())
                rows.append(
                    dict(
                        level=level,
                        item=lv,
                        code=code,
                        fee=fee / 3,
                        power=power(code, fx[0]),
                        before_ms=before["ms"],
                        before_win=before["win"],
                        after_ms=after["ms"],
                        after_win=after["win"],
                        alive=after["alive"],
                        trigger=after["triggers"],
                    )
                )
        if level >= 1700:
            packs.append(pack_bound(level, 1))
            for ar in [90, 180, 450]:
                bounds.append(upper(level, 1, ar, 640))
    mixes = []
    for slots in [
        (1700, 1700, 1, 1),
        (1, 1, 1700, 1700),
        (1700, 1, 1700, 1),
        (1700, 1700, 1700, 1700),
    ]:
        tested += check_prices(1700, slots + (1700, 1700))
        for code, cheap in itertools.product(("M4", "K4", "S4"), (False, True)):
            levels = ((1700, 1700) + slots) if cheap else (slots + (1700, 1700))
            a, fx, fee, _ = resolve(physical(0, code, "AVAVAV", levels, cheap), 0, 1700)
            mixes.append(
                dict(
                    slots=slots,
                    cheap=cheap,
                    code=code,
                    fee=fee,
                    power=power(code, fx),
                    shields=fx.shields,
                )
            )
    r = next(
        x for x in rows if x["level"] == 1700 and x["item"] == 1 and x["code"] == "K4"
    )
    assert r["before_ms"] == 18000 and r["after_ms"] > 27000
    write("prices", rows)
    write("mixed", mixes)
    write("upper", bounds)
    write("pack", packs)
    save("pricing", dict(checked_upgrades=tested, old_K=r))


if __name__ == "__main__":
    main()
