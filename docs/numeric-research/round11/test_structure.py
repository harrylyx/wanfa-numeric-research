import unittest
from search import *
from validate import *


class Integrity(unittest.TestCase):
    def test_prior(self):
        for name in ["protocol", "probe", "search"]:
            check(name + ".sha256")

    def test_invalid_identity(self):
        u = [unit(i, "S4", "VVAAAA", 30, 30, False) for i in range(3)]
        with self.assertRaises(AssertionError):
            assemble(u[:2] + u[:1])
        u[2] = (*u[2][:3], u[0][3])
        with self.assertRaises(AssertionError):
            assemble(u)

    def test_gear(self):
        for panel in PANELS:
            lv, ilv, link, _ = PANELS[panel]
            for j, (k, p) in enumerate(CAT):
                g, f, fee = equip(panel, (j,) * 3)
                self.assertAlmostEqual(
                    sum(a.base.total() for a in g) + fee, 6 + 1.8 * relative(ilv, lv)
                )
                self.assertTrue(all(a.rank == int(k[1]) for a in g))
                if k != "-0" and link:
                    self.assertAlmostEqual(f[0], relative(ilv, lv))
                self.assertEqual(
                    [x.base for x in equip(panel, (j,) * 3, ("mute",) * 3)[0]],
                    [x.base for x in g],
                )
                self.assertEqual(equip(panel, (j,) * 3, ("refund",) * 3)[2], 0)

    def test_collapse(self):
        for pos, code in itertools.product(range(3), CODES):
            x = {}
            for pat in PATTERNS:
                a = unit(pos, code, pat, 30, 30, False)[0]
                sig = signature(dict(pattern=pat, rank=code[1], tag=code[0]))
                if sig in x:
                    for k, v in vars(a.base).items():
                        self.assertAlmostEqual(v, getattr(x[sig].base, k))
                x[sig] = a
            self.assertEqual(len(x), sum(k == code for k, p in CAT))

    def test_local_k(self):
        for armor in ("0", "45", "90", "180", "450"):
            d = {r["mask"]: r for r in read("K") if r["armor"] == armor}
            self.assertEqual(len(d), 8)
            for i, k in enumerate(["hero", "one", "two"]):
                for mask, r in d.items():
                    self.assertEqual(r[k], d[mask[i] * 3][k])
                    self.assertEqual(r["pet"], d["000"]["pet"])
                self.assertAlmostEqual(
                    float(d["111"][k]) / float(d["000"][k]),
                    (45 + int(armor)) / (45 + 0.2 * int(armor)),
                )

    def test_local_s(self):
        for i in range(3):
            u = [
                unit(j, "S4", "AVAVAV", 30, 30, False, "mute" if i != j else "on")
                for j in range(3)
            ]
            g, f, _ = assemble(u)
            r = observe(g, Scene("test", 1, 4000, 0, 13))
            self.assertEqual(r["triggers"], tuple(4 if j == i else 0 for j in range(3)))
            self.assertAlmostEqual(r["absorbed"], 56.32 * g[i].base.credit())

    def test_sync(self):
        # Pulse one at 2s precedes every shield. First activation for 2s
        # actor must occur at 4s before pulse two; no shield at t=2s.
        g, f, _ = assemble([unit(j, "S4", "VVVVVV", 30, 30, False) for j in range(3)])
        tr = []
        observe(g, Scene("test", 1, 4000, 0, 8), trace=tr)
        pulses = {row[0]: row[3] for row in tr}
        self.assertEqual(sum(pulses[2000]), 0)
        self.assertGreater(pulses[4000][2], 0)

    def test_totals(self):
        for p in PANELS:
            z = [x for x in read("nodes") if x["panel"] == p]
            for label in LABELS:
                g = [x for x in z if x["task"] == label]
                self.assertEqual(len(g), 343)
                self.assertEqual(sum(int(x["n"]) for x in g), 141**3)
                self.assertTrue(
                    all(int(x["n"]) >= int(x["ok"]) >= int(x["ties"]) for x in g)
                )

    def test_reference(self):
        d = read("differential")
        self.assertEqual(len(d), 1024)
        for r in d:
            self.assertEqual(
                costs(full(r["panel"], parse(r["id"]))), [int(r[x]) for x in LABELS]
            )

    def test_same_loadout(self):
        for r in read("picks"):
            self.assertEqual(
                [time_ms(x) for x in full(r["panel"], parse(r["id"]))],
                [int(r[k]) for k in TASKS],
            )

    def test_pressure(self):
        for r in read("boundary"):
            if r["front"] == "-0" and r["panel"] == "old":
                self.assertLess(float(r["continuous_lt"]), 18)


if __name__ == "__main__":
    unittest.main()
