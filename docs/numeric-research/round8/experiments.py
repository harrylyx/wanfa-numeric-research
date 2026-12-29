"""Locked paired tests. Every raw row includes the analytical seed and actual outcomes."""

import model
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
        start=2200001,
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


def builds(t, pair, form, profile=""):
    return tuple(
        kit(int(r), i, tag=pair[i], form=form, profile=profile)
        if i < 2
        else kit(int(r), i)
        for i, r in enumerate(t)
    )


# Slot, school and enemy match between panels. Within-team positions of the back two are reversed.
tests = [
    (0, 4, 0, 0, 1),
    (1, 3, 2, 0, 2),
    (2, 3, 1, 6, 1),
    (3, 2, 1, 6, 0),
    (4, 0, 0, 0, 3),
    (5, 0, 0, 2, 1),
    (6, 0, 0, 2, 0),
    (7, 3, 1, 6, 2),
    (8, 1, 3, 8, 2),
    (9, 0, 4, 3, 3),
    (10, 0, 4, 1, 0),
]
# effect wearer, main enemy, cost enemy. No scene search.
MECH = [(0, 1, 0), (2, 0, 2), (6, 2, 0), (1, 3, 1), (3, 2, 3)]


def piece(slot, key, tier):
    # Use the same rounding, tier and roll support as model.item.
    class Fixed:
        def choices(self, *args):
            return [tier]

        def uniform(self, a, b):
            return 0.95

    return item(slot + 1, slot, 30, 0, [key], rng=Fixed())


def evaluate(dev=False, variant=None):
    if dev:
        model.VAR = variant
    else:
        variant = model.VAR
    pref = "dev-" + variant + "-" if dev else ""
    grid = PLAN["development"] if dev else H
    T, E = grid["teams"], grid["enemies"]
    w = Raw(pref + "paired")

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

    def hits(d, keys, threshold):
        return any(
            d[k] != None and d[k] >= threshold and (dev or d[k + "_adj_lo"] > 0)
            for k in keys
        )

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
    loss = sum(
        abs(x["win"] - y)
        for x, y in zip(summary.values(), [0.97, 0.93, 0.75, 0.58, 0.42, 0.22])
    )
    gap = sum(summary[k]["gap"] for k in ["1.6", "2.2"])
    result = dict(
        variant=variant,
        cfg=CFG,
        loss=loss
        + 0.5 * gap
        + 0.08 * (11 - len(good))
        + 0.16 * (5 - len(benefit & cost)),
        difficulty=loss,
        gap=gap,
        attributes=sorted(good),
        gain=sorted(benefit),
        cost=sorted(cost),
        effects=sorted(benefit & cost),
    )
    save(pref + "metrics", result)
    return result


def dependencies():
    w = Raw("dependencies")
    rows = []
    pairs = []
    for t, e in itertools.product(["264", "321"], ["ward8", "rot8"]):
        a = team(t, builds(t, "DF", 4))
        base = None
        for pet, guard, rescue in [(k, True, True) for k in PETS] + [
            ("none", False, True),
            ("none", True, False),
        ]:
            z = w.collect(
                "DF", "isolate", t, e, 2.2, a, pet, guard, rescue, start=2230001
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
        H["teams"], ["ward8", "rot8"], [1.6, 2.2], ["DF", "EA"], [True, False]
    ):
        a = team(t, builds(t, pair, 4))
        z = w.collect(
            pair, "reopt", t, e, p, a, guard=guard, rescue=True, start=2231001
        )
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
                    start=2210001 + i,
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
            z = w.collect("qd", b, t, e, p, a, start=2220001, n=8)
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


def train():
    with ProcessPoolExecutor(3) as pool:
        results = list(pool.map(fit, PLAN["development"]["candidates"]))
    save("development", results)
    save("candidate", min(results, key=lambda x: x["loss"]))


def fit(v):
    return evaluate(True, v)


def verify(fn):
    fn()
    print(fn.__name__, "done", flush=True)


if __name__ == "__main__":
    import sys

    if sys.argv[1] == "dev":
        train()
    elif sys.argv[1] == "holdout":
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(verify, [evaluate, dependencies, screen, qd]))
    else:
        raise ValueError("dev or holdout")
