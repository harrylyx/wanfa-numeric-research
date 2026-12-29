"""Locked paired tests. Every raw row includes the analytical seed and actual outcomes."""

import csv, gzip, itertools, json, math, statistics as st
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from model import *
from battle import *

H = PLAN["holdout"]
Q = PLAN["qd"]
CFG = json.loads((ROOT / "candidate.json").read_text())["cfg"]
OUT = ROOT / "raw"


def save(name, obj):
    (ROOT / (name + ".json")).write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)
    )


def write(name, rows):
    with (ROOT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


class Raw:
    def __init__(self, name):
        self.f = gzip.open(OUT / (name + ".csv.gz"), "wt", compresslevel=2)
        self.w = csv.writer(self.f)
        self.w.writerow(
            [
                "group",
                "arm",
                "team",
                "enemy",
                "p",
                "pet",
                "guard",
                "rescue",
                "seed",
                *Result._fields,
            ]
        )

    def collect(
        self,
        label,
        arm,
        t,
        e,
        p,
        a,
        pet="none",
        guard=True,
        rescue=False,
        start=1210001,
        n=256,
        cfg=CFG,
    ):
        z = []
        for seed in range(start, start + n):
            r = fight(a, e, seed, p, cfg, pet, guard, rescue)
            self.w.writerow(
                [label, arm, t, e, p, pet, int(guard), int(rescue), seed, *r]
            )
            z.append(r)
        return z

    def close(self):
        self.f.close()


def stat(z):
    n = len(z)
    wins = sum(x.win for x in z)
    m = wins / n
    sec = sum(x.us + REST for x in z) / U
    a = 1.96**2
    d = 1.96 * math.sqrt(n * m * (1 - m) + a / 4)
    return dict(
        n=n,
        wins=wins,
        win=m,
        lo=max(0, (wins + a / 2 - d) / (n + a)),
        hi=min(1, (wins + a / 2 + d) / (n + a)),
        per_h=3600 * wins / sec,
        hp=st.fmean(r.hp for r in z),
        alive=st.fmean(r.alive for r in z),
        seconds=sec,
        trigger=sum(int(r.triggers.split("/")[0]) for r in z),
        timeout=sum(x.failure == "timeout" for x in z),
    )


def compare(a, b, count):
    """Paired influence function for ratio of renewal rates. No relative claim with zero denominator."""
    aa = stat(a)
    bb = stat(b)
    n = len(a)
    out = {}
    z = st.NormalDist().inv_cdf(1 - 0.025 / count)
    for k in ["win", "hp", "per_h"]:
        delta = aa[k] - bb[k]
        if k == "per_h":
            if not bb[k]:
                out.update(per_h=None, per_h_lo=None, per_h_hi=None, per_h_adj_lo=None)
                continue
            ratio = aa[k] / bb[k]
            delta = ratio - 1
            ds = [
                (
                    (x.win - aa[k] * (x.us + REST) / (3600 * U)) / aa["seconds"]
                    - ratio
                    * (y.win - bb[k] * (y.us + REST) / (3600 * U))
                    / bb["seconds"]
                )
                * n
                * 3600
                / bb[k]
                for x, y in zip(a, b)
            ]
        else:
            ds = [getattr(x, k) - getattr(y, k) for x, y in zip(a, b)]
        se = st.stdev(ds) / math.sqrt(n)
        out.update(
            {
                k: delta,
                k + "_lo": delta - 1.96 * se,
                k + "_hi": delta + 1.96 * se,
                k + "_adj_lo": delta - z * se,
            }
        )
    return out


def pressure():
    w = Raw("pressure")
    rows = []
    summary = {}
    for p in PLAN["pressure"]:
        allrows = []
        for t, e in itertools.product(H["teams"], H["enemies"]):
            x = w.collect("pressure", "base", t, e, p, team(t))
            allrows += x
            rows.append(dict(team=t, enemy=e, p=p, **stat(x)))
        # Same seeds reused across contexts. Cluster mean CI across seeds, conditional on the grid.
        y = [st.fmean(r.win for r in allrows[i::256]) for i in range(256)]
        mid = st.fmean(y)
        d = 1.96 * st.stdev(y) / 16
        summary[str(p)] = dict(
            win=mid,
            lo=max(0, mid - d),
            hi=min(1, mid + d),
            n=len(allrows),
            median=st.median(x.us / U for x in allrows if x.win)
            if any(x.win for x in allrows)
            else None,
        )
    w.close()
    write("pressure-cells", rows)
    save("pressure", summary)


def builds(t, pair, form, profile=""):
    return tuple(
        kit(int(r), i, tag=pair[i], form=form, profile=profile)
        if i < 2
        else kit(int(r), i)
        for i, r in enumerate(t)
    )


def mechanism():
    w = Raw("mechanisms")
    rows = []
    pairs = []
    scenes = ["flank3", "ward3", "rot3", "healer3", "rot3"]
    for j, (k, t) in enumerate(zip(EFFECTS, ["045", "130", "361", "405", "260"])):
        g = [
            kit(int(r), i, tag=k if i == 0 else "", form=4 if i == 0 else 0)
            for i, r in enumerate(t)
        ]
        plain = [[scatter(x) for x in row] for row in g]
        assert team(t, plain) == team(t, g, want="")
        for scene, p in itertools.product([0, 1], [1.6, 2.2]):
            e = scenes[(j + scene) % 5]
            z = {}
            key = dict(effect=k, team=t, enemy=e, p=p, primary=1 - scene)
            for arm, a in [
                ("on", team(t, g)),
                ("mute", team(t, g, off=True)),
                ("refund", team(t, plain)),
            ]:
                z[arm] = w.collect(k, arm, t, e, p, a, rescue=True)
                rows.append(dict(**key, arm=arm, **stat(z[arm])))
            for arm in ("mute", "refund"):
                pairs.append(
                    dict(
                        **key,
                        vs=arm,
                        trigger=stat(z["on"])["trigger"],
                        **compare(z["on"], z[arm], 120),
                    )
                )
    write("mechanism-cells", rows)
    write("mechanism-deltas", pairs)
    w.close()


# stat, comparison, slot, target team, target enemy
tests = [
    (0, 4, 0, "045", "flank3"),
    (1, 0, 2, "045", "rot3"),
    (2, 3, 1, "405", "flank3"),
    (3, 2, 1, "130", "ward3"),
    (4, 0, 0, "045", "healer3"),
    (5, 0, 0, "130", "flank3"),
    (6, 0, 0, "130", "ward3"),
    (7, 3, 1, "361", "rot3"),
    (8, 1, 3, "524", "rot3"),
    (9, 0, 4, "260", "healer3"),
    (10, 0, 4, "405", "ward3"),
]


def attributes():
    w = Raw("attributes")
    rows = []
    for k, c, s, t, e in tests:
        for p in (1, 1.6, 2.2):
            z = []
            for key in (k, c):
                g = [list(kit(int(r), i)) for i, r in enumerate(t)]
                g[0][s] = item(s + 1, s, 30, 0, [key])
                z.append(w.collect(KEYS[k], KEYS[key], t, e, p, team(t, g)))
            rows.append(
                dict(
                    stat=KEYS[k],
                    vs=KEYS[c],
                    slot=s,
                    team=t,
                    enemy=e,
                    p=p,
                    points=G["budget_by_slot"][s] * g[0][s].aff[0][2] / 1e6,
                    wins=stat(z[0])["wins"],
                    control=stat(z[1])["wins"],
                    **compare(*z, 99),
                )
            )
    w.close()
    write("attribute-deltas", rows)


def dependencies():
    w = Raw("dependencies")
    rows = []
    pairs = []
    for t, e in itertools.product(["260", "361"], ["ward3", "rot3"]):
        a = team(t, builds(t, "DF", 4))
        base = None
        for pet, guard, rescue in [(k, True, True) for k in PETS] + [
            ("none", False, True),
            ("none", True, False),
        ]:
            z = w.collect(
                "DF", "isolate", t, e, 2.2, a, pet, guard, rescue, start=1240001
            )
            k = dict(
                team=t, enemy=e, p=2.2, pair="DF", pet=pet, guard=guard, rescue=rescue
            )
            rows.append(dict(**k, **stat(z)))
            if base is None:
                base = z
            else:
                pairs.append(dict(**k, **compare(z, base, 84)))
    for t, e, p, pair, guard in itertools.product(
        H["teams"], ["ward3", "rot3"], [1.6, 2.2], ["DF", "EA"], [True, False]
    ):
        a = team(t, builds(t, pair, 4))
        z = w.collect(pair, "reopt", t, e, p, a, guard=guard, rescue=True, start=1241001)
        rows.append(
            dict(
                team=t,
                enemy=e,
                p=p,
                pair=pair,
                pet="none",
                guard=guard,
                rescue=True,
                **stat(z),
            )
        )
    w.close()
    write("dependency-cells", rows)
    write("dependency-deltas", pairs)


def screen():
    w = Raw("teams")
    rows = []
    for j, roles in enumerate(itertools.product(range(7), repeat=3)):
        t = "".join(map(str, roles))
        a = team(t, q=0)
        for p in (0, 1.6, 2.2):
            z = []
            for i, e in enumerate(H["enemies"]):
                z += w.collect(
                    "ordered",
                    "common",
                    t,
                    e,
                    p,
                    a,
                    PETS[(i + j) % 6],
                    start=1220001 + i,
                    n=1,
                )
            rows.append(dict(team=t, p=p, **stat(z)))
    w.close()
    write("ordered-screen", rows)


def qd():
    w = Raw("qd")
    archive = {}
    aliases = {}
    for pair, form, profile in itertools.product(
        itertools.permutations(EFFECTS, 2), Q["forms"], Q["profiles"]
    ):
        parties = tuple(team(t, builds(t, pair, form, profile)) for t in Q["teams"])
        name = "".join(pair) + "-" + str(form) + "-" + profile
        aliases[name] = archive.setdefault(parties, name)
    save("qd-aliases", aliases)
    groups = defaultdict(dict)
    rows = []
    for parties, b in archive.items():
        allz = []
        for (t, a), e, p in itertools.product(
            zip(Q["teams"], parties), Q["enemies"], Q["pressure"]
        ):
            z = w.collect("qd", b, t, e, p, a, start=1230001, n=8)
            allz += z
            groups[(t, e, p)][b] = stat(z)["per_h"]
        for mode, z in [
            ("all", allz),
            ("advanced", sum((allz[j : j + 8] for j in range(0, len(allz), 16)), [])),
        ]:
            stx = stat(z)
            sec = stx["seconds"]
            metrics = [
                stx["hp"],
                sum(x.healed for x in z) / sec,
                sum(x.procs for x in z) / sec,
            ]
            cell = "".join(
                str(sum(m >= v for v in Q[k]))
                for k, m in zip(("hp", "hps", "procs"), metrics)
            )
            rows.append(dict(build=b, mode=mode, cell=cell, **stx))
    w.close()
    write("qd-builds", rows)
    summary = {}
    for mode in ("all", "advanced"):
        good = {
            x["build"]: x["cell"]
            for x in rows
            if x["mode"] == mode and x["win"] >= Q["feasible"]
        }
        for restrict in ("", "D", "F", "DF", "eligible"):
            top = Counter()
            lost = []
            best = []
            for c, d in groups.items():
                if mode == "advanced" and c[2] != 1.6:
                    continue
                choices = {
                    b: v
                    for b, v in d.items()
                    if (
                        b in good
                        if restrict == "eligible"
                        else not set(b[:2]) & set(restrict)
                    )
                }
                hi = max(choices.values(), default=0)
                best.append(hi)
                if not hi:
                    lost.append(c)
                    continue
                wins = [k for k, v in choices.items() if abs(v - hi) < 1e-8]
                for k in wins:
                    top[k] += 1 / len(wins)
            shares = {k: v / sum(top.values()) for k, v in top.items()}
            summary[mode + "-" + restrict] = dict(
                unique=len(archive),
                eligible=len(good),
                cells=dict(Counter(good.values())),
                unresolved=lost,
                mean_best=st.fmean(best),
                top=max(shares.values(), default=None),
                effective=math.exp(-sum(v * math.log(v) for v in shares.values()))
                if shares
                else 0,
                incidence={
                    k: sum(v for b, v in shares.items() if k in b[:2]) for k in EFFECTS
                },
                winners=shares,
            )
    save("qd", summary)


def sensitivity():
    w = Raw("sensitivity")
    rows = []
    for name in [
        "base",
        "haste",
        "hp",
        "heal",
        "armor",
        "crit_mult",
        "block",
        "direct",
        "wave",
        "defensive",
        "offensive",
    ]:
        for f in [1] if name == "base" else [0.98, 1.02]:
            c = list(CONV)
            cfg = [*CFG, 0.45, 1.9425]
            if name in KEYS:
                c[KEYS.index(name)] *= f
            if name in ("direct", "wave", "block", "crit_mult"):
                cfg[["direct", "wave", "block", "crit_mult"].index(name)] *= f
            if name in ("offensive", "defensive"):
                for k in (
                    [0, 4, 5, 6, 9, 10] if name == "offensive" else [1, 2, 3, 7, 8]
                ):
                    c[k] *= f
            z = []
            for t, e, p in itertools.product(
                PLAN["development"]["teams"],
                PLAN["development"]["enemies"],
                [1, 1.6, 2.2],
            ):
                z += w.collect(
                    name, f, t, e, p, team(t, conv=c), start=1120001, n=8, cfg=cfg
                )
            rows.append(dict(parameter=name, factor=f, **stat(z)))
    w.close()
    write("sensitivity", rows)


def execute(fn):
    fn()
    print(fn.__name__, "done", flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        list(
            pool.map(
                execute,
                [
                    pressure,
                    mechanism,
                    dependencies,
                    attributes,
                    screen,
                    qd,
                    sensitivity,
                ],
            )
        )
