"""Focused tag acquisition, conditional on a fixed ordinary affix pattern.
Per-opportunity random streams shared across policies, not a currency ledger.
"""

from matrix import *
import random, statistics as st
from functools import lru_cache

N = 1024
OBS = 112
START = 4610001
PATTERN = "AVAVAV"


def chance(low):
    return 0.01 * (0.45 + 0.55 / 6) * (0.65 + 0.35 / 3) * (0.75 if low else 1)


def drop(sec, low):
    d = min(1, (sec + 3) / 45)
    return 0.62 * (0.75 if low else 1) * d * (1.25 - 0.25 * d)


def moments(p):
    # E[X] and Var[X] from the survival function of min(Geom(p),260).
    e = sum((1 - p) ** j for j in range(260))
    return e, sum((2 * j + 1) * (1 - p) ** j for j in range(260)) - e * e


def geom(u, p):
    return 1 + int(math.log1p(-u) / math.log1p(-p))


@lru_cache(None)
def uniforms(seed, n):
    r = random.Random(seed * 10 + n)
    return r.random(), tuple(r.random() for _ in range(260))


@lru_cache(None)
def draws(low, sec, n):
    p = chance(low)
    q = drop(sec, low)
    result = []
    for s in range(START, START + N):
        u, stream = uniforms(s, n)
        count = min(260, geom(u, p))
        battles = sum(geom(x, q) for x in stream[:count])
        result.append((count, battles))
    return result


def performance(tag, n):
    t = TARGETS["MKS".index(tag)]
    gear = make(PATTERN, tag if n else "", n)
    g, _ = build(gear)
    farm = fight(g, TARGETS[0])
    assert farm["win"]
    if tag == "S":
        score, r = pressure(g, t, 1)
    else:
        r = fight(g, t)
        score = r["rate"]
    return farm["ms"] / 1000, score, r["proc"]


def phase6():
    summary = []
    logs = []
    milestones = []
    for tag in "MKS":
        stages = [performance(tag, n) for n in range(5)]
        first = next(
            (
                n
                for n, (_, score, proc) in enumerate(stages)
                if score > stages[0][1] and proc
            ),
            None,
        )
        for n, (sec, value, proc) in enumerate(stages):
            milestones.append(
                dict(
                    tag=tag,
                    owned=n,
                    task_score=value,
                    task_proc=proc,
                    first_useful=first,
                    farm_s=sec,
                )
            )
        for policy, low in product(["wear", "speed"], [False, True]):
            elapsed = [0.0] * N
            mean = variance = 0.0
            for n in range(4):
                wear = (
                    n
                    if policy == "wear"
                    else min(range(n + 1), key=lambda j: stages[j][0])
                )
                sec = stages[wear][0]
                q = drop(sec, low)
                e, v = moments(chance(low))
                cycle = (sec + 3) / 3600
                mean += e * cycle / q
                variance += (e * (1 - q) + v) * (cycle / q) ** 2
                sample = draws(low, sec, n)
                for i, (hits, battles) in enumerate(sample):
                    elapsed[i] += battles * cycle
                    logs.append(
                        dict(
                            tag=tag,
                            policy=policy,
                            low=low,
                            seed=i + START,
                            owned=n + 1,
                            active_before=wear,
                            drops=hits,
                            battles=battles,
                            hours=elapsed[i],
                            censored=int(elapsed[i] > OBS),
                        )
                    )
                se = math.sqrt(variance / N)
                assert abs(st.fmean(elapsed) - mean) < 5 * se
                a = sorted(elapsed)
                summary.append(
                    dict(
                        tag=tag,
                        policy=policy,
                        low=low,
                        owned=n + 1,
                        active_before=wear,
                        sec=sec,
                        drop=q,
                        analytic_h=mean,
                        sample_h=st.fmean(a),
                        se_h=se,
                        p50=a[math.ceil(N * 0.5) - 1],
                        p90=a[math.ceil(N * 0.9) - 1],
                        censored=sum(x > OBS for x in a),
                        first_useful=first,
                    )
                )
    return dict(timing=summary, worlds=logs, milestones=milestones)
