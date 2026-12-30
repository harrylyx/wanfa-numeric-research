"""R15 引擎与尺度测试：可复现、状态上界、层数尺度不变、对数尺度精度（N1）。"""

import math
import unittest
from decimal import Decimal, localcontext

import combat
import model

D = model.load()
C = combat.Const(D)


class Checked(combat.Fight):
    """每个事件后断言状态上界：护盾、能量、生命、毒层、感电层、灵体数。"""

    def __init__(self, case: unittest.TestCase, team: list, foes: list, pet: dict | None, seed: str):
        import random

        super().__init__(C, team, foes, pet, random.Random(seed))
        self.case = case
        self.events = 0
        self.dot_cap = max([0] + [u.m["dot_cap"] for u in self.team if u.code == combat.POISON])

    def check(self) -> None:
        tc = self.case
        self.events += 1
        for p in self.team:
            tc.assertLessEqual(p.shield, self.c.scap * p.mhp * (1 + 1e-12))
            tc.assertLessEqual(p.energy, self.c.ecap)
            tc.assertLessEqual(p.hp, p.mhp)
            if p.code == combat.SUMMON:
                tc.assertLessEqual(p.spirits, p.m["summon_cap"])
        for e in self.foes:
            tc.assertLessEqual(len(e.stacks), self.dot_cap)
            tc.assertLessEqual(e.shock, self.shock_cap)
            tc.assertLessEqual(e.hp, e.mhp)
        tc.assertLessEqual(self.mult(self.foes[0]), self.c.mcap)

    def player(self, p: combat.Unit) -> None:
        super().player(p)
        self.check()

    def foe(self, e: combat.Unit) -> None:
        super().foe(e)
        self.check()

    def tick(self, k: combat.Tick) -> None:
        super().tick(k)
        self.check()

    def spirit(self, s: combat.Spirit) -> None:
        super().spirit(s)
        self.check()

    def pet(self, q: combat.Pet) -> None:
        super().pet(q)
        self.check()


def lineup(team: list, floor: float) -> list:
    return [model.member(D, s, floor, model.baseline_items(D, s, floor), floor) for s in team]


class Engine(unittest.TestCase):
    def test_deterministic(self):
        team = model.baseline_team(D, ["body", "sword", "healer"])
        foes = model.foes(D, "boss")
        pet = model.pet(D, "fox")
        runs = {combat.simulate(C, team, foes, pet, f"t:{i % 5}") for i in range(20)}
        self.assertLessEqual(len(runs), 5)
        for i in range(5):
            self.assertEqual(combat.simulate(C, team, foes, pet, f"t:{i}"),
                             combat.simulate(C, team, foes, pet, f"t:{i}"))

    def test_bounds(self):
        """全部 7 派 × 8 敌族 × 全部灵宠，含强弱两端（x 让胜负都出现）。"""
        teams = [["body", "thunder", "poison"], ["sword", "summon", "healer"], ["formation", "summon", "summon"],
                 ["poison", "poison", "thunder"]]
        outcomes = set()
        events = 0
        for i, team in enumerate(teams):
            for fam in D["enemies"]["families"]:
                for pk in [*D["pets"], None]:
                    for x in (0.7, 1.4):
                        f = Checked(self, model.baseline_team(D, team, x), model.foes(D, fam), model.pet(D, pk, 5),
                                    f"b:{i}:{fam}:{pk}:{x}")
                        outcomes.add(f.run()[0])
                        events += f.events
        self.assertEqual(outcomes, {0, 1})
        self.assertGreater(events, 10_000)

    def test_scale_invariance(self):
        """同级同层时归一属性与战斗结果与层数无关（第 50 层与第 1e6 层逐位一致到 1e-9）。"""
        team = ["sword", "poison", "healer"]
        a, b = lineup(team, 50), lineup(team, 1e6)
        for u, v in zip(a, b, strict=True):
            for k in ("hp", "atk", "arm", "res", "crit", "pen", "pow"):
                self.assertAlmostEqual(u[k], v[k], delta=1e-9 * abs(v[k]))
            self.assertEqual(u["period"], v["period"])
        foes = model.foes(D, "regular")
        for i in range(10):
            self.assertEqual(combat.simulate(C, a, foes, None, f"s:{i}"), combat.simulate(C, b, foes, None, f"s:{i}"))


def exact_log_r(x: float, y: float) -> Decimal:
    s = D["scale"]
    with localcontext() as ctx:
        ctx.prec = 60

        def ls(level: Decimal) -> Decimal:
            return Decimal(s["a"]) * (level - 1) + Decimal(s["b"]) * (1 + (level - 1) / Decimal(s["k"])).ln()

        return ls(Decimal(x)) - ls(Decimal(y))


class Scale(unittest.TestCase):
    def test_n1(self):
        """N1：第 1e3/1e6/1e9 层附近的相对比值 r = S(x)/S(y) 有限，且与 60 位十进制参考的相对误差 ≤1e-9。"""
        worst = 0.0
        for base in (1e3, 1e6, 1e9):
            self.assertTrue(math.isfinite(model.log_s(D, base)))
            for dx in (-20, -1, 1, 5, 20, 100):
                x = base + dx
                got = model.log_r(D, x, base)
                ref = exact_log_r(x, base)
                err = abs(math.expm1(got - float(ref)))
                worst = max(worst, err)
                self.assertTrue(math.isfinite(got))
        self.assertLessEqual(worst, 1e-9)

    def test_level_sync(self):
        """装备等级高于角色等级时按角色等级折算（等级同步）。"""
        lo = model.member(D, "sword", 80, model.baseline_items(D, "sword", 80), 100)
        hi = model.member(D, "sword", 80, model.baseline_items(D, "sword", 400), 100)
        self.assertEqual(lo["atk"], hi["atk"])


if __name__ == "__main__":
    unittest.main()
