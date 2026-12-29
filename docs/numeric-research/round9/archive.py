"""Restricted play, equal-point factorial and finite quality-diversity screen."""

from experiments import *
from journey import focus
from budget import interval


def equip(t, pair, profile):
    base = builds(t, "AB", 4, profile)
    gear = [
        [replace(x, tag=pair[i] if x.tag and pair[i] != "-" else "").check() for x in g]
        for i, g in enumerate(base)
    ]
    return team(t, gear)


def calculate(v):
    model.VAR = v
    raw = Raw(v + "-archive")
    scores = defaultdict(dict)
    views = defaultdict(dict)
    aliases = {}
    unique = {}
    rows = []
    pairs = ["".join(x) for x in itertools.permutations(EFFECTS, 2)]
    for pair, profile in itertools.product(
        ["--"] + [f"{k}-" for k in EFFECTS] + [f"-{k}" for k in EFFECTS] + pairs,
        Q["profiles"][:2],
    ):
        name = pair + "-" + profile
        parties = tuple(equip(t, pair, profile) for t in Q["teams"])
        aliases[name] = unique.setdefault(parties, name)
        if name != aliases[name]:
            continue
        for (t, a), e, p in itertools.product(
            zip(Q["teams"], parties), Q["enemies"], Q["pressure"]
        ):
            z = raw.collect("archive", name, t, e, p, a, start=3120001, n=4)
            scores[t, e, p][name] = stat(z)
            views[name][t, e, p] = z
    raw.close()
    save(v + "-aliases", aliases)
    changes = []
    for mode, ps in [("all", [1.6, 2.2]), ("1.6", [1.6]), ("2.2", [2.2])]:
        for name, g in views.items():
            z = [x for (t, e, p), chunk in g.items() if p in ps for x in chunk]
            d = stat(z)
            measures = [
                d["hp"],
                sum(x.healed for x in z) / d["seconds"],
                sum(x.procs for x in z) / d["seconds"],
            ]
            cell = "".join(
                str(sum(m >= b for b in Q[k]))
                for k, m in zip(("hp", "hps", "procs"), measures)
            )
            rows.append(
                dict(
                    mode=mode,
                    build=name,
                    cell=cell,
                    **{k: d[k] for k in ("n", "wins", "win", "hp", "per_h")},
                )
            )
    for (t, e, p), s in scores.items():
        for pair, profile in itertools.product(pairs, Q["profiles"][:2]):
            keys = [
                aliases[x + "-" + profile]
                for x in ["--", pair[0] + "-", "-" + pair[1], pair]
            ]
            arms = [s[k] for k in keys]
            out = dict(team=t, enemy=e, p=p, pair=pair, profile=profile)
            for j in ["win", "per_h", "hp"]:
                a, b, c, d = [x[j] for x in arms]
                out.update(
                    {
                        j + "_base": a,
                        j + "_first": b - a,
                        j + "_second": c - a,
                        j + "_both": d - a,
                        j + "_interaction": d - b - c + a,
                    }
                )
            changes.append(out)
    write(v + "-factorial", changes)
    write(v + "-builds", rows)
    summaries = []
    for pool, mode in itertools.product([EFFECTS, "BDF"], ["all", "1.6", "2.2"]):
        choices = {name for name in views if set(name[:2]) <= set(pool)}
        feasible = {
            r["build"]: r["cell"]
            for r in rows
            if r["mode"] == mode and r["win"] >= 0.5 and r["build"] in choices
        }
        variants = {
            "full": choices,
            "eligible": set(feasible),
            "with_plain": {b for b in views if set(b[:2]) <= set(pool + "-")},
        }
        for k in list(pool) + ["DF"]:
            variants["ban" + k] = {b for b in choices if not set(k) & set(b[:2])}
        for kind, opts in variants.items():
            votes = Counter()
            lost = []
            best = []
            viability = [[], []]
            for (t, e, p), s in scores.items():
                if mode != "all" and p != float(mode):
                    continue
                rates = {b: s[b]["per_h"] for b in opts}
                value = max(rates.values(), default=0)
                best.append(value)
                viability[int("3" in t or "5" in t)].append(
                    max((s[b]["win"] for b in opts), default=0) >= 0.6
                )
                if not value:
                    lost.append([t, e, p])
                    continue
                win = sorted(k for k, r in rates.items() if abs(r - value) < 1e-8)
                for k in win:
                    votes[k] += 1 / len(win)
            share = {b: n / sum(votes.values()) for b, n in votes.items()}
            inc = {k: sum(n for b, n in share.items() if k in b[:2]) for k in pool}
            summaries.append(
                dict(
                    pool=pool,
                    mode=mode,
                    kind=kind,
                    size=len(opts),
                    eligible=len(feasible),
                    cells=len(set(feasible.values())),
                    unresolved=len(lost),
                    mean_best=st.fmean(best),
                    top=max(share.values(), default=None),
                    max_incidence=max(inc.values()) if share else None,
                    other=st.fmean(viability[0]),
                    support=st.fmean(viability[1]),
                    winners=share,
                    incidence=inc,
                    zero=lost,
                )
            )
    save(v + "-restricted", summaries)


def acquisition():
    records = []
    # Independent random stream per opportunity. Number of draws within one
    # drop can change across catalogues, without shifting subsequent rolls.
    for low, seed, pool in itertools.product(
        [False, True], range(3121001, 3121129), [EFFECTS, "BDF"]
    ):
        model.EFFECTS = pool
        needed = [(k, j) for k in "BD" for j in range(4)]
        seen = set()
        history = {}
        first = None
        pity = 0
        for i in range(1, 2081):
            k, j = next(x for x in needed if x not in seen)
            m, h = history.get((k, j), (0, 0))
            pity += int(h == 259)
            x, m, h = focus(
                random.Random(seed * 4096 + i), i, 30, k, j, m, h, False, low
            )
            history[k, j] = m, h
            if x.q == 4:
                seen.add((x.tag, x.slot))
            if not first and set(needed[:4]) <= seen:
                first = i
            if set(needed) <= seen:
                break
        assert set(needed) <= seen and first <= 1040
        records.append(
            dict(low=low, seed=seed, pool=pool, first4=first, both=i, pity=pity)
        )
    model.EFFECTS = EFFECTS
    write("acquisition", records)
    summary = []
    for low, goal in itertools.product([False, True], ["first4", "both"]):
        seq = [
            [r[goal] for r in records if r["low"] == low and r["pool"] == pool]
            for pool in [EFFECTS, "BDF"]
        ]
        for pool, a in zip([EFFECTS, "BDF"], seq):
            summary.append(
                dict(
                    low=low,
                    goal=goal,
                    pool=pool,
                    mean=st.fmean(a),
                    median=st.median(a),
                    p90=sorted(a)[115],
                    **interval([x - y for x, y in zip(a, seq[0])]),
                )
            )
    write("drop-cost", summary)


if __name__ == "__main__":
    for v in ["B", "R"]:
        calculate(v)
    acquisition()
