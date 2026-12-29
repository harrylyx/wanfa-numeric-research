import unittest, sys, csv, hashlib
from journey import *
from battle import *

CFG = (
    json.loads((ROOT / "candidate.json").read_text())["cfg"]
    if (ROOT / "candidate.json").exists()
    else [1, 0.8]
)


class Test(unittest.TestCase):
    def test_haste(self):
        rng = random.Random(77001)
        gear = [list(kit(r, i)) for i, r in enumerate((0, 6, 5))]
        a = Journey(56001, CFG, "active")
        # Exact R6 physical shares, quantized <1e-5 point to R7 microshares
        for v, t in [(5.466415176277795, 3), (3.766710116593836, 1)]:
            a.uid += 1
            x = Item(a.uid, 0, 30, 0, ((5, t, round(v / 12 * 1e6)),)).check()
            a.place(x)
            gear[0][0] = x
            party = team("065", gear)
            rs = [fight(party, "ward", seed, 2.2, CFG) for seed in range(78001, 78257)]
            print("haste", v, sum(r.win for r in rs), len(rs))
        self.assertEqual(set(a.hot), {19, 20})
        self.assertFalse(a.deleted)
        a.check()

    def test_capacity(self):
        a = Journey(55001, CFG, "active", 480, 5)
        rng = random.Random(55001)
        for i in range(485):
            a.uid += 1
            a.place(roll(rng, a.uid, 1, 0, 2))
        a.record("grant", dict(stone=9999, iron=9999))
        prev = a.save()
        for _ in range(2):
            self.assertFalse(a.craft())
        self.assertEqual(prev, a.save())
        self.assertTrue(a.award(1, True, False, 20 * U, 2))
        self.assertEqual(len(a.pending), 2)
        old = a.active
        a.advance(900 * U)
        self.assertEqual(old, a.active)
        v = next(iter(a.cold))
        s = next(iter(a.hot))
        self.assertTrue(a.claim(v, 1, s))
        self.assertFalse(a.claim(v, 1, s))
        self.assertTrue(a.claim(s, 2, v))
        self.assertFalse(a.claim(v, 1, s))
        a.check()
        self.assertFalse(a.salvage(v, a.moves[v], True))
        self.assertFalse(a.award(1, True, False, U))

    def test_pending_resume(self):
        a = Journey(55013, CFG, "auto", 1, 1)
        for i in (19, 20):
            a.uid += 1
            a.place(item(i, 0, 1, 0, [5]))
        a.award(1, True, False, U, 2)
        a = Journey.load(a.save())
        for uid in (19, 20):
            self.assertFalse(a.salvage(uid, 1))
            self.assertTrue(a.salvage(uid, 1, True))
            self.assertFalse(a.salvage(uid, 1, True))
        self.assertFalse(a.pending)
        a.check()
        prev = a.save()
        self.assertFalse(a.award(1, True, False, U))
        self.assertEqual(prev, a.save())

    def test_transaction(self):
        a = Journey(55001, CFG)
        a.record("grant", dict(stone=9999, iron=9999))
        store = Store(a)

        def crash(x):
            assert x.craft()
            raise InterruptedError()

        with self.assertRaises(InterruptedError):
            store.transact(0, crash)
        self.assertEqual(store.snapshot, a.save())
        self.assertTrue(store.transact(0, lambda x: x.craft()))
        self.assertFalse(store.transact(0, lambda x: x.craft()))
        self.assertEqual(Journey.load(store.snapshot).uid, 19)
        with self.assertRaises(ValueError):
            Journey.load(store.snapshot.replace(VERSION, "bad"))

    def test_time(self):
        for seconds in (900, 28800):
            reference = Journey(67001, CFG)
            reference.advance(seconds * U)
            reference.check()
            raw = reference.save()
            print("time", seconds, reference.best, reference.counts, sha(raw))
            for interval in [1, 60, 900, 3600, None]:
                a = Journey(67001, CFG)
                rng = random.Random(88)
                while a.now < seconds * U:
                    a.advance(
                        min(
                            seconds * U - a.now,
                            interval * U if interval else rng.randrange(1, 701 * U),
                        )
                    )
                self.assertEqual(sha(raw), sha(a.save()))
            self.assertGreater(reference.best, 1)

    def test_reload(self):
        a = Journey(67001, CFG)
        b = Journey(67001, CFG)
        for t in [
            1,
            700000,
            7150000,
            a.simulate().us + 1 if a.fight_state else 12000000,
            123456789,
            922000001,
        ]:
            a.advance(t - a.now)
            b.advance(t - b.now)
            b = Journey.load(b.save())
            self.assertEqual(a.save(), b.save())
        c = Journey(67001, CFG)
        c.advance(1)
        c.advance(c._result.us + U)
        d = Journey.load(c.save())
        c.advance(123 * U)
        d.advance(123 * U)
        self.assertEqual(c.save(), d.save())
        a = Journey(67001, CFG)
        a.offline(900000)
        a.offline(1800000)
        self.assertEqual(a.active, 1800000)
        old = a.save()
        a.offline(10)
        a.offline(1800000)
        self.assertEqual(a.save(), old)
        a.paused = True
        a.lock_floor(1)
        a.offline(5000000)
        self.assertEqual(a.active, 1800000)
        a.paused = False
        a.offline(5000000 + 86400 * U)
        self.assertEqual(a.active, 1800000 + 28800 * U)

    def test_extreme(self):
        base = fight(team("065"), "ward", 11, 1, CFG)
        for level in (1, 900, 1699, 1700, 10**9, 10**30):
            self.assertEqual(base, fight(team("065", level=level), "ward", 11, 1, CFG))
            a = Journey(56001, CFG)
            a.level = level
            for anchor in [1, 900, 1700, 10**9, 10**30]:
                x = fight(a.party(anchor), "pack", 12, 1, CFG)
                self.assertGreater(x.us, 0)
                self.assertTrue(math.isfinite(x.hp))
        self.assertGreater(
            fight(team("016", level=1, anchor=900), "melee", 56001, 0, CFG).us, 0
        )

    def test_b(self):
        for enemy in ["healer", "flank", "plague", "ward", "armor"]:
            gear = [kit(0, 0, tag="B", form=4), kit(6, 1), kit(5, 2)]
            part = team("065", gear)
            muted = team("065", gear, off=True)
            refund = team("065", gear, want="")
            self.assertGreater(refund[0].hp, part[0].hp)
            for seed in range(62001, 62017):
                a, b, c = [
                    fight(p, enemy, seed, 1.6, CFG) for p in (part, muted, refund)
                ]
                if enemy in ("ward", "armor"):
                    self.assertGreater(int(a.triggers[0]), 0)
                else:
                    self.assertEqual(a, b)

    def test_budget(self):
        rng = random.Random(18)
        for uid in range(1, 2001):
            x = roll(rng, uid, 30)
            y = refit(x, rng.choice(POOLS[x.slot]))
            if y:
                self.assertEqual(y.uid, x.uid)
                self.assertIsNone(refit(y, y.aff[0][0]))
        g = list(kit(1, 0, tag="F", form=4))
        g[4] = item(5, 4, 30, 3, (0, 9, 10), "F")
        x = hero(0, 1, g, 30, 30)
        g[4] = scatter(g[4])
        self.assertEqual(x, hero(0, 1, g, 30, 30))

    def test_pity(self):
        class Worst:
            def random(self):
                return 0.99999999

        for pool, g in P["gacha"].items():
            miss = 0
            guaranteed = False
            for n in range(1, 2 * g["hard"] + 1):
                miss, guaranteed, result = draw(g, miss, guaranteed, Worst())
                if result == "target":
                    break
            self.assertEqual(n, g["hard"] * 2)
        rng = random.Random(41)
        for s in range(4):
            x, m, h = focus(rng, s + 1, 30, "F", s, 159, 259, False, True)
            self.assertEqual((x.slot, x.tag, x.q, m, h), (s, "F", 4, 0, 0))
        a = Journey(101, CFG)
        a.record("grant", {"pet_tokens": 100, "companion_tokens": 100})
        for i in range(100):
            for p in ("companion", "pet"):
                a.recruit(p)
            if i == 21:
                a = Journey.load(a.save())
        self.assertTrue(15 in a.roster and "turtle" in a.pets)

    def test_reference_dedup(self):
        rows = csv.DictReader(
            (ROOT.parent.parent / "round6" / "qd6-high-holdout-raw.csv")
            .read_text()
            .splitlines()
        )
        from collections import defaultdict

        outputs = defaultdict(list)
        win = Counter()
        for r in rows:
            k = r.pop("build")
            outputs[k].append(tuple(r.values()))
            win[r["team"], r["enemy"], r["pressure"]] += int(r["win"])
        self.assertEqual(len(set(map(tuple, outputs.values()))), 180)
        self.assertEqual(sum(not x for x in win.values()), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
