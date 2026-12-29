import unittest
from design import *
from grid import LABELS


class Core(unittest.TestCase):
    def test_locks(self):
        for s in ("protocol", "price", "grid"):
            lock(s + ".sha256")

    def test_original(self):
        for x in read("prices"):
            if x["level"] == x["item"]:
                self.assertEqual(x["before_ms"], x["after_ms"])
        r = next(
            x
            for x in read("prices")
            if x["level"] == "1700" and x["item"] == "1" and x["code"] == "K4"
        )
        self.assertEqual((int(r["before_ms"]), int(r["after_ms"])), (18000, 37500))

    def test_no_borrow(self):
        for code in ("K4", "M4", "S4"):
            gear = physical(0, code, "AVAVAV", (1700, 1700, 1, 1, 1700, 1700))
            a, fx, c, _ = resolve(gear, 0, 1700)
            self.assertEqual(a.rank, 4)
            if code == "S4":
                self.assertEqual(fx.shields[:2], (1, 1))
                self.assertLess(max(fx.shields[2:]), 0.02)
            if code == "K4":
                self.assertTrue(0.4 < fx.pierce < 0.41)
            if code == "M4":
                self.assertTrue(0.55 < fx.splash < 0.56)

    def test_cheap(self):
        for code in ("K4", "M4", "S4"):
            gears = [
                resolve(physical(0, code, "AVAVAV", (30,) * 6, cheap), 0, 30)
                for cheap in (False, True)
            ]
            self.assertLess(gears[1][2], gears[0][2])
            self.assertLess(power(code, gears[1][1]), power(code, gears[0][1]))

    def test_conserve(self):
        for m in POSTURES:
            for h in itertools.product([0, 1], repeat=3):
                if not sum(h):
                    continue
                x = shares(m, h)
                self.assertAlmostEqual(sum(x), 1)
                self.assertEqual([bool(t) for t in x], list(map(bool, h)))
                if h[0] == 0:
                    self.assertEqual(x, shares("0", h))
        self.assertEqual(shares("12", [1, 1, 1]), (1 / 3,) * 3)
        self.assertAlmostEqual(penalty("2")[2], 0.225)

    def test_payment(self):
        g, f, _ = party("lag", (30, 30, 30))
        scene = Scene("dummy", 3, 100000, 90, 0)
        for m in POSTURES:
            active = arena.fight(g, scene, factor=f, posture=m)
            free = arena.fight(g, scene, factor=f, posture=m, pay=False)
            for i, d in enumerate(penalty(m, [a.base.ehp(0.5) for a in g])):
                self.assertAlmostEqual(active["damage"][i] / free["damage"][i], 1 - d)
            self.assertEqual(active["pet_damage"], free["pet_damage"])

    def test_no_duplicate(self):
        z = one(0, 0, 30, 30)
        with self.assertRaises(AssertionError):
            assemble((z, z, z))

    def test_pulse(self):
        g, f, _ = party("base", (140, 140, 140))
        for m in POSTURES:
            tr = []
            arena.fight(
                g, Scene("pulse", hp=3000, incoming=8), factor=f, posture=m, trace=tr
            )
            steps = {x[0]: x[3] for x in tr}
            self.assertEqual(sum(steps[2000]), 0)
            self.assertGreater(steps[4000][2], 0)

    def test_old_failure(self):
        x = play("lag", (14, 0, 0))[-1]
        self.assertEqual((x["ms"], x["alive"], x["first_death_ms"]), (26000, 2, 24000))
        for k in ("2", "12"):
            self.assertTrue(all(map(time_ms, play("lag", (14, 0, 0), k))))
            self.assertFalse(time_ms(play("lag", (14, 0, 0), k, cover=False)[-1]))

    def test_replay(self):
        for x in read("picks"):
            self.assertEqual(
                costs(play(x["panel"], parse(x["id"]), x["formation"]))[
                    LABELS.index(x["task"])
                ],
                int(x["dev_ms"]),
            )

    def test_r11(self):
        old = prev.read("choices")
        for r in read("by_posture"):
            if r["formation"] != "0" or r["panel"] == "both":
                continue
            name = "linked" if r["panel"] == "lag" else r["panel"]
            x = next(
                y
                for y in old
                if y["panel"] == name
                and y["scope"] == r["scope"]
                and y["task"] == r["task"]
            )
            for k in ("ok", "n", "ms", "ties", "id"):
                self.assertEqual(r[k], x[k])

    def test_capacity(self):
        for p in PANELS:
            for combo in [(14, 0, 0), (140, 72, 100), (0, 0, 0)]:
                g, _, _ = party(p, combo)
                sizes = [a.base.ehp(0.5) for a in g]
                for m in POSTURES:
                    for health in itertools.product([0, 1], repeat=3):
                        if not sum(health):
                            continue
                        w = shares(m, health, sizes)
                        self.assertAlmostEqual(sum(w), 1)
                        self.assertTrue(
                            all(bool(a) == bool(b) for a, b in zip(w, health))
                        )
                        if health[0] and m != "0":
                            for i in map(int, m):
                                if health[i]:
                                    self.assertAlmostEqual(
                                        w[i] / sizes[i], w[0] / sizes[0]
                                    )
                    tax = penalty(m, sizes)
                    self.assertAlmostEqual(
                        sum(tax), 0.6 - shares(m, [1, 1, 1], sizes)[0]
                    )
