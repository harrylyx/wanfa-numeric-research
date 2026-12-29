"""One event clock for instrumented targets, physical loadouts and farming."""

from foundation import *


@dataclass(frozen=True)
class Actor:
    uid: int
    base: Shares = Shares()
    period: int = 1500
    node: str = ""
    rank: int = 0

    def __post_init__(self):
        if (
            self.period < 500
            or type(self.period) != int
            or self.node not in ("", "M", "K", "S")
            or self.rank not in (0, 2, 4)
            or bool(self.rank) != bool(self.node)
        ):
            raise ValueError


@dataclass(frozen=True)
class Scene:
    name: str = "plain"
    count: int = 1
    hp: float = 780
    armor: float = 0
    incoming: float = 12
    mix: float = 0.5

    def __post_init__(self):
        if (
            self.count not in (1, 2, 3)
            or self.hp <= 0
            or min(self.armor, self.incoming) < 0
            or not 0 <= self.mix <= 1
        ):
            raise ValueError


ALLY = (
    Actor(1, Shares(1.1, 0.72, 0.09, 0.09), 1800),
    Actor(2, Shares(0.9, 0.88, 0.11, 0.11), 2000),
)
BASE = (Actor(0), *ALLY)


def fight(actors, scene, pet=True, pet_scale=1, trace=None):
    if not 1 <= len(actors) <= 3 or len({x.uid for x in actors}) != len(actors):
        raise ValueError
    cap = [H * x.base.v for x in actors]
    health = cap[:]
    clock = [x.period for x in actors]
    enemy = [scene.hp] * scene.count
    charges = [x.rank if x.node == "S" else 0 for x in actors]
    treatment = [x.base.h * H for x in actors]
    hurt = [False] * len(actors)
    damage = [0.0] * 4
    procs = [0] * len(actors)
    shield = [0.0] * len(actors)
    turns = [0] * len(actors)
    died = [None] * len(actors)
    doctor = absorbed = 0.0
    t = 0
    pulse = 2000
    spirit = 4000 if pet else math.inf

    def hit(i, j, raw, pen=0):
        value = min(enemy[j], raw * 45 / (45 + scene.armor * (1 - pen)))
        enemy[j] -= value
        if enemy[j] < 1e-9:
            enemy[j] = 0
        damage[i] += value

    def targets():
        return [j for j, hp in enumerate(enemy) if hp > 0]

    while t < 70000 and any(health) and any(enemy):
        t = min(*clock, spirit, pulse, 70000)
        for i, a in enumerate(actors):
            if clock[i] != t or not any(enemy):
                continue
            clock[i] += a.period
            turns[i] += 1
            live = [j for j, hp in enumerate(health) if hp]
            w = min(live, key=lambda j: health[j] / cap[j])
            if treatment[i] > 1e-8 and health[w] <= 0.7 * cap[w]:
                amount = min(treatment[i], D * a.base.a * a.period / 1000)
                treatment[i] -= amount
                restored = actors[w].base.heal(amount, cap[w] - health[w])
                health[w] += restored
                doctor += restored
                continue
            js = targets()
            raw = D * a.base.a * a.period / 1000
            pen = 0
            if a.node == "K" and scene.armor:
                pen = 0.2 * a.rank
                procs[i] += 1
            if a.node == "S" and hurt[i] and charges[i]:
                charges[i] -= 1
                shield[i] += 0.08 * H * a.base.credit()
                hurt[i] = False
                procs[i] += 1
            hit(i, js[0], raw, pen)
            if a.node == "M" and turns[i] % 2 == 0 and len(js) > 1:
                for j in js[1:]:
                    hit(i, j, raw * (0.55 if a.rank == 2 else 0.9))
                procs[i] += 1
        if t == spirit and any(enemy):
            spirit += 4000
            hit(3, targets()[0], 16 * pet_scale)
        if t == pulse and any(enemy):
            pulse += 2000
            weights = [x if hp else 0 for x, hp in zip((0.6, 0.25, 0.15), health)]
            for i, (w, a) in enumerate(zip(weights, actors)):
                if not w:
                    continue
                d = scene.incoming * 2 * w / sum(weights) * a.base.m(scene.mix)
                hurt[i] |= d > 0
                used = min(d, shield[i])
                shield[i] -= used
                absorbed += used
                health[i] = max(0, health[i] - (d - used))
                if health[i] < 1e-9:
                    health[i] = 0
                    died[i] = t
                    clock[i] = math.inf
        if trace is not None:
            trace.append((t, health[:], enemy[:], shield[:]))
    assert math.isclose(sum(damage) + sum(enemy), scene.hp * scene.count, abs_tol=1e-6)
    return dict(
        win=int(not any(enemy)),
        ms=t,
        first_death_ms=min((x for x in died if x), default=None),
        alive=sum(bool(x) for x in health),
        person_s=sum((x or t) for x in died) / 1000,
        removed=1 - sum(enemy) / (scene.hp * scene.count),
        lead_hp=health[0],
        lead_actions=turns[0],
        proc=procs[0],
        lead_damage=damage[0],
        pet_damage=damage[3],
        absorbed=absorbed,
        healed=doctor,
        rate=3600000 / (t + 3000) if not any(enemy) else 0,
    )


def phase2():
    rows = []
    for level in (1, 30, 900, 1700, 10**6):
        for delta in (0, 5, 15):
            z = relative(level, level + delta)
            squad = tuple(replace(a, base=a.base.scaled(z)) for a in BASE)
            for label, g, pet in [
                ("team", squad, True),
                ("no1", squad[:1] + squad[2:], True),
                ("no2", squad[:2], True),
                ("noPet", squad, False),
                ("swap", squad[::-1], True),
            ]:
                result = fight(g, Scene(), pet, z)
                rows.append(dict(level=level, delta=delta, case=label, **result))
            arm, *others = rows[-5:]
            if not delta:
                assert arm["win"] and 10000 <= arm["ms"] <= 35000
                assert all(x["rate"] < arm["rate"] for x in others[:3])
                assert arm["lead_hp"] != others[3]["lead_hp"]
                assert arm["ms"] == rows[0]["ms"]
    for n in (1, 2, 4, 11, 32):
        r = fight(BASE[:1], Scene(hp=24 * n, incoming=0), False)
        assert r["win"] and r["ms"] == 1500 * n
    for incoming in (4, 12, 22, 30, 44):
        r = fight(BASE[:1], Scene(hp=10000, incoming=incoming), False)
        assert r["first_death_ms"] == 2000 * math.ceil(H / (2 * incoming))
    assert fight(BASE[:1], Scene(hp=96, incoming=30), False)["win"]
    medic = Actor(0, Shares(0.8, 0.8, 0.1, 0.1, 0.2))
    test = fight((medic,), Scene(hp=5000, incoming=18), False)
    assert 0 < test["healed"] <= H * 0.2 * medic.base.credit() + 1e-8
    return rows
