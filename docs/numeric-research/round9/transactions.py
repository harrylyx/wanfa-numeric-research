from journey import *
from experiments import CFG
import unittest


class Payments(unittest.TestCase):
    def test_bundle(self):
        a = Journey(55, CFG)
        a.record("test", dict(essence=420, universal=70))
        x = [(i, 0, None) for i in range(3)]
        old = a.save()
        self.assertFalse(a.bundle("enhance", x + x[:1], a.seq))
        self.assertFalse(a.bundle("enhance", x[:1] * 2, a.seq))
        self.assertFalse(a.bundle("wash", x, a.seq))
        self.assertEqual(old, a.save())
        n = a.seq
        self.assertTrue(a.bundle("enhance", x, n))
        self.assertFalse(a.bundle("enhance", x, n))
        self.assertEqual([r[0].enh for r in a.gear], [1] * 3)
        self.assertEqual(a.bal["universal"], 70)
        self.assertTrue(a.bundle("enhance", x[:1], a.seq))
        self.assertFalse(a.bundle("enhance", x, a.seq))
        a.check()

    def test_reserve(self):
        a = Journey(12, CFG)
        a.record("fund", dict(universal=285))
        self.assertFalse(a.bundle("enhance", [(0, 1, None)], a.seq))
        self.assertFalse(a.bundle("enhance", [(0, 1, None)], a.seq, True))
        a.record("fund", dict(universal=1))
        self.assertFalse(a.bundle("enhance", [(0, 1, None)], a.seq))
        self.assertTrue(a.bundle("enhance", [(0, 1, None)], a.seq, True))
        self.assertEqual(a.bal["universal"], 70)
        self.assertEqual(Journey.load(a.save()).save(), a.save())

    def test_full_star(self):
        a = Journey(12, CFG)
        a.record("fund", dict(shard_1=356))
        for i in range(5):
            self.assertTrue(a.promote(1))
        self.assertEqual(a.bal["universal"], 286)
        self.assertEqual(a.bal["shard_1"], 0)
        before = a.save()
        self.assertFalse(a.bundle("enhance", [(0, 1, None)], a.seq - 1, True))
        self.assertEqual(before, a.save())
        self.assertTrue(a.bundle("enhance", [(0, 1, None)], a.seq, True))
        self.assertEqual(a.bal["universal"], 70)
        self.assertEqual(a.gear[0][1].enh, 1)
        a.check()
