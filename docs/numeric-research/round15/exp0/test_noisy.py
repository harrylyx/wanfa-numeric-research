import random
import unittest

from noisy import fight

# isort: split
import engine as r14

from gaps import CASES, CONFIGS, POLICIES, d, play, teams


class Noise(unittest.TestCase):
    def test_off_is_r14(self):
        for c in CASES:
            combo, posture = teams[c["team"]]
            g, f, _ = d.party(c["panel"], combo)
            for v in ("AF", "BR"):
                for i in range(161):
                    e = d.Scene("stress", 1, 1560, 0, i / 4)
                    kw = {
                        "posture": posture,
                        "roles": c["roles"],
                        "factor": f,
                        "policy": v,
                    }
                    self.assertEqual(fight(g, e, **kw), r14.fight(g, e, **kw))

    def test_route_off_is_r14(self):
        for p, t, r in CONFIGS:
            combo, posture = teams[t]
            g, f, _ = d.party(p, combo)
            for e in d.scenes(d.stages(90)):
                for v in ("AF", "BR"):
                    kw = {"posture": posture, "roles": r, "factor": f, "policy": v}
                    self.assertEqual(fight(g, e, **kw), r14.fight(g, e, **kw))

    def test_seeded(self):
        e = d.Scene("stress", 1, 1560, 0, 22.5)
        for v in POLICIES:
            a, b = (
                play("base", "mix", "HLT", v, e, random.Random("same"))
                for _ in range(2)
            )
            self.assertEqual(a, b)
            self.assertNotEqual(
                a, play("base", "mix", "HLT", v, e, random.Random("other"))
            )

    def test_damage_only_keeps_clocks(self):
        e = d.Scene("stress", 1, 1560, 0, 22.5)
        combo, posture = teams["mix"]
        g, f, _ = d.party("base", combo)
        first = []
        for phase in (False, True):
            ledger = []
            fight(
                g,
                e,
                posture=posture,
                roles="HLT",
                factor=f,
                ledger=ledger,
                rng=random.Random("clock"),
                phase=phase,
            )
            first.append(sorted({i: t for t, i, *_ in reversed(ledger)}.items()))
        self.assertEqual(first[0], [(i, x.period) for i, x in enumerate(g)])
        self.assertNotEqual(first[1], first[0])


if __name__ == "__main__":
    unittest.main()
