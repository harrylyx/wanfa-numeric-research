"""Deterministic structure checks. No new candidate selection."""

import unittest
from experiments import *
from journey import price
from archive import equip


class Structure(unittest.TestCase):
    def test_equal_credit(self):
        for r in range(7):
            x, y, b = allocation(r)
            self.assertAlmostEqual(x + y + b, 2)
            self.assertLessEqual(16 * x * 176 * (y + b) / 30, 16 * 176 / 30 + 1e-12)
            for lv in (1, 30, 900, 1700):
                a = team(str(r) + "16", level=lv)[0]
                m = mitigation(a.armor, a.res)
                self.assertAlmostEqual(60 * m / m, 60)
                self.assertAlmostEqual(a.bank, 176 * b)

    def test_same_without_nodes(self):
        try:
            for t in PLAN["development"]["teams"]:
                model.VAR = "B"
                a = team(t)
                x = fight(a, "rot8", 3100001, 1.3, CFG)
                model.VAR = "R"
                self.assertEqual(a, team(t))
                self.assertEqual(x, fight(team(t), "rot8", 3100001, 1.3, CFG))
        finally:
            model.VAR = "R"

    def test_paid_survival(self):
        a = team("016", q=0)
        self.assertTrue(all(not h.bank for h in a))
        for k in "DF":
            party = equip("016", k + "-", "offense")
            base = equip("016", "--", "offense")
            self.assertLess(party[0].hp, base[0].hp)
            self.assertLess(party[0].atk, base[0].atk)
            self.assertGreater(
                stat([fight(party, "rot8", 3100001, 1.6, CFG, rescue=True)])["trigger"],
                0,
            )

    def test_cost(self):
        try:
            x = kit(0, 0, 20, 2)[0]
            model.FORGE = "legacy"
            old = price(20, "enhance", x)["essence"]
            gain = boost(1) - 1
            model.FORGE = "step"
            self.assertEqual(price(20, "enhance", x)["essence"], old * 3)
            self.assertAlmostEqual(boost(1) - 1, 3 * gain)
        finally:
            model.FORGE = "step"

    def test_summon_instrument(self):
        # Compare two physical rolls, substituting only the summon channel
        # on the second arm as a diagnostic mute, never a legal cost arm.
        for t, reads in [("261", False), ("410", True)]:
            g = [list(kit(int(r), i)) for i, r in enumerate(t)]
            g[0][4] = piece(4, 10, 3)
            a = team(t, g)
            b = (replace(a[0], summon=0), *a[1:])
            self.assertEqual(
                fight(a, "ward8", 3100001, 1, CFG)
                != fight(b, "ward8", 3100001, 1, CFG),
                reads,
            )
