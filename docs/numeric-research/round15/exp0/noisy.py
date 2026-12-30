"""R14 engine plus the two noise sources MODEL_SPEC already requires. See engine.diff.

rng=None keeps every R14 result bit-identical; otherwise each actor, the pet and
the enemy pulse start at a uniform random phase and every hit or pulse share is
scaled by U(0.92, 1.08).
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "round14"))
from policy import select  # also puts the R13 → R11 folders that hold arena on sys.path

# isort: split
from arena import D, H, math, penalty, shares


def fight(
    actors,
    scene,
    pet=True,
    pet_scale=1,
    trace=None,
    factor=None,
    roles="---",
    posture="0",
    ledger=None,
    policy="AF",
    rng=None,
    phase=True,
):
    def noise():
        return 1 if rng is None else rng.uniform(0.92, 1.08)

    def start(period):
        return rng.randint(1, period) if rng is not None and phase else period

    if not 1 <= len(actors) <= 3 or len({x.uid for x in actors}) != len(actors):
        raise ValueError
    assert len(actors) == 3 and factor is not None
    if (
        len(roles) != 3
        or any(x not in "-LTH" for x in roles)
        or any(a.base.h for a in actors)
    ):
        raise ValueError
    stats = Counter()
    temp = [0.0] * 3
    sizes = [a.base.ehp(0.5) for a in actors]
    tax = penalty(posture, sizes)
    cap = [H * x.base.v for x in actors]
    health = cap[:]
    clock = [start(x.period) for x in actors]
    enemy = [scene.hp] * scene.count
    charges = [x.rank if x.node == "S" else 0 for x in actors]
    hurt = [False] * len(actors)
    damage = [0.0] * 4
    procs = [0] * len(actors)
    shield = [0.0] * len(actors)
    turns = [0] * len(actors)
    died: list[int | None] = [None] * len(actors)
    doctor = absorbed = 0.0
    t = 0
    pulse = start(2000)
    spirit = start(4000) if pet else math.inf

    def hit(i, j, raw, pen=0):
        value = min(enemy[j], raw * 45 / (45 + scene.armor * (1 - pen)))
        enemy[j] -= value
        if enemy[j] < 1e-9:
            enemy[j] = 0
        damage[i] += value
        stats["overkill"] += raw * 45 / (45 + scene.armor * (1 - pen)) - value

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
            js = targets()
            U = D * a.base.a * (1 - tax[i]) * a.period / 1000
            raw = U
            ability = "-"
            side = 0
            spent = 0
            if turns[i] % 3 == 0:
                if roles[i] == "L" and len(js) > 1:
                    ability = "L"
                    raw = U / len(js)
                    side = raw * (len(js) - 1)
                elif roles[i] == "T" and health[i] < cap[i]:
                    ability = "T"
                    raw = spent = U / 2
                    assert temp[i] == 0
                    temp[i] = spent * a.base.credit()
                elif (
                    roles[i] == "H"
                    and (
                        w := select(
                            policy,
                            actors,
                            health,
                            cap,
                            shield,
                            temp,
                            scene,
                            posture,
                            sizes,
                            U / 2,
                        )
                    )
                    is not None
                ):
                    ability = "H"
                    raw = spent = U / 2
                    restored = actors[w].base.heal(spent, cap[w] - health[w])
                    health[w] += restored
                    doctor += restored
                    stats["heal_credit"] += restored / actors[w].base.m(scene.mix)
            assert math.isclose(raw + spent + side, U)
            stats["actions"] += 1
            stats["budget"] += U
            stats["direct"] += raw
            stats["split"] += side
            stats["spent" + ability] += spent
            stats[ability] += 1
            if ledger is not None:
                ledger.append(
                    (t, i, ability, U, raw, side, spent, w if ability == "H" else None)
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
            hit(i, js[0], raw * noise(), pen)
            if side:
                for j in js[1:]:
                    hit(i, j, raw * noise())
            if a.node == "M" and turns[i] % 2 == 0 and len(js) > 1:
                for j in js[1:]:
                    hit(i, j, raw * factor[i].splash * noise())
                procs[i] += 1
        if t == spirit and any(enemy):
            spirit += 4000
            hit(3, targets()[0], 16 * pet_scale * noise())
        if t == pulse and any(enemy):
            pulse += 2000
            weights = shares(posture, health, sizes)
            for i, (w, a) in enumerate(zip(weights, actors)):
                if not w:
                    continue
                d = scene.incoming * 2 * w * a.base.m(scene.mix) * noise()
                hurt[i] |= d > 0
                used = min(d, shield[i])
                shield[i] -= used
                absorbed += used
                blocked = min(d - used, temp[i])
                stats["block_credit"] += blocked / a.base.m(scene.mix)
                temp[i] = 0
                health[i] = max(0, health[i] - (d - used - blocked))
                if health[i] < 1e-9:
                    health[i] = 0
                    died[i] = t
                    clock[i] = math.inf
        if trace is not None:
            trace.append((t, health[:], enemy[:], shield[:]))
    assert math.isclose(sum(damage) + sum(enemy), scene.hp * scene.count, abs_tol=1e-6)
    assert (
        sum(procs) <= stats["actions"]
        and stats["T"] + stats["L"] + stats["H"] <= stats["actions"]
    )
    assert stats["block_credit"] <= stats["spentT"] + 1e-8
    assert stats["heal_credit"] <= stats["spentH"] + 1e-8
    return {
        "stats": stats,
        "win": int(not any(enemy)),
        "damage": tuple(damage),
        "triggers": tuple(procs),
        "deaths": tuple(died),
        "ms": t,
        "first_death_ms": min((x for x in died if x), default=None),
        "alive": sum(bool(x) for x in health),
        "person_s": sum((x or t) for x in died) / 1000,
        "removed": 1 - sum(enemy) / (scene.hp * scene.count),
        "lead_hp": health[0],
        "lead_actions": turns[0],
        "proc": procs[0],
        "lead_damage": damage[0],
        "pet_damage": damage[3],
        "absorbed": absorbed,
        "healed": doctor,
        "rate": 3600000 / (t + 3000) if not any(enemy) else 0,
    }
