"""R12 instrumented R11 encounter. Budget inputs are resolved before combat."""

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


POSTURES = ("0", "1", "2", "12")


def shares(posture, health, sizes=(1, 1, 1)):
    if posture not in POSTURES or len(health) != 3 or not any(health):
        raise ValueError
    w = [x if h else 0 for x, h in zip((0.6, 0.25, 0.15), health)]
    if posture != "0" and health[0]:
        members = [0] + [int(i) for i in posture if health[int(i)]]
        per_unit = sum(w[i] for i in members) / sum(sizes[i] for i in members)
        for i in members:
            w[i] = per_unit * sizes[i]
    total = sum(w)
    return tuple(x / total for x in w)


def penalty(posture, sizes=(1, 1, 1)):
    dst = shares(posture, [1, 1, 1], sizes)
    return tuple(max(0, x - y) for x, y in zip(dst, (0.6, 0.25, 0.15)))


def fight(
    actors,
    scene,
    pet=True,
    pet_scale=1,
    trace=None,
    factor=None,
    silent=(),
    posture="0",
    pay=True,
    cover=True,
):
    if not 1 <= len(actors) <= 3 or len({x.uid for x in actors}) != len(actors):
        raise ValueError
    assert len(actors) == 3 and factor is not None
    sizes = [a.base.ehp(0.5) for a in actors]
    tax = penalty(posture, sizes) if pay else (0, 0, 0)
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
            raw = (
                0 if a.uid in silent else D * a.base.a * (1 - tax[i]) * a.period / 1000
            )
            pen = 0
            if a.node == "K" and scene.armor:
                pen = factor[i].pierce
                procs[i] += 1
            if a.node == "S" and hurt[i] and charges[i]:
                charges[i] -= 1
                shield[i] += (
                    0.08
                    * H
                    * a.base.credit()
                    * factor[i].shields[a.rank - charges[i] - 1]
                )
                hurt[i] = False
                procs[i] += 1
            hit(i, js[0], raw, pen)
            if a.node == "M" and turns[i] % 2 == 0 and len(js) > 1:
                for j in js[1:]:
                    hit(i, j, raw * factor[i].splash)
                procs[i] += 1
        if t == spirit and any(enemy):
            spirit += 4000
            hit(3, targets()[0], 16 * pet_scale)
        if t == pulse and any(enemy):
            pulse += 2000
            weights = shares(posture if cover else "0", health, sizes)
            for i, (w, a) in enumerate(zip(weights, actors)):
                if not w:
                    continue
                d = scene.incoming * 2 * w * a.base.m(scene.mix)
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
        damage=tuple(damage),
        triggers=tuple(procs),
        deaths=tuple(died),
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
