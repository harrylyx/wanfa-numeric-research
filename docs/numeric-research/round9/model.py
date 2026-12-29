"""R9. Immutable builds. All methods take local levels, never a world-space attack."""

from dataclasses import dataclass, replace
from functools import lru_cache
import math, random, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
VAR = json.loads((ROOT / "candidate.json").read_text())["variant"]
PLAN = json.loads((ROOT / "gates.json").read_text())
P = json.loads((ROOT / "baseline.json").read_text())
G = P["gear"]
ROLES = PLAN["roles"]
PETS = ("none", "bird", "turtle", "fox", "wood", "fire")
KEYS = (
    "attack",
    "hp",
    "armor",
    "res",
    "crit",
    "haste",
    "pen",
    "shield",
    "heal",
    "dot",
    "summon",
)
POOLS = (
    (0, 4, 5, 6),
    (1, 2, 3, 7),
    (0, 1, 4, 3),
    (1, 8, 2, 5),
    (0, 9, 10, 4),
    (0, 1, 6, 7, 8, 3),
)
BASE = (0, 2, 1, 1, 0, 3)
PROFILES = {
    "offense": (0, 4, 6, 5, 9, 10),
    "defense": (2, 3, 1, 7),
    "sustain": (8, 7, 1, 5),
    "trigger": (5, 9, 10, 4, 6),
}
PREF = (
    (0, 4, 5, 6),
    (0, 5, 6, 4),
    (9, 0, 5, 3),
    (1, 2, 7, 3),
    (10, 0, 5, 1),
    (8, 1, 5, 3),
    (5, 0, 1, 6),
)
EFFECTS = "ABDEF"
ATTACK_SHARE = (1.08, 1.1, 1.03, 0.78, 1.03, 0.90, 1)
BASE_DPS, BASE_EHP = 16.0, 176.0
FORGE = json.loads((ROOT / "candidate.json").read_text())["forge"]


def mitigation(ar, r):
    return 0.5 * (max(0.2, 45 / (45 + ar)) + max(0.2, 45 / (45 + r)))


def allocation(role):
    x = ATTACK_SHARE[role]
    y = 2 - x
    bank = 0.20 * y if role == 3 else 0.0
    return x, y - bank, bank


def boost(level):
    # First paid step costs and grants three legacy first-step point increments.
    return (
        1
        + 0.15 * math.log1p(level)
        + (0.30 * math.log(2) if level and FORGE == "step" else 0)
    )


def scale(x, y):
    """1 at parity, local slope 1/32. Reciprocal, positive, asymptote 1000 by design."""
    if not isinstance(x, int) or not isinstance(y, int) or min(x, y) < 1:
        raise ValueError("invalid level")
    d = abs(x - y)
    z = 1 + 999 * (d / (31968 + d))
    return z if x >= y else 1 / z


@dataclass(frozen=True, slots=True)
class Item:
    uid: int
    slot: int
    level: int
    q: int
    aff: tuple  # (stat, tier, micro share of unreserved full budget)
    tag: str = ""
    enh: int = 0
    refit: bool = False
    locked: bool = False

    def check(self):
        assert (
            self.uid > 0
            and 0 <= self.slot < 6
            and 0 <= self.q <= 4
            and self.level >= 1
            and self.enh >= 0
        )
        assert len(self.aff) == G["affix_counts"][self.q] - int(self.refit)
        assert len({x[0] for x in self.aff}) == len(self.aff)
        assert not self.tag or self.tag in tuple(EFFECTS) and self.q >= 3
        assert all(
            k in POOLS[self.slot]
            and 1 <= t <= 5
            and 0 < p <= (420000 if self.refit else 560000 // len(self.aff) + 1)
            for k, t, p in self.aff
        )
        assert sum(p for _, _, p in self.aff) <= 560000
        return self


def item(uid, slot, lv, q, keys, tag="", rng=None):
    aff = []
    for k in keys:
        tier = rng.choices(range(1, 6), G["tier_probs"])[0] if rng else 3
        roll = rng.uniform(0.9, 1) if rng else 0.95
        share = int(560000 * G["tier_values"][tier - 1] * roll / len(keys))
        aff.append((k, tier, share))
    return Item(uid, slot, lv, q, tuple(sorted(aff)), tag).check()


def roll(rng, uid, lv, slot=None, q=None, tag=None, boss=False, low=False):
    if slot is None:
        slot = rng.randrange(6)
    if q is None:
        weights = G["boss_quality_probs" if boss else "base_quality_probs"].copy()
        d = 0.10 * (1 - math.exp(-min(lv - 1, 100000) / 150))
        weights[0] -= d
        for j, x in enumerate((0.6, 0.3, 0.1), 2):
            weights[j] += x * d
        if low:
            for j in (3, 4):
                weights[0] += weights[j] * 0.25
                weights[j] *= 0.75
        q = rng.choices(range(5), weights)[0]
    if q < 3:
        tag = ""
    elif tag is None:
        tag = rng.choice(EFFECTS)
    return item(
        uid, slot, lv, q, rng.sample(POOLS[slot], G["affix_counts"][q]), tag, rng
    )


def scatter(i):
    # Reversible deactivation is represented by the active slots in build(); this
    # physical form is also craftable without a mechanism.
    return replace(i, tag="").check()


def refit(i, key):
    if i.refit or i.q < 2 or key not in POOLS[i.slot]:
        return None
    a = sorted(i.aff, key=lambda x: (x[0] != key, x[2]))
    p = a[0][2] + a[1][2]
    if p > 420000:
        return None
    j = replace(
        i, refit=True, aff=tuple(sorted(a[2:] + [(key, max(a[0][1], a[1][1]), p)]))
    ).check()
    assert sum(x[2] for x in i.aff) == sum(x[2] for x in j.aff)
    return j


def kit(role, pos, level=30, q=1, tag="", form=0, profile=""):
    items = []
    for s in range(6):
        quality = (3 if form == 1 else 4) if s < form else q
        pref = PROFILES[profile] if profile else PREF[role]
        keys = sorted(POOLS[s], key=lambda k: pref.index(k) if k in pref else 99)[
            : G["affix_counts"][quality]
        ]
        items.append(
            item(1 + 6 * pos + s, s, level, quality, keys, tag if s < form else "")
        )
    return tuple(items)


@dataclass(frozen=True, slots=True)
class Fighter:
    id: int
    role: int
    hp: float
    atk: float
    armor: float
    res: float
    crit: float
    period: int
    pen: float
    shield: float
    heal: float
    dot: float
    summon: float
    effect: str
    tier: int
    relative: float = 1.0
    bank: float = 0.0


# One activated mechanism per hero. Unused pieces retain 100% normal budget.
def node(gear, want=None):
    opts = []
    for k in EFFECTS:
        if want is not None and k != want:
            continue
        myth = [i.slot for i in gear if i.tag == k and i.q == 4]
        legend = [i.slot for i in gear if i.tag == k and i.q == 3]
        n = 4 if len(myth) >= 4 else 2 if len(myth) >= 2 else int(bool(legend))
        if n:
            opts.append((n, k, tuple((legend if n == 1 else myth)[:n])))
    return max(opts, default=(0, "", ()))


CONV = (1, 1.25, 1.85, 2.0, 1.45, 1.55, 1, 2.45, 1, 1.45, 1.45)


def ratings(gear, anchor, paid, conv=None):
    if conv is None:
        conv = (
            CONV
            if VAR == "S"
            else (1.35, 1.8, 1.85, 2, 2.15, 1.55, 1.4, 2.45, 1, 1.45, 2.5)
        )
    v = [0.0] * 11
    for i in gear:
        b = (
            G["budget_by_slot"][i.slot]
            * G["quality_mult"][i.q]
            * scale(i.level, anchor)
            * boost(i.enh)
        )
        if i.slot in paid:
            b *= 1 - G["mechanic_reserve"][i.q]
        v[BASE[i.slot]] += 0.44 * b
        for k, _, parts in i.aff:
            v[k] += parts * 0.000001 * b * conv[k]
    return v


def hero(id, role, gear, level, anchor, stars=0, want=None, off=False, conv=None):
    assert 0 <= stars <= 5 and tuple(x.slot for x in gear) == tuple(range(6))
    n, e, paid = node(gear, want)
    a, h, ar, r, c, s, p, b, m, d, u = ratings(gear, anchor, paid, conv)
    base = P["classes"][ROLES[role]]
    z = scale(level, anchor)
    ap = base["atk"] * z
    bh = base["hp"] * z
    bank = 0.0
    if VAR in ("B", "R"):
        power, vitality, bank = allocation(role)
        ap = BASE_DPS * power * base["period"] * z / (1 + 0.08 * 0.9425)
        bh = BASE_EHP * vitality * mitigation(base["armor"] * z, base["res"] * z) * z
        bank *= BASE_EHP * z
    a += 0.5 * stars * z
    h += 1.5 * stars * z
    return Fighter(
        id,
        role,
        bh + 5 * h,
        ap + 1.2 * a,
        base["armor"] * z + ar,
        base["res"] * z + r,
        0.08 + 0.72 * c / (12 + c),
        round(1e6 * base["period"] / (1 + 0.7 * s / (22 + s))),
        3.15 * p,
        0.9 * b / (22 + b),
        ap + 0.6 * a + 2.835 * m,
        ap + 0.6 * a + 2.625 * d,
        ap + 0.6 * a + 2.625 * u,
        "" if off else e,
        0 if off else n,
        z,
        bank,
    )


def team(code, gear=None, level=30, anchor=None, q=1, **kwargs):
    roles = tuple(map(int, code))
    if gear is None:
        gear = tuple(kit(r, i, level, q) for i, r in enumerate(roles))
    assert len(gear) == 3 and len({x.uid for g in gear for x in g}) == 18
    return tuple(
        hero(i, r, gear[i], level, anchor or level, **kwargs)
        for i, r in enumerate(roles)
    )
