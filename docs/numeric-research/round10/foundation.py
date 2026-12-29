"""R10. Raw units per point, no display-scale numbers in combat."""

from dataclasses import dataclass, replace
from itertools import product
import math

D, H = 16, 176


def relative(level, floor):
    if type(level) != int or type(floor) != int or min(level, floor) < 1:
        raise ValueError
    n = abs(level - floor)
    k = 1 + 999 * (n / (31968 + n))
    return k if level >= floor else 1 / k


@dataclass(frozen=True)
class Shares:
    a: float = 1
    v: float = 0.8
    p: float = 0.1
    q: float = 0.1
    h: float = 0

    def __post_init__(self):
        if (
            not all(math.isfinite(x) and x >= 0 for x in vars(self).values())
            or self.v <= 0
        ):
            raise ValueError

    def total(self):
        return sum(vars(self).values())

    def m(self, f):
        if not 0 <= f <= 1:
            raise ValueError
        return self.v * (f / (self.v + 2 * self.p) + (1 - f) / (self.v + 2 * self.q))

    def ehp(self, f):
        return H * self.v / self.m(f)

    def credit(self):
        return min(self.m(1), self.m(0))

    def scaled(self, k):
        return Shares(**{key: x * k for key, x in vars(self).items()})

    def heal(self, raw, missing):
        if min(raw, missing) < 0:
            raise ValueError
        return min(missing, raw * self.credit())


def phase1():
    rows = []
    for a, allocation, f in product([0.75, 1, 1.25], [0, 0.5, 1], [0, 0.5, 1]):
        s = Shares(
            a,
            0.8 * (2 - a),
            0.2 * (2 - a) * allocation,
            0.2 * (2 - a) * (1 - allocation),
        )
        assert math.isclose(s.total(), 2)
        hp = H * s.v
        phys = s.v / (s.v + 2 * s.p)
        magic = s.v / (s.v + 2 * s.q)
        assert math.isclose(s.ehp(f) * (f * phys + (1 - f) * magic), hp)
        assert s.heal(60, 1000) / s.m(f) <= 60 + 1e-10 and s.heal(60, 1) == 1
        if f == 0.5:
            assert s.ehp(f) <= H * (2 - a) + 1e-10
            assert D * a * s.ehp(f) <= D * H + 1e-10
            assert math.isclose(s.ehp(f), H * (2 - a)) == (allocation == 0.5)
        rows.append(
            dict(
                attack=a,
                p_share=allocation,
                physical_mix=f,
                ehp=s.ehp(f),
                seconds=s.ehp(f) / 30,
                work=D * a * s.ehp(f) / 30,
                heal60=s.heal(60, 1000),
            )
        )
    for x, y in product([1, 30, 900, 1700, 10**6, 10**3000], repeat=2):
        z = relative(x, y)
        assert 0.001 <= z <= 1000 and math.isclose(z * relative(y, x), 1)
        assert (x == y) == (z == 1)
    return rows
