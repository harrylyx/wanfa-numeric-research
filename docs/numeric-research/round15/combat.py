"""R15 战斗引擎：整数毫秒、事件驱动、规格内随机（先手相位、伤害 ±8%、暴击）。

属性已由 model.member / model.foes 归一到塔层 S(f)，层数不进入本模块。
同一毫秒内按行动者列表次序结算（队伍 → 敌人 → DoT → 宠物 → 灵体），给定种子完全可复现。
"""

import random
from operator import attrgetter

INF = 1 << 62
PHYS, MAGIC = 0, 1
PLAYER, FOE, TICK, PET, SPIRIT = range(5)
BODY, SWORD, THUNDER, POISON, SUMMON, HEALER, FORMATION = range(7)
CODE = {"body": BODY, "sword": SWORD, "thunder": THUNDER, "poison": POISON, "summon": SUMMON, "healer": HEALER,
        "formation": FORMATION}
TYPE = {"phys": PHYS, "magic": MAGIC}
NEXT = attrgetter("next")
HP = attrgetter("hp")


class Const:
    """design.combat 的属性化副本，避免热循环中的字典查找。"""

    def __init__(self, d: dict):
        c = d["combat"]
        self.limit = c["limit_ms"]
        self.noise = c["noise"]
        self.k = c["armor_k"]
        self.dp = c["dmax"]["phys"]
        self.dm = c["dmax"]["magic"]
        self.mcap = c["multiplier_cap"]
        self.ecap = c["energy_cap"]
        self.scap = c["shield_cap"]
        self.aggro = c["aggro"]
        self.taunt = c["taunt"]
        self.dot = c["dot_tick_ms"]
        self.pet_period = c["pet_period_ms"]
        self.rage_t = c["soft_enrage"]["start_ms"]
        self.rage = c["soft_enrage"]["per_s"] / 1000


class Unit:
    __slots__ = ("acts", "alive", "arm", "atk", "b", "cdmg", "code", "crit", "dot", "dtype", "energy", "hp", "kind",
                 "m", "mhp", "next", "pen", "period", "pos", "pow", "res", "shield", "shock", "shock_t", "spirits",
                 "stacks", "taunt", "vf", "vs", "vx")


class Tick:
    __slots__ = ("e", "kind", "next")

    def __init__(self, e: Unit):
        self.kind = TICK
        self.e = e
        self.next = INF


class Spirit:
    __slots__ = ("kind", "next", "owner", "until", "value")

    def __init__(self, owner: Unit, first: int, until: int, value: float):
        self.kind = SPIRIT
        self.owner = owner
        self.next = first
        self.until = until
        self.value = value


class Pet:
    __slots__ = ("atk", "cfg", "kind", "next")

    def __init__(self, cfg: dict, atk: float, first: int):
        self.kind = PET
        self.cfg = cfg
        self.atk = atk
        self.next = first


class Fight:
    def __init__(self, c: Const, team: list, foes: list, pet: dict | None, rng: random.Random):
        self.c = c
        self.rng = rng
        self.t = 0
        rnd = rng.random
        self.team = []
        for i, s in enumerate(team):
            u = Unit()
            u.kind, u.pos, u.code, u.m = PLAYER, i, CODE[s["school"]], s["m"]
            u.hp = u.mhp = s["hp"]
            u.atk, u.arm, u.res = s["atk"], s["arm"], s["res"]
            u.crit, u.cdmg, u.pen, u.pow = s["crit"], s["cdmg"], s["pen"], s["pow"]
            u.period, u.dtype = s["period"], TYPE[s["type"]]
            u.energy, u.shield, u.taunt, u.alive, u.spirits = 0, 0.0, -1, True, 0
            u.next = 1 + int(rnd() * u.period)
            self.team.append(u)
        self.foes = []
        for f in foes:
            u = Unit()
            u.kind, u.b = FOE, f
            u.hp = u.mhp = f["hp"]
            u.atk, u.arm, u.res, u.period, u.dtype = f["atk"], f["arm"], f["res"], f["period"], TYPE[f["type"]]
            u.acts, u.alive, u.shock, u.shock_t, u.stacks = 0, True, 0, -1, []
            u.vs = u.vf = u.vx = -1
            u.next = 1 + int(rnd() * u.period)
            u.dot = Tick(u)
            self.foes.append(u)
        self.actors: list = [*self.team, *self.foes, *(u.dot for u in self.foes)]
        if pet is not None:
            mean_atk = sum(u.atk for u in self.team) / len(self.team)
            self.actors.append(Pet(pet, pet["power"] * mean_atk, 1 + int(rnd() * c.pet_period)))
        self.alive_t = len(self.team)
        self.alive_f = len(self.foes)
        self.buff_t, self.buff_v = -1, 0.0
        self.v_sword, self.v_form = 0.0, 0.0
        self.v_fox = pet["vuln"] if pet is not None and pet["kind"] == "fox" else 0.0
        self.shock_cap = max([3] + [u.m["shock_cap"] for u in self.team if u.code == THUNDER])
        self.antiheal = max([0.0] + [u.m["antiheal"] for u in self.team if u.code == POISON])

    def run(self) -> tuple[int, int]:
        """返回 (结果, 毫秒)：1 胜、0 全灭、−1 超时。"""
        actors = self.actors
        limit = self.c.limit
        while True:
            a = min(actors, key=NEXT)
            t = a.next
            if t > limit:
                return -1, limit
            self.t = t
            k = a.kind
            if k == PLAYER:
                self.player(a)
            elif k == FOE:
                self.foe(a)
            elif k == TICK:
                self.tick(a)
            elif k == SPIRIT:
                self.spirit(a)
            else:
                self.pet(a)
            if not self.alive_f:
                return 1, t
            if not self.alive_t:
                return 0, t

    # ---- 伤害与治疗 ----
    def mult(self, e: Unit) -> float:
        t = self.t
        v = 1.0
        if t < e.vs:
            v += self.v_sword
        if t < e.vf:
            v += self.v_form
        if t < e.vx:
            v += self.v_fox
        if t < self.buff_t:
            v *= 1 + self.buff_v
        return v if v < self.c.mcap else self.c.mcap

    def kill(self, e: Unit) -> None:
        e.alive = False
        e.next = INF
        e.dot.next = INF
        self.alive_f -= 1

    def harm(self, e: Unit, d: float, dtype: int, pen: float) -> None:
        c = self.c
        r = (e.arm if dtype == PHYS else e.res) * (1 - pen)
        m = r / (c.k + r)
        cap = c.dp if dtype == PHYS else c.dm
        if m > cap:
            m = cap
        e.hp -= d * self.mult(e) * (1 - m)
        if e.hp <= 0 and e.alive:
            self.kill(e)

    def strike(self, base: float, e: Unit, dtype: int, pen: float, crit: float, cdmg: float) -> bool:
        rnd = self.rng.random
        d = base * (1 + self.c.noise * (2 * rnd() - 1))
        hit = crit > 0 and rnd() < crit
        if hit:
            d *= 1 + cdmg
        self.harm(e, d, dtype, pen)
        return hit

    def hurt(self, p: Unit, base: float, dtype: int, src: Unit) -> None:
        c = self.c
        d = base * (1 + c.noise * (2 * self.rng.random() - 1))
        r = p.arm if dtype == PHYS else p.res
        m = r / (c.k + r)
        cap = c.dp if dtype == PHYS else c.dm
        if m > cap:
            m = cap
        d *= (1 - m) * (1 + p.m["taken"])
        s = p.shield
        if s > 0:
            if s >= d:
                p.shield = s - d
                d = 0.0
            else:
                p.shield = 0.0
                d -= s
        p.hp -= d
        if p.hp <= 0 and p.alive:
            p.alive = False
            p.next = INF
            self.alive_t -= 1
        th = p.m["thorns"]
        if th > 0 and src.alive:
            self.harm(src, p.atk * th, PHYS, p.pen)

    def add_shield(self, p: Unit, a: float) -> None:
        cap = self.c.scap * p.mhp
        s = p.shield + a
        p.shield = s if s < cap else cap

    def heal(self, p: Unit, a: float, over: float) -> None:
        miss = p.mhp - p.hp
        if a <= miss:
            p.hp += a
            return
        p.hp = p.mhp
        if over > 0:
            self.add_shield(p, (a - miss) * over)

    def shock(self, e: Unit, ms: int) -> None:
        n = (e.shock if self.t < e.shock_t else 0) + 1
        e.shock = n if n < self.shock_cap else self.shock_cap
        e.shock_t = self.t + ms

    def stack(self, e: Unit, p: Unit) -> None:
        m = p.m
        c = self.c
        r = e.res * (1 - p.pen)
        mit = r / (c.k + r)
        if mit > c.dm:
            mit = c.dm
        v = p.atk * m["tick"] * (1 + p.pow) * (1 + m["tick_mult"]) * (1 - mit)
        st = e.stacks
        if len(st) >= m["dot_cap"]:
            del st[0]
        st.append((self.t + m["dot_ms"], v))
        if e.dot.next == INF:
            e.dot.next = self.t + c.dot

    # ---- 选择目标 ----
    def target(self) -> Unit | None:
        for e in self.foes:
            if e.alive:
                return e
        return None

    def weakest(self) -> tuple[Unit, float]:
        best, bf = self.team[0], 2.0
        for p in self.team:
            if p.alive:
                f = p.hp / p.mhp
                if f < bf:
                    best, bf = p, f
        return best, bf

    def aggro(self) -> Unit:
        c = self.c
        t = self.t
        ws = []
        w = 0.0
        for p in self.team:
            if p.alive:
                x = c.aggro[p.pos] * (c.taunt if t < p.taunt else 1.0)
                w += x
                ws.append((x, p))
        r = self.rng.random() * w
        for x, p in ws:
            r -= x
            if r < 0:
                return p
        return ws[-1][1]

    # ---- 行动 ----
    def player(self, p: Unit) -> None:
        m = p.m
        t = self.t
        e = self.target()
        p.energy = min(p.energy + 1, self.c.ecap)
        ready = p.energy >= m["cost"]
        code = p.code
        if code == BODY:
            if ready:
                p.energy -= m["cost"]
                self.add_shield(p, m["shield"] * p.mhp * (1 + p.pow) * (1 + m["shield_mult"]))
                p.taunt = t + m["taunt_ms"]
            else:
                self.strike(p.atk * m["basic"], e, PHYS, p.pen, p.crit, p.cdmg)
        elif code == SWORD:
            if ready:
                p.energy -= m["cost"]
                coef, bonus = m["skill_coef"], m["skill_crit"]
            else:
                coef, bonus = m["basic"], 0.0
            if self.strike(p.atk * coef, e, PHYS, p.pen, p.crit + bonus, p.cdmg):
                if e.alive:
                    e.vs = t + m["vuln_ms"]
                self.v_sword = m["vuln"]
                fc = p.crit if m["follow_crit"] else 0.0
                for _ in range(m["follow_count"]):
                    if not e.alive:
                        e = self.target()
                        if e is None:
                            break
                    self.strike(p.atk * m["follow_coef"], e, PHYS, p.pen, fc, p.cdmg)
        elif code == THUNDER:
            if ready:
                p.energy -= m["cost"]
                n = m["targets"]
                for f in self.foes:
                    if n == 0:
                        break
                    if not f.alive:
                        continue
                    n -= 1
                    sh = f.shock if t < f.shock_t else 0
                    k = min(m["consume"], len(f.stacks))
                    if k:
                        del f.stacks[:k]
                    coef = m["skill_coef"] + m["per_shock"] * sh + m["per_poison"] * k
                    self.strike(p.atk * coef, f, MAGIC, p.pen, p.crit, p.cdmg)
            else:
                self.strike(p.atk * m["basic"], e, MAGIC, p.pen, p.crit, p.cdmg)
                if e.alive:
                    self.shock(e, m["shock_ms"])
        elif code == POISON:
            if ready:
                p.energy -= m["cost"]
                for _ in range(m["stacks"]):
                    self.stack(e, p)
            else:
                self.strike(p.atk * m["basic"], e, MAGIC, p.pen, p.crit, p.cdmg)
                if e.alive:
                    self.stack(e, p)
        elif code == SUMMON:
            if ready and p.spirits < m["summon_cap"]:
                p.energy -= m["cost"]
                p.spirits += 1
                value = p.atk * m["summon_coef"] * (1 + p.pow)
                self.actors.append(Spirit(p, t + m["every_ms"], t + m["summon_ms"], value))
            else:
                self.strike(p.atk * m["basic"], e, MAGIC, p.pen, p.crit, p.cdmg)
        elif code == HEALER:
            a = p.atk * m["heal"] * (1 + p.pow) * (1 + m["heal_mult"])
            best, bf = None, 2.0
            for q in self.team:
                if q.alive and q.mhp - q.hp >= a:
                    f = q.hp / q.mhp
                    if f < bf:
                        best, bf = q, f
            if best is not None:
                self.heal(best, a, m["overflow"])
            elif ready and sum(1 for q in self.team if q.alive and q.hp < m["below"] * q.mhp) >= m["count"]:
                p.energy -= m["cost"]
                g = p.atk * m["group_coef"] * (1 + p.pow) * (1 + m["heal_mult"])
                for q in self.team:
                    if q.alive:
                        self.heal(q, g, m["overflow"])
            else:
                self.strike(p.atk * m["basic"], e, MAGIC, p.pen, p.crit, p.cdmg)
        elif ready:
            p.energy -= m["cost"]
            self.buff_t = t + m["buff_ms"]
            self.buff_v = m["buff_damage"]
            self.v_form = m["buff_vuln"]
            for f in self.foes:
                if f.alive:
                    f.vf = t + m["buff_ms"]
        else:
            self.strike(p.atk * m["basic"], e, PHYS, p.pen, p.crit, p.cdmg)
        p.next = t + p.period

    def foe(self, e: Unit) -> None:
        b = e.b
        t = self.t
        e.acts += 1
        e.next = t + e.period
        amp = b["enrage"] if b["enrage_ms"] and t >= b["enrage_ms"] else 1.0
        if t > self.c.rage_t:
            amp *= 1 + self.c.rage * (t - self.c.rage_t)
        if b["heal"]:
            tgt, bf = None, b["heal_below"]
            for f in self.foes:
                if f.alive and f.hp / f.mhp < bf:
                    tgt, bf = f, f.hp / f.mhp
            if tgt is not None:
                a = b["heal"] * tgt.mhp * ((1 - self.antiheal) if tgt.stacks else 1.0)
                tgt.hp = min(tgt.mhp, tgt.hp + a)
                return
        if b["aoe_every"] and e.acts % b["aoe_every"] == 0:
            for p in self.team:
                if p.alive:
                    self.hurt(p, e.atk * b["aoe"] * amp, e.dtype, e)
        elif b["burst_every"] and e.acts % b["burst_every"] == 0:
            tgt = min((p for p in self.team if p.alive), key=lambda p: (t >= p.taunt, p.hp))
            self.hurt(tgt, e.atk * b["burst"] * amp, e.dtype, e)
        else:
            self.hurt(self.aggro(), e.atk * amp, e.dtype, e)

    def tick(self, k: Tick) -> None:
        e = k.e
        t = self.t
        st = e.stacks
        while st and st[0][0] <= t:
            del st[0]
        if not st:
            k.next = INF
            return
        d = 0.0
        for _, v in st:
            d += v
        e.hp -= d * self.mult(e)
        if e.hp <= 0:
            self.kill(e)
            return
        k.next = t + self.c.dot

    def spirit(self, s: Spirit) -> None:
        o = s.owner
        self.strike(s.value, self.target(), MAGIC, o.pen, 0.0, 0.0)
        s.next += o.m["every_ms"]
        if s.next > s.until:
            self.actors.remove(s)
            o.spirits -= 1

    def pet(self, q: Pet) -> None:
        t = self.t
        cfg = q.cfg
        kind = cfg["kind"]
        q.next = t + self.c.pet_period
        if kind == "turtle":
            p, f = self.weakest()
            if f < cfg["below"]:
                self.add_shield(p, cfg["shield"] * cfg["scale"] * p.mhp)
            return
        if kind == "wood":
            p, f = self.weakest()
            if f < 1.0:
                self.heal(p, q.atk * cfg["heal"], 0.0)
            return
        e = self.target()
        if kind == "bird":
            sh = e.shock if t < e.shock_t else 0
            self.strike(q.atk * cfg["coef"] * (1 + cfg["per_shock"] * sh), e, MAGIC, 0.0, 0.0, 0.0)
        elif kind == "fox":
            self.strike(q.atk * cfg["coef"], e, PHYS, 0.0, 0.0, 0.0)
            if e.alive:
                e.vx = t + cfg["ms"]
        else:
            self.strike(q.atk * cfg["coef"], e, MAGIC, 0.0, 0.0, 0.0)
            n = min(cfg["consume"], len(e.stacks))
            if n and e.alive:
                del e.stacks[:n]
                self.strike(q.atk * cfg["per_stack"] * n, e, MAGIC, 0.0, 0.0, 0.0)


def simulate(c: Const, team: list, foes: list, pet: dict | None, seed: str) -> tuple[int, int]:
    return Fight(c, team, foes, pet, random.Random(seed)).run()
