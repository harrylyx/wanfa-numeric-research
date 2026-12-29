from careers import fight, d
import unittest


class Clock(unittest.TestCase):
    def trial(
        self, roles="---", combo=(14, 0, 0), n=1, ar=0, damage=18, hp=5000, post="0"
    ):
        g, f, _ = d.party("base", combo)
        scene = d.Scene("test", n, hp, ar, damage)
        ledger = []
        trace = []
        x = fight(
            g, scene, factor=f, roles=roles, posture=post, ledger=ledger, trace=trace
        )
        return x, ledger, {t: (h, e, s) for t, h, e, s in trace}

    def test_baseline(self):
        for seed in range(7010101, 7010357):
            rng = d.random.Random(seed)
            panel = rng.choice(list(d.PANELS))
            post = rng.choice(d.POSTURES)
            combo = tuple(rng.randrange(141) for _ in range(3))
            g, f, _ = d.party(panel, combo)
            for e, old in zip(
                d.scenes(d.stages(d.PANELS[panel][2])), d.play(panel, combo, post)
            ):
                now = fight(g, e, posture=post, factor=f)
                now.pop("stats")
                self.assertEqual(now, old)

    def test_no_target(self):
        self.assertEqual(self.trial("LLL"), self.trial())
        self.assertEqual(self.trial("THT", damage=0), self.trial(damage=0))

    def test_LK(self):
        x, l, t = self.trial("L--", (72, 0, 0), 3, 90)
        u = next(r for r in l if r[0] == 4500)
        self.assertEqual(u[2], "L")
        self.assertAlmostEqual(t[4000][1][0] - t[4500][1][0], u[3] / 3 * 45 / 63)
        self.assertAlmostEqual(5000 - t[4500][1][1], u[3] / 9)
        self.assertEqual(x["triggers"][0], x["lead_actions"])

    def test_LM(self):
        x, l, t = self.trial("L--", (30, 0, 0), 3, damage=0)
        u = next(r for r in l if r[0] == 9000 and r[1] == 0)
        self.assertAlmostEqual(t[8000][1][1] - t[9000][1][1], u[3] / 3 * 1.9)
        self.assertEqual(x["triggers"][0], x["lead_actions"] // 2)

    def test_ST(self):
        x, l, t = self.trial("T--", (140, 0, 0), damage=5)
        self.assertGreater(t[4500][2][0], 0)
        self.assertEqual(t[6000][0][0], t[4500][0][0])
        self.assertEqual(x["triggers"][0], 4)
        self.assertLess(x["stats"]["block_credit"], x["stats"]["spentT"])

    def test_T_expires(self):
        x, l, t = self.trial("T--", damage=5)
        self.assertEqual(t[6000][0][0], t[4500][0][0])
        self.assertLess(t[8000][0][0], t[6000][0][0])
        self.assertAlmostEqual(
            t[4000][0][0] - t[8000][0][0], t[2000][0][0] - t[4000][0][0]
        )

    def test_H(self):
        x, l, t = self.trial("-H-", damage=35)
        r = next(r for r in l if r[2] == "H")
        self.assertEqual((r[0], r[7]), (5400, 0))
        self.assertAlmostEqual(
            t[5400][0][0] - t[4500][0][0],
            r[3] / 2 * d.party("base", (14, 0, 0))[0][0].base.credit(),
        )
        self.assertTrue(
            all(
                a[0] <= x["deaths"][a[7]]
                for a in l
                if a[2] == "H" and x["deaths"][a[7]]
            )
        )

    def test_ledger(self):
        for roles in ["THL", "HHH", "TTT", "LLL"]:
            x, l, _ = self.trial(roles, (30, 72, 140), 3, 25, 27, post="12")
            s = x["stats"]
            self.assertAlmostEqual(
                sum(r[3] for r in l),
                s["direct"] + s["split"] + s["spentH"] + s["spentT"],
            )
            self.assertEqual(len(set(r[:2] for r in l)), len(l))
            self.assertTrue(all(r[0] % (1500, 1800, 2000)[r[1]] == 0 for r in l))
            self.assertTrue(
                all(
                    r[0] % (3 * (1500, 1800, 2000)[r[1]]) == 0 for r in l if r[2] != "-"
                )
            )
