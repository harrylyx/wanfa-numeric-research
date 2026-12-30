"""R15 校准：按 PLAN §5 的顺序逐层求根，每轮写入 raw/calibration_log.csv。

用法：python calibrate.py <阶段> <轮数>。阶段直接改写 design.json 中归它管的参数；
最后一轮只评估不更新，因此日志末行的哈希就是写回文件的版本。
"""

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import fit
import model

HERE = Path(__file__).resolve().parent
LOG = HERE / "raw" / "calibration_log.csv"
Z85, Z98 = math.log(0.85 / 0.15), math.log(0.98 / 0.02)
Z_BOUNDARY = [Z85 * (i + 0.5) / 5 for i in range(5)]
Z_FARM = [Z85 + (Z98 - Z85) * (i + 0.5) / 5 for i in range(5)]
E1_TARGET = 30.0


def digest(d: dict) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]


def record(stage: str, it: int, d: dict, metrics: dict, loss: float) -> None:
    new = not LOG.exists()
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["stage", "iteration", "design_sha", "loss", "metrics"])
        w.writerow([stage, it, digest(d), f"{loss:.6g}", json.dumps(metrics, ensure_ascii=False, sort_keys=True)])


def wmedian(pairs: list) -> float:
    pairs.sort()
    half = sum(w for _, w in pairs) / 2
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= half:
            return v
    return pairs[-1][0]


def out_of_band(v: float, band: list) -> float:
    lo, hi = band
    if lo is not None and v < lo:
        return lo - v
    if hi is not None and v > hi:
        return v - hi
    return 0.0


def ref_jobs(d: dict, stream: str, n_grid: int, probe: list, n_probe: int) -> list:
    spec = fit.spec_of(d, d["reference"]["team"])
    pet = model.pet(d, d["reference"]["pet"])
    return [{"id": "ref", "key": "ref", "family": fam, "spec": spec, "pet": pet, "stream": stream, "n_grid": n_grid,
             "probe": probe, "n_probe": n_probe} for fam in d["enemies"]["families"]]


def encounter(d: dict, res: list) -> dict:
    """E1–E5：探针点在边界带 / 刷宝带内按层数均匀分布，按敌族频率加权。"""
    w = model.family_weights(d)
    nb = len(Z_BOUNDARY)
    bound, farm = [], []
    to = n = 0.0
    m: dict = {"L50": {}, "s": {}}
    for r in res:
        fam = r["family"]
        m["L50"][fam] = round(r["L50"], 3)
        m["s"][fam] = round(r["s"], 3)
        for i, p in enumerate(r["probes"]):
            wt = w[fam] / (nb * p["n"])
            (bound if i < nb else farm).extend((t / 1000, wt) for t in p["times"])
            if i >= nb:
                to += wt * p["to"]
                n += wt * p["n"]
    s_mean = sum(w[f] * s for f, s in m["s"].items())
    m.update(E1=round(wmedian(bound), 2), E2=round(wmedian(farm), 2), E3=round(Z85 * s_mean, 3),
             E4=round((Z98 - Z85) * s_mean, 3), E5=round(to / n, 4),
             E3_range=[round(Z85 * min(m["s"].values()), 3), round(Z85 * max(m["s"].values()), 3)],
             E4_range=[round((Z98 - Z85) * min(m["s"].values()), 3), round((Z98 - Z85) * max(m["s"].values()), 3)],
             M=round(sum(w[f] * x for f, x in m["L50"].items()), 3))
    return m


def stage_e(d: dict, rounds: int) -> None:
    """敌族时间常数：族倍率使参考队 L50 = 0；生命 ×τ、攻击 ÷τ 使边界耗时 E1 → 30 s。"""
    e = d["enemies"]
    for it in range(rounds):
        res = fit.evaluate(d, ref_jobs(d, "r15-dev:E", 400, Z_BOUNDARY + Z_FARM, 200))
        m = encounter(d, res)
        loss = sum(x * x for x in m["L50"].values()) + math.log(m["E1"] / E1_TARGET) ** 2
        record("E", it, d, m, loss)
        print(it, f"loss={loss:.4f}", json.dumps(m, ensure_ascii=False))
        if it == rounds - 1:
            break
        tau = E1_TARGET / m["E1"]
        e["base"]["hp"] = round(e["base"]["hp"] * tau, 1)
        e["base"]["atk"] = round(e["base"]["atk"] / tau, 3)
        for r in res:
            f = e["families"][r["family"]]
            f["scale"] = round(f["scale"] * math.exp(-0.03 * r["L50"]), 4)
    model.save(d)


def key(team: list) -> str:
    return "-".join(team)


def league(d: dict, stream: str, pet: str | None, teams: list | None = None, n_grid: int = 96,
           centers: dict | None = None) -> dict:
    """{队伍键: {敌族: L50}}；centers 给出上一轮 L50 时跳过二分。"""
    pt = model.pet(d, pet)
    jobs = []
    for team in teams or model.teams(d):
        spec = fit.spec_of(d, team)
        k = key(team)
        for fam in d["enemies"]["families"]:
            j = {"id": k, "key": k, "family": fam, "spec": spec, "pet": pt, "stream": stream, "n_grid": n_grid}
            if centers:
                j["center"] = round(centers[k][fam] * 4) / 4
            jobs.append(j)
    out: dict = {}
    for r in fit.evaluate(d, jobs):
        out.setdefault(r["id"], {})[r["family"]] = r["L50"]
    return out


def balance(d: dict, table: dict) -> dict:
    """B1–B6（越小越强）。"""
    w = model.family_weights(d)
    fams = list(w)
    m = {k: sum(w[f] * v[f] for f in fams) for k, v in table.items()}
    best = min(m.values())
    best_f = {f: min(v[f] for v in table.values()) for f in fams}
    top5 = {f: sorted(table, key=lambda k: table[k][f])[:5] for f in fams}
    schools = d["order"]
    b1 = {s: min(x for k, x in m.items() if s in k.split("-")) - best for s in schools}
    b2 = {s: sum(1 for f in fams if any(s in k.split("-") for k in top5[f])) for s in schools}
    b3 = [k for k, v in table.items() if all(v[f] - best_f[f] <= 1 for f in fams)]
    b4 = min(x for k, x in m.items() if "body" not in k and "healer" not in k) - best
    b5 = min(m[key([s] * 3)] for s in schools) - best
    top10 = sorted(m, key=m.get)[:10]
    b6 = len({s for k in top10 for s in k.split("-")})
    return {"B1": {s: round(v, 2) for s, v in b1.items()}, "B2": b2, "B3": b3, "B4": round(b4, 2), "B5": round(b5, 2),
            "B6": b6, "top10": [(k, round(m[k], 2)) for k in top10],
            "best_f": {f: (min(table, key=lambda k, f=f: table[k][f]), round(best_f[f], 2)) for f in fams}}


def bands(margin: float) -> dict:
    """targets.json 的容差带，两端各向内收 margin（只作校准用，验收仍按原带）。"""
    out = {}
    for x in json.loads((HERE / "targets.json").read_text(encoding="utf-8"))["targets"]:
        lo, hi = x["band"] if not isinstance(x["band"][0], list) else (None, None)
        out[x["id"]] = [None if lo is None or lo == 0 else lo + margin, None if hi is None else hi - margin]
    return out


def balance_loss(b: dict, margin: float = 0.0) -> float:
    t = bands(margin)
    loss = sum(out_of_band(v, t["B1"]) ** 2 for v in b["B1"].values())
    loss += sum(out_of_band(v, [1, None]) ** 2 for v in b["B2"].values())
    loss += 10 * len(b["B3"]) + out_of_band(b["B4"], t["B4"]) ** 2 + out_of_band(b["B5"], t["B5"]) ** 2
    return loss + out_of_band(b["B6"], [5, None]) ** 2


def get(d: dict, path: tuple) -> float:
    for k in path[:-1]:
        d = d[k]
    return d[path[-1]]


def put(d: dict, path: tuple, v: float) -> None:
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = v


def descend(d: dict, stage: str, knobs: list, measure, loss_of, rounds: int, step: float = 0.15) -> None:
    """逐个参数尝试 ×(1±δ)，接受使损失下降者；两侧都不降则 δ 减半（下限 2%）。"""
    state = measure(d, None)
    loss = loss_of(state)
    record(stage, 0, d, {"loss": loss, "knobs": {"/".join(k): get(d, k) for k in knobs}, **state["metrics"]}, loss)
    print("start", round(loss, 4), json.dumps(state["metrics"], ensure_ascii=False)[:600], flush=True)
    delta = dict.fromkeys(knobs, step)
    it = 0
    for _ in range(rounds):
        if loss == 0:
            break
        for k in knobs:
            base = get(d, k)
            best = None
            for f in (1 + delta[k], 1 - delta[k]):
                trial = json.loads(json.dumps(d))
                put(trial, k, round(base * f, 4))
                st = measure(trial, state)
                lt = loss_of(st)
                if lt < loss - 1e-9 and (best is None or lt < best[0]):
                    best = (lt, trial, st)
            if best is None:
                delta[k] = max(delta[k] / 2, 0.02)
                continue
            loss, trial, state = best
            d.clear()
            d.update(trial)
            it += 1
            record(stage, it, d, {"loss": loss, "knobs": {"/".join(k): get(d, k) for k in knobs}, **state["metrics"]},
                   loss)
            print(it, "/".join(k), get(d, k), round(loss, 4), json.dumps(state["metrics"], ensure_ascii=False)[:400],
                  flush=True)
            model.save(d)
            if loss == 0:
                break
    model.save(d)


def measure_b(d: dict, prev: dict | None) -> dict:
    table = league(d, "r15-dev:B", d["reference"]["pet"], centers=prev["table"] if prev else None)
    b = balance(d, table)
    return {"table": table, "metrics": b}


def stage_b(d: dict, rounds: int) -> None:
    knobs = [("schools", s, "power") for s in d["order"]] + [("schools", "healer", "heal")]
    descend(d, "B", knobs, measure_b, lambda st: balance_loss(st["metrics"], 0.5), rounds)


def pet_metrics(d: dict, tables: dict) -> dict:
    """B7：前 20 队（按默认灵宠的 M）中每只灵宠最佳或差 ≤0.5 层的队数；B8：参考队最佳灵宠相对无灵宠的提升。"""
    w = model.family_weights(d)
    m = {p: {k: sum(w[f] * v[f] for f in w) for k, v in t.items()} for p, t in tables.items()}
    pets = list(d["pets"])
    ref = key(d["reference"]["team"])
    top = [k for k in sorted(m[d["reference"]["pet"]], key=m[d["reference"]["pet"]].get) if k in m[pets[0]]][:20]
    gaps = {p: sorted(m[p][k] - min(m[q][k] for q in pets) for k in top) for p in pets}
    b7 = {p: sum(1 for g in gaps[p] if g <= 0.5) for p in pets}
    b8 = m["none"][ref] - min(m[p][ref] for p in pets)
    return {"B7": b7, "B8": round(b8, 2), "gap3": {p: round(g[2], 3) for p, g in gaps.items()},
            "ref": {p: round(m[p][ref], 2) for p in [*pets, "none"]}}


def measure_p(d: dict, prev: dict | None) -> dict:
    top = prev["top"] if prev else None
    if top is None:
        t = league(d, "r15-dev:B", d["reference"]["pet"])
        w = model.family_weights(d)
        top = sorted(t, key=lambda k: sum(w[f] * t[k][f] for f in w))[:20]
    ref = key(d["reference"]["team"])
    teams = [k.split("-") for k in top] + ([d["reference"]["team"]] if ref not in top else [])
    tables = {p: league(d, "r15-dev:P", p, teams, centers=prev["tables"][p] if prev else None) for p in d["pets"]}
    tables["none"] = league(d, "r15-dev:P", None, [d["reference"]["team"]],
                            centers=prev["tables"]["none"] if prev else None)
    return {"top": top, "tables": tables, "metrics": pet_metrics(d, tables)}


def pet_loss(m: dict, margin: float) -> float:
    """B7 的连续代理：每只灵宠第 3 近的队伍差距 ≤0.5−margin/2（计数指标分段常数，坐标下降无法推进）。"""
    t = bands(margin)
    return sum(max(0.0, g - 0.5 + margin / 2) ** 2 for g in m["gap3"].values()) + out_of_band(m["B8"], t["B8"]) ** 2


def stage_p(d: dict, rounds: int) -> None:
    knobs = [("pets", "wood", "heal"), ("pets", "bird", "coef"), ("pets", "bird", "per_shock"), ("pets", "fox", "coef"),
             ("pets", "fox", "vuln"), ("pets", "crow", "per_stack"), ("pets", "turtle", "shield"), ("combat", "pet_power")]
    descend(d, "P", knobs, measure_p, lambda st: pet_loss(st["metrics"], 0.5), rounds, step=0.3)


def best_with(d: dict, table: dict) -> dict:
    """每派的代表队：含该派、M 最小的队伍（该派取队中第一个位置）。"""
    w = model.family_weights(d)
    m = {k: sum(w[f] * v[f] for f in w) for k, v in table.items()}
    return {s: min((k for k in m if s in k.split("-")), key=m.get).split("-") for s in d["order"]}


def variants(d: dict, stream: str, reps: dict, make, names: list, n_grid: int, centers: dict) -> dict:
    """对每派代表队的该派成员施加变体，返回 {派: {变体: M}}。种子与变体无关（共同随机数）。"""
    w = model.family_weights(d)
    pet = model.pet(d, d["reference"]["pet"])
    jobs = []
    for s, team in reps.items():
        k = key(team)
        i = team.index(s)
        for name in names:
            spec = fit.spec_of(d, team)
            spec[i] = make(d, s, name, spec[i])
            for fam in w:
                jobs.append({"id": f"{s}|{name}", "key": k, "family": fam, "spec": spec, "pet": pet, "stream": stream,
                             "n_grid": n_grid, "center": round(centers[k][fam] * 4) / 4})
    out: dict = {}
    for r in fit.evaluate(d, jobs):
        s, name = r["id"].split("|")
        out.setdefault(s, {}).setdefault(name, 0.0)
        out[s][name] += w[r["family"]] * r["L50"]
    return out


DELTA = 6.0


def add_affix(d: dict, s: str, name: str, member: dict) -> dict:
    if name == "base":
        return member
    return {"school": s, "items": [*member["items"], model.Item(0, 100, 0, {name: DELTA})]}


def affix_values(d: dict, table: dict, n_grid: int = 400) -> dict:
    """边际价值 mv[派][词条] = (M_base − M_+δ)/δ，单位：层/预算点。"""
    reps = best_with(d, table)
    res = variants(d, "r15-dev:G", reps, add_affix, ["base", *model.KINDS], n_grid, table)
    return {s: {k: (v["base"] - v[k]) / DELTA for k in model.KINDS} for s, v in res.items()}


def gear_metrics(mv: dict) -> dict:
    ratio = {s: {k: v / max(row.values()) for k, v in row.items()} for s, row in mv.items()}
    kinds = list(next(iter(mv.values())))
    g1 = {k: sum(1 for s in ratio if ratio[s][k] >= 0.8) for k in kinds}
    g2 = [k for k in kinds if all(ratio[s][k] >= 0.9 for s in ratio)]
    return {"G1": g1, "G2": g2, "best_ratio": {k: round(max(ratio[s][k] for s in ratio), 3) for k in kinds},
            "mv": {s: {k: round(v, 4) for k, v in row.items()} for s, row in mv.items()}}


if __name__ == "__main__":
    STAGES = {"e": stage_e, "b": stage_b, "p": stage_p}
    STAGES[sys.argv[1]](model.load(), int(sys.argv[2]))
