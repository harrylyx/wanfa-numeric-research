from journey import *
from experiments import CFG
import unittest


class Payments(unittest.TestCase):
    def test_bundle(self):
        a = Journey(55, CFG)
        a.record("test", dict(essence=200, universal=200))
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
        self.assertEqual(a.bal["universal"], 200)
        self.assertTrue(a.bundle("enhance", x[:1], a.seq))
        self.assertFalse(a.bundle("enhance", x, a.seq))
        a.check()

    def test_reserve(self):
        a = Journey(12, CFG)
        a.record("fund", dict(universal=105))
        self.assertFalse(a.bundle("enhance", [(0, 1, None)], a.seq))
        a.record("fund", dict(universal=1))
        self.assertTrue(a.bundle("enhance", [(0, 1, None)], a.seq))
        self.assertEqual(a.bal["universal"], 70)
        self.assertEqual(Journey.load(a.save()).save(), a.save())
