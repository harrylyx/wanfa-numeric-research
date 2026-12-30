"""R15 数值模型：读取 design.json，计算尺度、装备预算、角色与敌人属性。

全部属性归一到塔层 S(f)：角色基础乘 r(角色等级, f)，装备乘 r(min(装备等级, 角色等级), f)。
装备生效等级不超过角色等级（等级同步），因此经验是节奏主轴，装备是有界倍率。
"""

import json
import math
from itertools import combinations_with_replacement
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ("atk", "hp", "arm", "res", "crit", "haste", "pen", "pow")
SLOTS = 6


def load(path: Path = HERE / "design.json") -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump(d: dict, width: int = 118) -> str:
    """紧凑格式：短对象写一行，长对象逐键换行。"""

    def fmt(v: object, ind: int) -> str:
        one = json.dumps(v, ensure_ascii=False)
        if not isinstance(v, dict | list) or len(one) + ind <= width:
            return one
        pad = " " * (ind + 2)
        if isinstance(v, list):
            return "[\n" + ",\n".join(pad + fmt(x, ind + 2) for x in v) + "\n" + " " * ind + "]"
        body = ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {fmt(x, ind + 2)}" for k, x in v.items())
        return "{\n" + body + "\n" + " " * ind + "}"

    return fmt(d, 0) + "\n"


def save(d: dict, path: Path = HERE / "design.json") -> None:
    Path(path).write_text(dump(d), encoding="utf-8")


def log_s(d: dict, level: float) -> float:
    s = d["scale"]
    return s["a"] * (level - 1) + s["b"] * math.log1p((level - 1) / s["k"])


def log_r(d: dict, x: float, y: float) -> float:
    """ln r(x, y) = ln S(x) − ln S(y)，按差分计算，第 1e9 层仍保持相对精度。"""
    s = d["scale"]
    return s["a"] * (x - y) + s["b"] * math.log1p((x - y) / (s["k"] + y - 1))


class Item:
    __slots__ = ("level", "points", "quality", "slot", "special")

    def __init__(self, slot: int, level: float, quality: int, points: dict, special: tuple | None = None):
        self.slot = slot
        self.level = level
        self.quality = quality
        self.points = points
        self.special = special


def item_points(d: dict, slot: int, quality: int, rolls: list, special: tuple | None = None) -> dict:
    """rolls = [(词条, τ·U)]；返回未乘尺度的预算点。通用特效把预留预算折成指定词条。"""
    g = d["gear"]
    s = g["slots"][slot]
    q = g["quality"]
    full = s["budget"] * q["mult"][quality]
    bn = full * (1 - q["reserve"][quality])
    pts = {s["main"]: g["base_share"] * bn}
    nominal = g["random_share"] * bn / q["affixes"][quality]
    for kind, roll in rolls:
        pts[kind] = pts.get(kind, 0.0) + nominal * roll
    if special is not None and special[0] == "generic":
        pts[special[1]] = pts.get(special[1], 0.0) + full * q["reserve"][quality]
    return pts


def mean_roll(d: dict) -> float:
    t = d["gear"]["tier"]
    return sum(v * p for v, p in zip(t["value"], t["prob"], strict=True)) * (1 + t["jitter"]) / 2


def baseline_items(d: dict, school: str, level: float, quality: int | None = None, specials: list | None = None) -> list:
    """期望值装备：每槽同品质，随机词条取本派偏好、期望档位。"""
    q = d["gear"]["baseline_quality"] if quality is None else quality
    n = d["gear"]["quality"]["affixes"][q]
    roll = mean_roll(d)
    rolls = [(k, roll) for k in d["gear"]["preferred"][school][:n]]
    out = []
    for slot in range(SLOTS):
        sp = specials[slot] if specials else None
        out.append(Item(slot, level, q, item_points(d, slot, q, rolls, sp), sp))
    return out


def params(d: dict, school: str, items: list) -> dict:
    """流派参数展开成引擎读取的平坦字典，再按加法叠加本派机制与套装。"""
    sc = d["schools"][school]
    c = d["combat"]
    m = {"basic": sc["basic"], "cost": 99, "shield_mult": 0.0, "heal_mult": 0.0, "tick_mult": 0.0, "taken": 0.0,
         "crit_damage": c["crit_damage"], "overflow": c["overflow_shield"], "thorns": 0.0}
    k = sc.get("skill", {})
    m["cost"] = k.get("cost", 99)
    if school == "body":
        m.update(thorns=sc["thorns"], shield=k["shield"], taunt_ms=k["taunt_ms"])
    elif school == "sword":
        f = sc["follow"]
        m.update(follow_count=f["count"], follow_coef=f["coef"], follow_crit=0, vuln=f["vuln"], vuln_ms=f["vuln_ms"],
                 skill_coef=k["coef"], skill_crit=k["crit"])
    elif school == "thunder":
        m.update(shock_cap=sc["shock"]["cap"], shock_ms=sc["shock"]["ms"], targets=k["targets"], skill_coef=k["coef"],
                 per_shock=k["per_shock"], per_poison=k["per_poison"], consume=k["consume"])
    elif school == "poison":
        o = sc["dot"]
        m.update(tick=o["tick"], dot_ms=o["ms"], dot_cap=o["cap"], antiheal=o["antiheal"], stacks=k["stacks"])
    elif school == "summon":
        m.update(summon_cap=k["cap"], summon_ms=k["ms"], every_ms=k["every_ms"], summon_coef=k["coef"])
    elif school == "healer":
        m.update(heal=sc["heal"], group_coef=k["coef"], below=k["below"], count=k["count"])
    elif school == "formation":
        m.update(buff_damage=k["damage"], buff_vuln=k["vuln"], buff_ms=k["ms"])
    mods = []
    sets: dict[str, set] = {}
    for it in items:
        sp = it.special
        if sp is None:
            continue
        if sp[0] == "mech" and sp[1] == school:
            mods.append(d["mechanisms"][school]["mods"])
        elif sp[0] == "set":
            sets.setdefault(sp[1], set()).add(it.slot)
    for sid, slots in sets.items():
        if len(slots) >= 2:
            mods.append(d["sets"][sid]["two"])
        if len(slots) >= 4:
            mods.append(d["sets"][sid]["four"])
    for mod in mods:
        for key, v in mod.items():
            m[key] = m.get(key, 0) + v
    return m


def member(d: dict, school: str, level: float, items: list, floor: float, x: float = 1.0, stars: int = 0,
           enh: tuple = (0,) * SLOTS) -> dict:
    """角色在塔层 floor 的归一属性；x 为全部可成长属性的额外倍率（L50 拟合用）。"""
    sc = d["schools"][school]
    st = d["stats"]
    c = d["combat"]
    rc = x * math.exp(log_r(d, level, floor)) * (1 + d["stars"]["class_per_star"] * stars)
    pts = dict.fromkeys(KINDS, 0.0)
    a = d["gear"]["enhance"]
    for it in items:
        ri = x * math.exp(log_r(d, min(it.level, level), floor)) * (1 + a * enh[it.slot])
        for k, p in it.points.items():
            pts[k] += p * ri
    v = {k: st["per_point"][k] * pts[k] / st["price"][k] for k in KINDS}
    kk = c["rating_k"]

    def sat(r: float, cap: float) -> float:
        return cap * r / (kk + r)

    m = params(d, school, items)
    haste = sat(v["haste"], c["caps"]["haste"])
    return {
        "school": school, "type": sc["type"], "m": m,
        "hp": sc["hp"] * rc + v["hp"], "atk": (sc["atk"] * rc + v["atk"]) * sc["power"],
        "arm": sc["arm"] * rc + v["arm"], "res": sc["res"] * rc + v["res"],
        "crit": c["crit_base"] + sat(v["crit"], c["crit_cap"] - c["crit_base"]),
        "cdmg": min(m["crit_damage"], 1.5),
        "pen": sat(v["pen"], c["caps"]["pen"]), "pow": sat(v["pow"], c["caps"]["pow"]),
        "period": max(c["min_period_ms"], round(sc["period"] / (1 + haste))),
    }


def baseline_team(d: dict, team: list, x: float = 1.0, quality: int | None = None) -> list:
    """同级期望值装备的队伍属性（L50 拟合的标准装备）。"""
    return [member(d, s, 100, baseline_items(d, s, 100, quality), 100, x) for s in team]


def foes(d: dict, family: str) -> list:
    e = d["enemies"]
    b = e["base"]
    fam = e["families"][family]
    c = fam["scale"]
    out = []
    for u in fam["units"]:
        out.append({
            "hp": b["hp"] * c * u.get("hp", 1), "atk": b["atk"] * c * u.get("atk", 1),
            "arm": b["arm"] * u.get("arm", 1), "res": b["res"] * u.get("res", 1),
            "period": b["period"], "type": u.get("type", "phys"),
            "heal": u.get("heal", 0), "heal_below": u.get("heal_below", 0),
            "burst_every": u.get("burst_every", 0), "burst": u.get("burst", 0),
            "aoe_every": u.get("aoe_every", 0), "aoe": u.get("aoe", 0),
            "enrage_ms": u.get("enrage_ms", 0), "enrage": u.get("enrage", 1),
        })
    return out


def pet(d: dict, kind: str | None, stars: int = 0) -> dict | None:
    if kind is None:
        return None
    scale = 1 + d["stars"]["pet_per_star"] * stars
    return {"kind": kind, **d["pets"][kind], "scale": scale, "power": d["combat"]["pet_power"] * scale}


def family_at(d: dict, floor: int) -> str:
    e = d["enemies"]
    n = e["boss_every"]
    if floor % n == 0:
        return "boss"
    i = floor - 1 - (floor - 1) // n
    return e["cycle"][i % len(e["cycle"])]


def family_weights(d: dict) -> dict:
    e = d["enemies"]
    n = e["boss_every"]
    w = {f: (n - 1) / n / len(e["cycle"]) for f in e["cycle"]}
    w["boss"] = 1 / n
    return w


def teams(d: dict) -> list:
    """84 种多重集队伍，按 design.order 规范站位（前→后）。"""
    return [list(t) for t in combinations_with_replacement(d["order"], 3)]
