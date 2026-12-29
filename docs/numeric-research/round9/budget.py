from experiments import *


def panel():
    data = []
    for i, r in enumerate(ROLES):
        zero = tuple(kit(i, 0))
        x, y, b = allocation(i)
        base = P["classes"][r]
        m = mitigation(base["armor"], base["res"])
        h = hero(i, i, zero, 30, 30)
        a, hp, *_ = ratings(zero, 30, ())
        dps = (h.atk - 1.2 * a) * 1.0754 / base["period"]
        life = h.hp - 5 * hp
        raw = life / m + h.bank
        assert math.isclose(dps, 16 * x) and math.isclose(raw, 176 * (2 - x))
        data.append(
            dict(
                role=r,
                x=x,
                raw_dps=dps,
                hp=life,
                m=m,
                bank=h.bank,
                ehp=raw,
                seconds=raw / 30,
                work=dps * raw / 30,
                heal60=60 * m,
                extra_s=60 / 30,
            )
        )
    write("budget", data)
    rows = []
    for t in ["012", "312", "510", "350"]:

        def proxy(g):
            return sum(h.atk * (1 + 0.9425 * h.crit) * U / h.period for h in team(t, g))

        g = [list(kit(int(r), i, 20, 2)) for i, r in enumerate(t)]
        d = proxy(g)
        for i in range(18):
            k, s = divmod(i, 6)
            g[k][s] = replace(g[k][s], enh=1)
            v = proxy(g)
            rows.append(
                dict(
                    team=t,
                    count=i + 1,
                    dps=v,
                    vs_start=v / d - 1,
                    geometric_upper_min=(v / d) ** (1 / (i + 1)) - 1,
                    needed=1.03 ** (i + 1) - 1,
                )
            )
    write("ceiling", rows)


def interval(xs):
    val = st.fmean(xs)
    rad = 1.96 * st.stdev(xs) / math.sqrt(len(xs))
    return dict(delta=val, lo=val - rad, hi=val + rad)


def factorial():
    raw = Raw("ablation")
    rows = []
    effects = []
    masks = list(itertools.product([0, 1], repeat=4))
    fixed = [kit(int(r), j) for j, r in enumerate("016")]
    for p in [1.6, 2.2]:
        cube = {}
        for mask in masks + [None]:
            model.VAR = "W" if mask else "B"
            code = "".join(map(str, mask)) if mask else "BR"
            for t in ["016", "036", "015", "035"]:
                a = team(t, fixed)
                z = []
                for e in PLAN["development"]["enemies"]:
                    for seed in range(3110001, 3110013):
                        r = fight(a, e, seed, p, CFG, switches=mask or (1, 1, 1, 1))
                        raw.w.writerow(
                            ["factor", code, t, e, p, "none", 1, 0, seed, *r]
                        )
                        z.append(r)
                cube[mask, t] = [st.fmean(j.win for j in z[i::12]) for i in range(12)]
                rows.append(
                    dict(
                        mask=code,
                        p=p,
                        team=t,
                        win=st.fmean(cube[mask, t]),
                        hp=st.fmean(r.hp for r in z),
                        heal=st.fmean(r.healed for r in z),
                    )
                )
            vals = [
                a - b - c + d
                for a, b, c, d in zip(
                    *(cube[mask, t] for t in ["035", "036", "015", "016"])
                )
            ]
            effects.append(dict(p=p, team="interaction", factor=code, **interval(vals)))
        for t in ["016", "036", "015", "035"]:
            for j, name in enumerate(["mitigation", "sustain", "limit", "emergency"]):
                vals = [
                    sum(cube[m, t][i] * (2 * m[j] - 1) / 8 for m in masks)
                    for i in range(12)
                ]
                effects.append(dict(p=p, team=t, factor=name, **interval(vals)))
            effects.append(
                dict(
                    p=p,
                    team=t,
                    factor="BR-W",
                    **interval(
                        [a - b for a, b in zip(cube[None, t], cube[(1,) * 4, t])]
                    ),
                )
            )
    raw.close()
    write("ablation", rows)
    write("factor-deltas", effects)


if __name__ == "__main__":
    panel()
    factorial()
