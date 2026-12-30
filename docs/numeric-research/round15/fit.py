"""R15 拟合：L50（logistic 极大似然）、队伍强度 M、并行评估。

L 为相对层数（全部可成长属性 ×exp(0.03 L)），L50 为胜率 50% 所需的 L，越小越强。
种子键不含方案名：同一网格点的两种方案共享随机数（共同随机数配对）。
"""

import math
import os
from multiprocessing import Pool

import combat
import model

UNIT = 0.03
OFFSETS = (-4.0, -2.5, -1.25, 0.0, 1.25, 2.5, 4.0)
D: dict = {}
C: combat.Const


def log_sigmoid(z: float) -> float:
    return -math.log1p(math.exp(-z)) if z > 0 else z - math.log1p(math.exp(z))


def logistic(points: list, center: float) -> tuple[float, float]:
    """阻尼牛顿法拟合 P = σ((L − L50)/s)；斜率加 1e-3 的岭以处理完全分离。"""
    lam = 1e-3
    pts = [(x - center, w, n) for x, w, n in points]

    def objective(b0: float, b1: float) -> float:
        return sum(w * log_sigmoid(b0 + b1 * x) + (n - w) * log_sigmoid(-b0 - b1 * x) for x, w, n in pts) - lam * b1 * b1 / 2

    b0, b1 = 0.0, 1 / 1.5
    f = objective(b0, b1)
    for _ in range(100):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, w, n in pts:
            p = math.exp(log_sigmoid(b0 + b1 * x))
            r = w - n * p
            v = n * p * (1 - p)
            g0 += r
            g1 += r * x
            h00 += v
            h01 += v * x
            h11 += v * x * x
        g1 -= lam * b1
        h00 += 1e-12
        h11 += lam
        det = h00 * h11 - h01 * h01
        d0 = (h11 * g0 - h01 * g1) / det
        d1 = (h00 * g1 - h01 * g0) / det
        step = 1.0
        while True:
            nf = objective(b0 + step * d0, b1 + step * d1)
            if nf >= f or step < 1e-9:
                break
            step /= 2
        b0 += step * d0
        b1 += step * d1
        if nf - f < 1e-11:
            break
        f = nf
    return center - b0 / b1, 1 / b1


def stats_at(spec: list, x: float) -> list:
    return [model.member(D, m["school"], 100, m["items"], 100, x, m.get("stars", 0), m.get("enh", (0,) * 6)) for m in spec]


def run_point(spec: list, foes: list, pet: dict | None, seed: str, level: float, n: int) -> dict:
    team = stats_at(spec, math.exp(UNIT * level))
    wins = timeouts = 0
    times = []
    for i in range(n):
        r, t = combat.simulate(C, team, foes, pet, f"{seed}:{level:.4f}:{i}")
        if r == 1:
            wins += 1
            times.append(t)
        elif r == -1:
            timeouts += 1
    times.sort()
    return {"L": level, "w": wins, "n": n, "to": timeouts, "times": times}


def task(job: dict) -> dict:
    """单个 (队伍方案, 敌族, 灵宠) 的 L50：先二分定位，再在固定网格上拟合。"""
    foes = model.foes(D, job["family"])
    pet = job["pet"]
    seed = f"{job['stream']}:{job['key']}:{job['family']}"
    center = job.get("center")
    if center is None:
        lo, hi = -60.0, 60.0
        for _ in range(9):
            mid = (lo + hi) / 2
            pt = run_point(job["spec"], foes, pet, seed + ":b", mid, job.get("n_bisect", 32))
            if pt["w"] * 2 >= pt["n"]:
                hi = mid
            else:
                lo = mid
        center = round((lo + hi) / 2 * 4) / 4
    pts = [run_point(job["spec"], foes, pet, seed, center + o, job.get("n_grid", 96)) for o in job.get("offsets", OFFSETS)]
    l50, s = logistic([(p["L"], p["w"], p["n"]) for p in pts], center)
    probes = [run_point(job["spec"], foes, pet, seed + ":p", l50 + s * z, job["n_probe"]) for z in job.get("probe", ())]
    if not job.get("keep_times"):
        for p in pts:
            del p["times"]
    return {"id": job["id"], "family": job["family"], "L50": l50, "s": s, "center": center, "points": pts,
            "probes": probes}


def init(d: dict) -> None:
    global C
    D.clear()
    D.update(d)
    C = combat.Const(d)


def evaluate(d: dict, jobs: list, procs: int | None = None) -> list:
    procs = procs or os.cpu_count()
    with Pool(procs, initializer=init, initargs=(d,)) as pool:
        return pool.map(task, jobs, chunksize=1)


def spec_of(d: dict, team: list, quality: int | None = None, specials: dict | None = None) -> list:
    """标准装备（同级、期望档位、本派偏好词条）的队伍方案；specials[位置] 为该成员 6 槽特效。"""
    out = []
    for i, s in enumerate(team):
        sp = specials.get(i) if specials else None
        out.append({"school": s, "items": model.baseline_items(d, s, 100, quality, sp)})
    return out


def strength(results: list, weights: dict) -> dict:
    """M(team) = Σ w_族 × L50(team, 族)。results 中 id 为队伍键。"""
    m: dict = {}
    for r in results:
        m[r["id"]] = m.get(r["id"], 0.0) + weights[r["family"]] * r["L50"]
    return m
