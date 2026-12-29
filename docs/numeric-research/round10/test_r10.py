import unittest
from access import *
from audit import audit, ROOT, read
from run import verify
import json


class Checks(unittest.TestCase):
    def test_registered(self):
        for name in ["protocol", "transfer-plan"] + [
            "step" + str(n) for n in range(1, 8)
        ]:
            verify(name + ".sha256")

    def test_all_spends(self):
        for v, p, q in product([0.1, 0.5, 1], [0, 0.3, 0.6], [0, 0.3, 0.6]):
            s = Shares(1, v, p, q)
            self.assertLessEqual(s.ehp(0.5), 176 * (v + p + q) + 1e-8)
            for f in (0, 0.2, 0.5, 0.8, 1):
                self.assertLessEqual(s.heal(100, 100) / s.m(f), 100 + 1e-8)
        for args in [dict(a=-0.1), dict(v=0), dict(h=math.nan), dict(p=math.inf)]:
            with self.assertRaises(ValueError):
                Shares(**args)

    def test_level(self):
        for n in [1, 30, 900, 1700, 10**100]:
            self.assertEqual(relative(n, n), 1)
            self.assertLess(relative(n, n + 1), 1)
            self.assertGreater(relative(n + 1, n), 1)
        for n in (0, 1.5, True, -1):
            with self.assertRaises(ValueError):
                relative(n, 1)

    def test_independent_timing(self):
        for ms in (500, 1500, 1750, 1873, 2000):
            t = []
            r = fight(
                (Actor(0, period=ms),), Scene(hp=100000, incoming=0), False, trace=t
            )
            self.assertEqual(r["lead_actions"], 70000 // ms)
            self.assertEqual(r["ms"], 70000)
            self.assertEqual([x[0] for x in t], sorted(set(x[0] for x in t)))
            self.assertAlmostEqual(r["lead_damage"], 16 * ms / 1000 * (70000 // ms))

    def test_simultaneous(self):
        self.assertTrue(fight(BASE[:1], Scene(hp=96, incoming=30), False)["win"])
        self.assertFalse(fight(BASE[:1], Scene(hp=96.1, incoming=30), False)["win"])

    def test_healing_debits(self):
        a = Actor(0, Shares(0.8, 0.8, 0.1, 0.1, 0.2))
        x = fight((a,), Scene(hp=10000, incoming=18), False)
        self.assertGreater(x["healed"], 0)
        self.assertLessEqual(x["healed"], 35.2 * 0.8 + 1e-8)
        self.assertAlmostEqual(
            x["lead_actions"] - x["lead_damage"] / (16 * 0.8 * 1.5), 2
        )

    def test_invalid_gear(self):
        items = make(PATTERN, "M", 4)
        for g in [
            items[:-1],
            items[:5] + items[:1],
            (replace(items[0], uid=items[1].uid), *items[1:]),
            (replace(items[0], tag="S"), *items[1:]),
        ]:
            with self.assertRaises(ValueError):
                build(g)
        self.assertEqual(build(items), build(tuple(reversed(items))))
        self.assertEqual(build(items, "refund"), build(make(PATTERN)))

    def test_no_duplicate_actor(self):
        with self.assertRaises(ValueError):
            fight((BASE[0], BASE[0]), Scene())

    def test_trigger_arms(self):
        for x in read("matched"):
            self.assertEqual(int(x["proc"]) > 0, x["arm"] == "on")

    def test_brute_pressure(self):
        # Full 161-point sweep on seven representative profiles against
        # independently calculated thresholds, including repeated exact ties.
        for k, n in [("", 0), *product("MKS", (2, 4))]:
            g, _ = build(make(PATTERN, k, n))
            results = []
            for j in range(161):
                r = fight(g, replace(TARGETS[2], incoming=j / 4))
                if r["win"] and r["alive"] == 3:
                    results.append(j / 4)
            self.assertEqual(results, [j / 4 for j in range(len(results))])
            self.assertEqual(max(results), pressure(g, TARGETS[2], 1)[0])

    def test_drop_rate(self):
        self.assertAlmostEqual(
            drop(18, False), 0.62 * 21 / 45 * (1.25 - 0.25 * 21 / 45)
        )
        self.assertAlmostEqual(drop(18, True), drop(18, False) * 0.75)
        for p in (chance(True), chance(False), 0.5):
            mass = [(1 - p) ** (k - 1) * p for k in range(1, 260)] + [(1 - p) ** 259]
            mean = sum(i * x for i, x in enumerate(mass, 1))
            self.assertAlmostEqual(mean, moments(p)[0])
            self.assertAlmostEqual(
                sum((i - mean) ** 2 * x for i, x in enumerate(mass, 1)), moments(p)[1]
            )

    def test_bounded_opportunities(self):
        for low in [True, False]:
            self.assertEqual(min(260, geom(0.999999999, chance(low))), 260)
            self.assertEqual(geom(0, chance(low)), 1)

    def test_milestones(self):
        for x in read("milestones"):
            if int(x["owned"]) < 2:
                self.assertEqual(x["task_proc"], "0")
            else:
                self.assertGreater(int(x["task_proc"]), 0)

    def test_transfer(self):
        for s in read("summary"):
            d = [float(r["delta"]) for r in read("transfer") if r["name"] == s["task"]]
            self.assertEqual(len(d), 12)
            self.assertEqual(sum(x > 0 for x in d), int(s["strict"]))
            self.assertEqual(s["direction"] == "True", sum(x > 0 for x in d) > 6)

    def test_raw(self):
        self.assertEqual(audit(), json.loads((ROOT / "audit.json").read_text()))
