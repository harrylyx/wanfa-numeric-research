"""Extra deterministic boundary tests and transfer panel. No parameter fitting."""

import csv, unittest, gzip
from journey import *
from battle import *
from experiments import CFG, Raw, builds, stat, write, compare


class Edges(unittest.TestCase):
    def test_24h_single_and_sliced(self):
        snapshots = []
        for step in [1, 3599, 86400]:
            a = Journey(67001, CFG)
            a.disconnect()
            for tick in range(step, 86400, step):
                a.offline_at(tick * U)
                if tick == step:
                    a = Journey.load(a.save())
            a.reconnect(86400 * U)
            self.assertEqual((a.active, a.now), (28800 * U, 86400 * U))
            snapshots.append(sha(a.save()))
        self.assertEqual(len(set(snapshots)), 1)

    def test_real_retry_rollback_pause(self):
        a = Journey(67002, CFG)
        while not a.failed:
            a.advance(1)
            a.advance(a._result.us + REST - a.fight_state[-1])
        old = a.active
        idx = a.index
        a.paused = True
        a.lock_floor(1)
        a.offline(3600 * U)
        self.assertEqual((a.active, a.index), (old, idx))
        a.lock_floor(None)
        a.paused = False
        a = Journey.load(a.save())
        a.offline(10 * U)
        a.advance(899 * U)
        self.assertEqual(a.fight_state[3], "farm")
        self.assertGreater(a.index, idx)
        self.assertEqual(old + 899 * U, a.active)
        # A retry before 2h without a level change is forbidden.
        a = Journey(67002, CFG)
        a.failed = [1, 0]
        a.active = a.now = 7199 * U
        a.begin()
        self.assertEqual(a.fight_state[3], "farm")
        b = Journey(67002, CFG)
        b.failed = [1, 0]
        b.active = b.now = 7200 * U
        b.begin()
        self.assertEqual(b.fight_state[3], "push")

    def test_lock_and_cas(self):
        a = Journey(55001, CFG, "active", 1, 2)
        a.record("fund", dict(stone=9999, iron=9999))
        for j in range(2):
            a.uid += 1
            a.place(item(a.uid, 0, 1, 0, [5]))
        self.assertTrue(a.lock(20, 1, True))
        self.assertFalse(a.salvage(20, 2, True))
        self.assertTrue(a.craft())
        old = a.save()
        self.assertFalse(a.craft())
        self.assertEqual(old, a.save())
        a = Journey.load(old)
        self.assertTrue(a.get(20).locked)
        self.assertFalse(a.claim(20, 1, 19))
        self.assertTrue(a.claim(20, 2, 19))
        self.assertFalse(a.salvage(20, 3, True))

    def test_pity_without_luck(self):
        # Interleaved objectives cannot reset one another.
        class Bad(random.Random):
            def choices(self, seq, weights):
                return [seq[0]]

        rng = Bad(1)
        for k in EFFECTS:
            found = set()
            m = h = 0
            for j in range(1040):
                slot = len(found)
                x, m, h = focus(rng, j + 1, 1, k, slot, m, h, False, True)
                if j % 260 == 159:
                    self.assertEqual((x.tag, x.slot, x.q), (k, slot, 3))
                if x.q == 4:
                    found.add(x.slot)
            self.assertEqual(found, {0, 1, 2, 3})

    def test_immutable_replay_and_rng(self):
        a = Journey(5, CFG)
        a.advance(801000)
        trace = []
        r = a.simulate(trace)
        b = Journey.load(a.save())
        again = []
        self.assertEqual(r, b.simulate(again))
        self.assertEqual(trace, again)
        self.assertFalse(b.craft())
        self.assertFalse(b.form([0, 1, 2], "none"))
        for code in ("444", "222", "333", "115", "066"):
            for k in EFFECTS:
                t = team(code, builds(code, k + k, 4))
                events = []
                fight(t, "rot3", 77001, 1.6, CFG, "wood", True, True, trace=events)
                roots = [x[2:] for x in events if x[1] == "root"]
                addresses = [x[4] for x in events if x[1] == "hit" and x[4]] + [
                    x[3] for x in events if x[1] == "taken"
                ]
                self.assertEqual(len(roots), len(set(roots)))
                self.assertEqual(len(addresses), len(set(addresses)))

    def test_duplicate_and_independent(self):
        a = Journey(55, CFG)
        a.award(1, True, False, 10 * U, 0)
        for first in (True, False):
            self.assertFalse(a.award(1, first, False, 10 * U, 0))
        a.roster[10] = 0
        self.assertTrue(a.form([0, 1, 10], "none"))
        self.assertFalse(a.form([0, 10, 10], "none"))
        a.record("test", {"shard_10": 6})
        self.assertTrue(a.promote(10))
        self.assertEqual((a.stars["0"], a.stars["10"]), (0, 1))
        a.check()

    def test_drop_probability(self):
        for pool, conf in P["gacha"].items():
            pmf = []
            surv = 1.0
            for i in range(1, 1 + conf["hard"]):
                prob = (
                    1
                    if i == conf["hard"]
                    else min(
                        1, conf["base"] + max(0, i - conf["soft_start"]) * conf["slope"]
                    )
                )
                pmf.append(surv * prob)
                surv *= 1 - prob
            target = Counter()
            for i, p in enumerate(pmf, 1):
                target[i] += p * conf["target"]
                for j, q in enumerate(pmf, 1):
                    target[i + j] += p * q * (1 - conf["target"])
            self.assertAlmostEqual(sum(target.values()), 1)
            self.assertEqual(
                next(
                    i
                    for i in sorted(target)
                    if sum(v for k, v in target.items() if k <= i) >= 0.9
                ),
                40 if pool == "companion" else 29,
            )

    def test_old_rules_rejected(self):
        a = Journey(55, CFG)
        _, blob = json.loads(a.save())
        blob = blob.replace(rule_hash(), "previous")
        with self.assertRaises(ValueError):
            Journey.load(canonical([sha(blob), blob]))

    def test_all_level_entrypoints(self):
        from economy import value

        for lv in [900, 1699, 1700, 10**9, 10**30]:
            x = kit(0, 0, lv)[0]
            self.assertTrue(math.isfinite(value(0, x, lv)))
            self.assertGreater(value(0, x, lv), value(0, replace(x, level=lv - 1), lv))
            self.assertTrue(all(n > 0 for n in price(lv, "craft").values()))
            self.assertGreater(scale(lv, lv), scale(1, lv))
            g = [list(kit(i, i, lv)) for i in range(3)]
            g[0][0] = replace(g[0][0], level=1)
            self.assertGreater(fight(team("012", g, lv, lv), "ward3", 55, 1, CFG).us, 0)


def transfer():
    w = Raw("transfer")
    rows = []
    for t in ["062", "135", "416", "501", "325"]:
        for enemy in ["ward", "rot", "healer", "flank"]:
            for p in (1.6, 2.2):
                a = team(t)
                z = w.collect("transfer", "base", t, enemy, p, a, start=1260001)
                rows.append(dict(team=t, enemy=enemy, p=p, **stat(z)))
    w.close()
    write("transfer", rows)


if __name__ == "__main__":
    import sys

    if "--transfer" in sys.argv:
        transfer()
    else:
        unittest.main(verbosity=2)
