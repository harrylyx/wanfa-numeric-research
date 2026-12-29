"""Post-lock safety, legal drops, legacy B transfer and exact worst-case counters."""

from journey import *
from experiments import CFG, tests, builds
from recovery import recover
from unittest.mock import patch
import csv, unittest


class Acceptance(unittest.TestCase):
    def test_protected_recovery(self):
        a = Journey(55001, CFG, "active", 480, 5)
        for uid in range(19, 504):
            a.uid = uid
            a.place(replace(item(uid, 0, 1, 2, [0, 4, 5]), locked=True))
        self.assertTrue(a.award(1, True, False, 20 * U, 2))
        before = a.save()
        store = Store(a)
        for ok, h, n in [
            (False, sha(before), 10**6),
            (True, "stale", 10**6),
            (True, sha(before), len(before) // 2),
        ]:
            self.assertFalse(recover(store, 0, h, n, ok))
            self.assertEqual(before, store.snapshot)
        self.assertTrue(recover(store, 0, sha(before), 10**6, True))
        self.assertFalse(recover(store, 0, sha(before), 10**6, True))
        b = Journey.load(store.snapshot)
        self.assertEqual(
            (b.cold_max, len(b.cold), b.uid, b.bal, b.active),
            (7, 7, a.uid, a.bal, a.active),
        )
        for i in range(19, 504):
            self.assertEqual(a.get(i), b.get(i))
        for x in a.pending:
            self.assertEqual(x, b.get(x.uid))
        self.assertFalse(b.deleted or b.pending)
        b.advance(1)
        self.assertEqual(b.active, 1)

    def test_legacy_b_transfer(self):
        count = 0
        with (ROOT.parent.parent / "round6/mech6-holdout-raw.csv").open() as f:
            for row in csv.DictReader(f):
                if (row["mechanism"], row["arm"]) != ("B", "mechanism"):
                    continue
                seed = int(row["seed"])
                t = str(ROLES.index(row["role"])) + ("65" if seed % 2 else "21")
                g = [
                    kit(int(r), i, tag="B", form=4, profile="trigger")
                    if i == 0
                    else kit(int(r), i)
                    for i, r in enumerate(t)
                ]
                enemy = {"purge_flank": "flank"}.get(row["enemy"], row["enemy"])
                on, mute = [
                    fight(
                        team(t, g, off=off),
                        enemy,
                        seed,
                        float(row["pressure"]),
                        CFG,
                        "turtle",
                    )
                    for off in [False, True]
                ]
                self.assertEqual(on.triggers, "0/0/0")
                self.assertEqual(on, mute)
                count += 1
        self.assertEqual(count, 672)

    def test_actual_worst_case_four(self):
        # Force the worst quality only on unguaranteed drops. Exercise the actual slot selector.
        def worst(rng, uid, lv, slot=None, q=None, tag=None, boss=False, low=False):
            return roll(rng, uid, lv, slot, 0 if q is None else q, tag, boss, low)

        with patch("journey.roll", worst):
            for tag in EFFECTS:
                a = Journey(55, CFG, "low")
                a.goal = tag
                for i in range(1, 1041):
                    a.index = i
                    self.assertTrue(a.award(1, i == 1, False, 10 * U, 1))
                    if i in (159, 259, 519, 1039):
                        a = Journey.load(a.save())
                    self.assertEqual(len(a.found), i // 260)
                for s, uid in a.found.items():
                    self.assertTrue(a.equip(uid, 0))
                self.assertEqual(node(a.gear[0]), (4, tag, (0, 1, 2, 3)))
                a.check()

    def test_legal_affix_rolls(self):
        # The actual drop generator must reproduce the representative T3 single-affix rolls exactly.
        class Midpoint(random.Random):
            def choices(self, population, weights):
                return [3]

            def uniform(self, a, b):
                return (a + b) / 2

        rng = Midpoint(77117)
        for k, c, s, t, e in tests:
            wanted = {item(s + 1, s, 30, 0, [key]) for key in (k, c)}
            for _ in range(256):
                wanted.discard(roll(rng, s + 1, 30, s, 0))
            self.assertFalse(wanted)
        # Also check joint support from unforced samples (not equality of all continuous rolls).
        seen = set()
        rng = random.Random(77118)
        for u in range(1, 5001):
            x = roll(rng, u, 30)
            if x.q == 0:
                seen.add((x.slot, x.aff[0][0]))
        self.assertFalse({(s, key) for k, c, s, t, e in tests for key in (k, c)} - seen)

    def test_warning_and_rest(self):
        a = Journey(1250001, CFG)
        while True:
            a.advance(1)
            trace = []
            a.simulate(trace)
            warnings = [x[0] for x in trace if x[1] == "warning"]
            if warnings:
                break
            a.advance(a._result.us + REST - a.fight_state[-1])
            self.assertLess(a.index, 100)
        for point in [warnings[0] + 1, a._result.us + 1]:
            a.advance(point - a.fight_state[-1])
            b = Journey.load(a.save())
            x = Journey.load(a.save())
            x.advance(123 * U)
            for i in (1, 83, 39):
                b.advance(i * U)
            self.assertEqual(b.save(), x.save())


if __name__ == "__main__":
    unittest.main(verbosity=2)
