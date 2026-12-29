from clockwork import *

B = (12, 12, 9, 9, 9, 9)
FIX = "AVVVAV"
PATTERNS = ["".join(x) for x in product("AV", repeat=6)]


@dataclass(frozen=True)
class Item:
    uid: int
    slot: int
    level: int
    aff: str
    tag: str = ""

    def __post_init__(self):
        if (
            self.uid < 1
            or self.level < 1
            or self.slot not in range(6)
            or self.aff not in ("A", "V")
            or self.tag not in ("", "M", "K", "S")
        ):
            raise ValueError


def make(pattern, tag="", count=0, lv=30):
    if pattern not in PATTERNS or count not in range(5) or bool(tag) != bool(count):
        raise ValueError
    return tuple(
        Item(i + 1 + 6 * int(i < count), i, lv, x, tag if i < count else "")
        for i, x in enumerate(pattern)
    )


def build(items, mode="on", level=30, floor=30, wearer=0):
    if (
        mode not in ("on", "mute", "refund")
        or len(items) != 6
        or {i.slot for i in items} != set(range(6))
        or len({i.uid for i in items}) != 6
    ):
        raise ValueError
    tags = {x.tag for x in items if x.tag}
    if len(tags) > 1:
        raise ValueError
    tag = next(iter(tags), "")
    slots = sorted(x.slot for x in items if x.tag)
    k = 0 if mode == "refund" else 4 if len(slots) >= 4 else 2 if len(slots) >= 2 else 0
    z = relative(level, floor)
    squad = [replace(x, base=x.base.scaled(z)) for x in BASE]
    old = squad[wearer]
    a = v = fee = budget = 0
    for x in sorted(items, key=lambda item: item.slot):
        b = B[x.slot] * relative(x.level, floor) / 100
        budget += b
        charge = b * 0.24 if x.slot in slots[:k] else 0
        fee += charge
        for stat, f in [(FIX[x.slot], 0.44), (x.aff, 0.56)]:
            if stat == "A":
                a += (b - charge) * f
            else:
                v += (b - charge) * f
    s = replace(old.base, a=old.base.a + a, v=old.base.v + v)
    assert math.isclose(s.total() + fee, old.base.total() + budget)
    active = k if mode == "on" else 0
    squad[wearer] = replace(old, base=s, node=tag if active else "", rank=active)
    return tuple(squad), fee


def phase4():
    rows = []
    curves = []
    for p in PATTERNS:
        plain, _ = build(make(p))
        for tag in "MKS":
            for n in range(5):
                g = make(p, tag if n else "", n)
                on, cost = build(g)
                mute, paid = build(g, "mute")
                back, refund = build(g, "refund")
                assert back == plain and refund == 0 and paid == cost
                assert on[0].base == mute[0].base and mute[0].rank == 0
                assert math.isclose(cost, [0, 0, 0.0576, 0.0576, 0.1008][n])
                if n < 2:
                    assert on == back
                if n == 3:
                    assert on == build(make(p, tag, 2))[0]
                if n == 4:
                    for i in (1, 2):
                        other, _ = build(g, wearer=i)
                        assert other[i].node == tag and not other[0].rank
                r = fight(on, Scene())
                rows.append(
                    dict(
                        pattern=p,
                        tag=tag,
                        count=n,
                        rank=on[0].rank,
                        fee=cost,
                        a=on[0].base.a,
                        v=on[0].base.v,
                        **r,
                    )
                )
        for j, x in enumerate(p):
            if x != "V":
                continue
            q = p[:j] + "A" + p[j + 1 :]
            b = build(make(q))[0]
            delta = b[0].base.a - plain[0].base.a
            assert math.isclose(delta, B[j] * 0.0056) and math.isclose(
                plain[0].base.v - b[0].base.v, delta
            )
            u, w = fight(plain, Scene()), fight(b, Scene())
            curves.append(
                dict(
                    origin=p,
                    slot=j,
                    result=q,
                    points=delta,
                    dps_gain=D * delta,
                    hp_loss=H * delta,
                    from_ms=u["ms"],
                    to_ms=w["ms"],
                    rate_delta=w["rate"] / u["rate"] - 1,
                )
            )
    return dict(loadout=rows, swaps=curves)
