import model, unittest, itertools, threading, csv
from journey import *
from experiments import CFG, builds
from concurrent.futures import ThreadPoolExecutor


class Hard(unittest.TestCase):
    def test_root(self):
        tr = []
        r = fight(team("361"), "rot3", 1241001, 1.6, CFG, trace=tr)
        self.assertIn((5400000, "blocked_reflect", 60003072, 0), tr)
        self.assertFalse(any(x[1] == "hit" and x[4] == 60003584 for x in tr))
        self.assertEqual(r.max_children, 3)

    def test_full_tree(self):
        seen = set()
        for t, k, e in itertools.product(
            ["361", "222", "444", "105", "645", "333", "015"],
            EFFECTS,
            ["rot8", "ward8", "plague", "healer8", "flank8", "pack"],
        ):
            party = team(t, builds(t, k + k, 4))
            tr = []
            r = fight(party, e, 2120001, 1.6, CFG, "wood", True, True, trace=tr)
            times = Counter()
            kids = Counter()
            history = {}
            addrs = []
            for x in tr:
                if x[1] == "taken":
                    addrs.append(x[3])
                if x[1] == "hit" and x[4]:
                    addrs.append(x[4])
                if x[1] != "event":
                    continue
                when, _, n, parent, cause, tag, src = x
                self.assertEqual(n, len(history) + 1)
                if parent:
                    self.assertEqual(history[parent][:2], (when, 0))
                    kids[parent] += 1
                if cause:
                    self.assertLess(history[cause][0], when)
                    self.assertIn(
                        history[cause][2],
                        ["guardian", "summon", "poison", "disease", "warning"],
                    )
                times[when] += 1
                history[n] = (when, parent, tag)
                seen.add(tag)
            self.assertEqual(len(addrs), len(set(addrs)))
            self.assertEqual(max(kids.values(), default=0), r.max_children)
            self.assertEqual(max(times.values()), r.max_events)
            self.assertLessEqual(r.max_children, 3)
            self.assertLessEqual(r.max_events, 128)
        self.assertTrue(
            {
                "poison",
                "dot_tick",
                "sickness_tick",
                "reflect",
                "summon_tick",
                "pet",
                "guard",
                "sweep_hit",
                "mirror_hit",
                "guardian",
                "rescue",
                "break",
                "double",
            }
            <= seen
        )

    def test_conflict(self):
        a = Journey(901, CFG)
        a.record("grant", dict(stone=10000, iron=10000))
        store = Store(a)
        barrier = threading.Barrier(2)

        def act(b):
            barrier.wait(timeout=3)
            return b.craft()

        with ThreadPoolExecutor(2) as workers:
            self.assertEqual(
                sum(workers.map(lambda _: store.transact(0, act), range(2))), 1
            )
        self.assertEqual(Journey.load(store.snapshot).uid, 19)
        before = store.snapshot
        for op in ["award", "upgrade", "recruit", "advance"]:

            def crash(x):
                x.record("grant", dict(essence=200, pet_tokens=1))
                if op == "advance":
                    x.advance(800 * U)
                if op == "award":
                    self.assertTrue(x.award(1, True, False, U, 2))
                if op == "upgrade":
                    self.assertTrue(x.upgrade(0, 0, "enhance"))
                if op == "recruit":
                    self.assertTrue(x.recruit("pet"))
                raise InterruptedError()

            with self.assertRaises(InterruptedError):
                store.transact(1, crash)
            self.assertEqual(before, store.snapshot)

    def test_many_interruptions(self):
        for seed in [67001, 67002, 67003, 67004]:
            a = Journey(seed, CFG)
            b = Journey(seed, CFG)
            rng = random.Random(seed)
            a.advance(3600 * U)
            while b.now < a.now:
                b.advance(min(a.now - b.now, rng.randrange(1, 130 * U)))
                b = Journey.load(b.save())
            self.assertEqual(a.save(), b.save())
