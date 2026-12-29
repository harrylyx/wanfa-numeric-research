from study import *
from policy import select, old
import unittest


class Healing(unittest.TestCase):
    def test_original(self):
        for k in sorted(CASES):
            run(k, "AF", 0)

    def test_eligibility(self):
        g, f, _ = d.party("base", (14, 0, 0))
        cap = [x.base.v * d.H for x in g]
        hp = cap.copy()

        def target(rule):
            return select(
                rule, g, hp, cap, [0] * 3, [0] * 3, d.Scene(), "0", [1] * 3, 20
            )

        self.assertIsNone(target("BR"))
        hp[0] -= 15 * g[0].base.credit()
        self.assertIsNone(target("BR"))
        hp[0] -= 6 * g[0].base.credit()
        self.assertEqual(target("BR"), 0)
        self.assertIsNone(target("AF"))
        hp[0] = 0
        self.assertIsNone(target("BR"))

    def test_risk(self):
        g, _, _ = d.party("base", (14, 0, 0))
        cap = [x.base.v * d.H for x in g]
        h = [80, 50, 0]

        def target(s, t):
            return select(
                "BR", g, h, cap, [s, 0, 0], [t, 0, 0], d.Scene(), "0", [1] * 3, 10
            )

        self.assertEqual(target(0, 0), 0)
        self.assertEqual(target(80, 0), 1)
        self.assertEqual(target(0, 80), 1)

    def test_cost_and_clock(self):
        for a in ["---", "HHH", "HTL"]:
            for team in teams:
                ids, pos = teams[team]
                g, f, _ = d.party("lag", ids)
                for e in d.scenes(d.stages(90)):
                    kw = dict(roles=a, posture=pos, factor=f)
                    ref = old.fight(g, e, **kw)
                    for v in POLICIES:
                        ledger = []
                        z = fight(g, e, ledger=ledger, policy=v, **kw)
                        if a == "---" or v == "AF":
                            self.assertEqual(z, ref)
                        for t, i, c, u, r, b, s, j in ledger:
                            if c != "H":
                                continue
                            self.assertEqual(t % (3 * g[i].period), 0)
                            self.assertEqual(s, u / 2)
                            self.assertEqual(r, s)
                            self.assertTrue(
                                z["deaths"][j] is None or t <= z["deaths"][j]
                            )

    def test_zero(self):
        g, f, _ = d.party("lag", (14, 0, 0))
        for v in POLICIES:
            z = fight(g, d.Scene(incoming=0), factor=f, policy=v, roles="HHH")
            self.assertEqual(z["stats"]["H"], 0)
