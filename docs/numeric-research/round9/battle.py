"""Integer microsecond encounter. A frozen encounter can be replayed to any cursor."""

from model import Fighter
import model
import math
from typing import NamedTuple
from functools import lru_cache

# hp, attack, armor, res, period, behaviour; no team-dependent adjustment.
ENEMY = {
    "melee": ((480, 31, 15, 10, 18, "hit"),),
    "pack": ((205, 14, 10, 10, 21, "pack"),) * 3,
    "armor": ((560, 28, 65, 10, 20, "hit"),),
    "burst": ((590, 34, 18, 15, 25, "burst"),),
    "plague": ((480, 28, 18, 25, 19, "sick"), (180, 10, 12, 14, 25, "flank")),
    "ward": ((530, 29, 10, 65, 20, "magic"),),
    "healer": ((360, 25, 12, 12, 18, "hit"), (240, 13, 10, 10, 22, "heal")),
    "flank": ((520, 28, 14, 17, 20, "flank"), (160, 9, 9, 13, 21, "purge")),
    "rot": (
        (260, 17, 24, 28, 20, "sick"),
        (200, 14, 40, 15, 22, "hit"),
        (170, 10, 12, 16, 25, "flank"),
    ),
}
ENEMY.update(
    {
        "ward2": ((510, 27, 14, 61, 21, "magic"),),
        "healer2": ((330, 24, 16, 14, 19, "hit"), (220, 12, 12, 12, 23, "heal")),
        "rot2": (
            (245, 16, 20, 25, 22, "sick"),
            (192, 13, 38, 15, 23, "hit"),
            (158, 10, 12, 16, 26, "flank"),
        ),
        "flank2": ((475, 27, 16, 16, 21, "flank"), (172, 10, 10, 15, 22, "purge")),
    }
)
ENEMY.update(
    {
        "ward3": ((535, 30, 13, 68, 20, "magic"),),
        "healer3": ((350, 26, 18, 14, 18, "hit"), (238, 14, 12, 14, 22, "heal")),
        "rot3": (
            (250, 17, 22, 25, 20, "sick"),
            (202, 14, 35, 16, 22, "hit"),
            (165, 11, 11, 14, 25, "flank"),
        ),
        "flank3": ((498, 29, 15, 16, 20, "flank"), (185, 10, 12, 15, 21, "purge")),
    }
)
ENEMY.update(
    {
        "ward8": ((524, 29, 12, 66, 20, "magic"),),
        "flank8": ((493, 27, 15, 16, 20, "flank"), (178, 10, 11, 15, 22, "purge")),
        "rot8": (
            (251, 16, 22, 25, 21, "sick"),
            (198, 14, 38, 15, 23, "hit"),
            (164, 10, 12, 16, 25, "flank"),
        ),
        "healer8": ((343, 25, 14, 15, 19, "hit"), (224, 12, 11, 13, 23, "heal")),
    }
)


# Reserved templates, not used by development.
ENEMY.update(
    {
        k + "9": tuple(
            (hp + 3, at, ar + 1, res, per, mode)
            for hp, at, ar, res, per, mode in ENEMY[k + "8"]
        )
        for k in ("ward", "flank", "rot", "healer")
    }
)


class Tree:
    """An atomic event includes direct payload plus status writes. Timers link back by cause."""

    __slots__ = ("out", "seq", "root", "count", "maxroot", "peak", "time", "n")

    def __init__(self, out):
        self.out = out
        self.seq = self.root = self.count = self.maxroot = self.peak = self.time = (
            self.n
        ) = 0

    def start(self, t, kind, source, cause=0):
        assert 0 <= cause <= self.seq
        self.root = self.seq + 1
        self.count = 0
        return self.send(t, kind, source, 0, cause)

    def child(self, t, kind, source):
        assert self.root and self.time == t and self.count < 3
        self.count += 1
        self.maxroot = max(self.maxroot, self.count)
        return self.send(t, kind, source, self.root, 0)

    def send(self, t, kind, source, parent, cause):
        if self.time != t:
            assert t > self.time
            self.n = 0
            self.time = t
        self.n += 1
        assert self.n <= 128
        self.peak = max(self.peak, self.n)
        self.seq += 1
        if self.out is not None:
            self.out.append((t, "event", self.seq, parent, cause, kind, source))
        return self.seq


U = 1000000
LIMIT = 70 * U
REST = 3 * U
INF = 10**12


class Result(NamedTuple):
    win: int
    us: int
    hp: float
    alive: float
    healed: float
    guards: int
    actions: int
    triggers: str
    opportunities: str
    procs: int
    pet_damage: float
    pet_heal: float
    pet_shield: float
    max_children: int
    max_events: int
    failure: str
    enemy_hp: float


def uniform(seed, addr):
    # bijective 32-bit mixer for gameplay, address = source/root/target/ordinal
    x = (seed * 0x9E3779B9 + addr) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x7FEB352D) & 0xFFFFFFFF
    x = ((x ^ (x >> 15)) * 0x846CA68B) & 0xFFFFFFFF
    return (x ^ (x >> 16)) / 4294967296


@lru_cache(8192)
def defenses(party, kind):
    return tuple(
        tuple(
            (45 / (45 + max(0, e[2] - a.pen)), 45 / (45 + max(0, e[3] - a.pen)))
            for e in ENEMY[kind]
        )
        for a in party
    )


def fight(
    party,
    kind,
    seed,
    pressure,
    cfg,
    pet="none",
    guard=True,
    rescue=False,
    rank=0,
    pet_scale=1.0,
    trace=None,
    switches=(True, True, True, True),
):
    """cfg: enemy direct, sweep, optional common defense fraction, crit multiplier."""
    tree = Tree(trace)
    redesign = model.VAR != "S"
    budget = model.VAR in ("B", "R")
    reactive = model.VAR == "R"
    mitigate, sustain, limit, emergency = switches
    wounds = limit and (budget or model.VAR == "W")
    emergency = emergency and model.VAR == "W"
    warning_id = 0
    ordinary = pressure == 0
    assert len({a.id for a in party}) == 3 and min(a.period for a in party) >= 500000
    enemies = ENEMY[kind]
    ne = len(enemies)
    mi = defenses(party, kind)
    hp = [a.hp for a in party]
    cap = hp.copy()
    # Equal opening protection, while shield specialists retain a separate scaling channel.
    sh = [
        cap[i] * 0.12 * ((0 if budget else 1) + a.shield) if sustain else 0
        for i, a in enumerate(party)
    ]
    arm = [max(0.2, 45 / (45 + a.armor)) for a in party]
    res = [max(0.2, 45 / (45 + a.res)) for a in party]
    eh = [x[0] * (1.75 if ordinary else 4.5) for x in enemies]
    em = eh.copy()
    atk = [x[1] * (0.72 if ordinary else 1.9 * pressure * cfg[0]) for x in enemies]
    wave = (0.22 if ordinary else 1.85 * cfg[1]) * (1.5 if kind == "burst" else 1)
    block = cfg[2] if len(cfg) > 2 else 0.45
    if not mitigate:
        block = 0
    crit_mult = cfg[3] if len(cfg) > 3 else 1.9425
    nxt = [700000, 800000, 900000]
    foe = [1400000 + 200000 * j for j in range(ne)]
    act = [0] * 3
    ea = [0] * ne
    crits = [0] * 3
    charge = [0] * 3
    mirror_ready = [0] * 3
    curse = [0] * 3
    buff = 0
    mark = [0] * ne
    shock = [0] * ne
    taunt = [0] * 3
    dots = []
    summons = []
    ill = []
    pets = 4 * U if pet != "none" else INF
    warning = 7 * U
    sweep = INF
    ndot = U
    nsum = 2 * U
    t = 0
    total_hp = total_alive = healed = pet_dmg = pet_heal = pet_shield = 0.0
    triggers = [0] * 3
    opps = [0] * 3
    guards = actions = procs = peak = children = steps = 0
    living = 3
    remaining = ne
    order = sorted(range(ne), key=lambda j: enemies[j][5] != "heal")

    reserves = [1.15 * x for x in cap]
    m = [(arm[i] + res[i]) * 0.5 for i in range(3)]
    bank = [a.bank for a in party]
    if budget:
        reserves = [
            model.BASE_EHP * 0.65 * a.relative * m[i] for i, a in enumerate(party)
        ]
    resolve = [True] * 3

    def target():
        for j in order:
            if eh[j] > 0:
                return j

    def low():
        return min((i for i in range(3) if hp[i] > 0), key=lambda i: hp[i] / cap[i])

    def gain(i, value):
        nonlocal healed
        if budget:
            value *= m[i]
        if curse[i] > t:
            value *= 0.7
        if wounds:
            value = min(value, reserves[i])
            reserves[i] -= value
        z = min(cap[i] - hp[i], value)
        hp[i] += z
        healed += z
        sh[i] = min(0.5 * cap[i], sh[i] + 0.25 * (value - z))
        return z

    def strike(i, j, amount, magic, addr=0, crit=False, ignore=0):
        nonlocal remaining, events
        assert amount >= 0 and math.isfinite(amount)
        events += 1
        mult = (
            mi[i][j][magic]
            if not ignore
            else 45 / (45 + max(0, enemies[j][2 + magic] * (1 - ignore) - party[i].pen))
        )
        if mark[j] > t:
            mult *= 1.15
        if buff > t:
            mult *= 1.13
        if addr:
            mult *= 0.92 + 0.16 * uniform(seed, addr)
        c = crit and uniform(seed, addr + 1) < party[i].crit
        if c:
            mult *= crit_mult
        damage = min(eh[j], amount * mult)
        eh[j] -= damage
        if eh[j] <= 0:
            remaining -= 1
            foe[j] = INF
        if trace is not None:
            trace.append((t, "hit", i, j, addr, damage))
        return c

    def incoming(i, d, magic, addr):
        nonlocal living, events
        events += 1
        d *= (res if magic else arm)[i] * (0.92 + 0.16 * uniform(seed, addr))
        taken = min(sh[i], d)
        sh[i] -= taken
        if taken or (reactive and party[i].effect == "D" and d > 0):
            charge[i] = min(3, charge[i] + 1)
        hp[i] = max(0.0, hp[i] - (d - taken))
        if emergency and resolve[i] and hp[i] <= 0.30 * cap[i] and hp[i] > 0:
            resolve[i] = False
            sh[i] = min(0.5 * cap[i], sh[i] + 0.16 * cap[i])
        if hp[i] == 0:
            living -= 1
            nxt[i] = INF
        if trace is not None:
            trace.append((t, "taken", i, addr, d, taken))

    while living and remaining and t < LIMIT:
        prev = t
        t = min(min(nxt), min(foe), warning, sweep, ndot, nsum, pets, LIMIT)
        assert t > prev and steps < 4096
        steps += 1
        events = 0
        total_hp += (hp[0] / cap[0] + hp[1] / cap[1] + hp[2] / cap[2]) * (t - prev)
        total_alive += living * (t - prev)
        # Every timed child is a separate non-recursive periodic root.
        if t == ndot:
            ndot += U
            if dots:
                dots = [x for x in dots if x[2] >= t and eh[x[1]] > 0]
                for i, j, end, power, cause in dots:
                    if eh[j] > 0:
                        tree.start(t, "dot_tick", (i, j), cause)
                        strike(i, j, power, 1)
            if ill:
                ill = [x for x in ill if x[1] >= t and hp[x[0]] > 0]
                for i, end, power, addr, cause in ill:
                    if hp[i] > 0:
                        tree.start(t, "sickness_tick", i, cause)
                        incoming(i, power, 1, addr + ((t // U) % 8) * 2)
        if t == nsum:
            nsum += 2 * U
            if summons:
                summons = [x for x in summons if x[1] >= t and hp[x[0]] > 0]
                for i, end, power, cause, guardian in summons:
                    if remaining:
                        tree.start(t, "summon_tick", i, cause)
                        strike(i, target(), power, 1)
        # Reserve defense at warning, independently of action phase. Charge recovery to next active.
        if t == warning and living and remaining:
            warning_id = tree.start(t, "warning", kind)
            warning = INF
            sweep = t + (1750000 if kind == "burst" else 1500000)
            if guard:
                for i, a in enumerate(party):
                    if hp[i] > 0:
                        tree.child(t, "guard", i)
                        nxt[i] += a.period // 2
                        guards += 1
                        events += 1
                        sh[i] = min(
                            0.5 * cap[i],
                            sh[i]
                            + (
                                0.10 * cap[i] * ((0 if budget else 1) + a.shield)
                                if sustain
                                else 0
                            ),
                        )
            if trace is not None:
                trace.append((t, "warning", sweep, guard))
        for i, a in enumerate(party):
            if t != nxt[i] or not remaining:
                continue
            nxt[i] += a.period
            actions += 1
            act[i] += 1
            n = act[i]
            events += 1
            j = target()
            addr = 10000000 * (i + 1) + n * 1024 + j * 32
            if trace is not None:
                trace.append((t, "root", i, n))
            tree.start(t, "action", (i, n))
            e = a.effect
            k = a.tier
            used = 0
            r = a.role
            # Each replaces a whole role action. No recursion, no free fifth node.
            proc = False
            if e == "A":
                proc = n % (2 if k == 4 else 3) == 0
            elif e == "B":
                proc = max(enemies[j][2:4]) >= 45 and n % (2 if k == 4 else 3) == 0
            elif e == "D":
                proc = charge[i] >= (1 if k >= 2 else 2) and t >= mirror_ready[i]
            elif e == "E":
                summons = [x for x in summons if x[1] > t]
                proc = n % (3 if k == 4 else 4) == 0 and (
                    sum(x[0] == i for x in summons) < 2 or k == 4
                )
            elif e == "F":
                u = low()
                urgent = rescue and k == 4
                proc = (
                    (not wounds or reserves[u] > 0)
                    and hp[u] / cap[u] < (0.72 if urgent else 0.55 if k >= 2 else 0.45)
                    and (urgent or n % (2 if k == 4 else 3) == 0)
                )
            if e:
                opps[i] += int(e != "B" or max(enemies[j][2:4]) >= 45)
            if proc:
                if trace is not None:
                    trace.append((t, "mechanism", i, n, e, k))
                triggers[i] += 1
                used = 1
                if e == "A":
                    for z in (0, 4):
                        if eh[j]:
                            tree.child(t, "double", j)
                            strike(
                                i,
                                j,
                                a.atk * (1.17 if k >= 2 else 0.96),
                                0,
                                addr + z,
                                True,
                            )
                    nxt[i] += 350000
                    used = 2
                elif e == "B":
                    tree.child(t, "break", j)
                    strike(
                        i,
                        j,
                        a.atk * (1.95 if k >= 2 else 1.72),
                        int(enemies[j][2] > enemies[j][3]),
                        addr,
                        True,
                        0.55,
                    )
                elif e == "D":
                    tree.child(t, "mirror_shield", i)
                    tree.child(t, "mirror_hit", j)
                    charge[i] -= 1 if k >= 2 else 2
                    mirror_ready[i] = t + (6 if reactive else 5) * U
                    # Convert a limited part of the counterattack action into a renewable ward.
                    sh[i] = min(
                        0.5 * cap[i],
                        sh[i]
                        + (
                            model.BASE_EHP
                            * a.relative
                            * m[i]
                            * (0.30 if k == 4 else 0.18)
                            if reactive
                            else cap[i] * (0.10 if k == 4 else 0.055)
                        )
                        * (1 + a.shield),
                    )
                    events += 1
                    used = 2
                    # Charge paid on contact. Extra counter cleaves a second living foe.
                    strike(
                        i,
                        j,
                        a.atk * ((1.55 if redesign else 2.04) if k == 4 else 1.51),
                        0,
                        addr,
                        True,
                    )
                    if redesign and not reactive and remaining:
                        side = next(
                            (b for b in range(ne) if b != j and eh[b] > 0), None
                        )
                        if side is not None:
                            tree.child(t, "ricochet", side)
                            strike(i, side, 1.85 * a.atk, 0, addr + 12, True)
                            used += 1
                elif e == "E":
                    own = [x for x in summons if x[0] == i]
                    if len(own) == 2:
                        summons.remove(min(own, key=lambda x: x[1]))
                    born = tree.child(t, "guardian", i)
                    tree.child(t, "ward", i)
                    summons.append(
                        (
                            i,
                            t + 8 * U,
                            a.summon
                            * ((0.90 if redesign else 1.13) if k >= 2 else 0.82),
                            born,
                            True,
                        )
                    )
                    # A summoned guardian consumes its owner's normal action and grants a ward.
                    sh[i] = min(0.5 * cap[i], sh[i] + 0.62 * a.summon * (1 + a.shield))
                    used = 2
                    events += 1
                    events += 1
                else:
                    tree.child(t, "rescue", u)
                    if redesign:
                        # Trade uptime for a purge. For a non-urgent rescue, retain one light strike.
                        if curse[u] > t:
                            curse[u] = t
                            ill = [x for x in ill if x[0] != u]
                            tree.child(t, "cleanse", u)
                        elif urgent and not reactive:
                            nxt[i] += a.period // 3
                        if not urgent or reactive:
                            tree.child(t, "assist", j)
                            strike(i, j, (0.68 if reactive else 0.52) * a.atk, 0, addr)
                    gain(u, a.heal * (2.12 if urgent or k == 1 else 2.4))
                    events += 1
            elif r == 0:
                crits[i] += strike(i, j, 1.12 * a.atk, 0, addr, True)
                mark[j] = max(mark[j], t + 3 * U)
                if crits[i] >= 2 and eh[j] > 0:
                    tree.child(t, "combo", j)
                    strike(i, j, 0.76 * a.atk, 0, addr + 8)
                    crits[i] = 0
                    used = 1
            elif r == 1:
                if n % 3 == 0:
                    for b in range(ne):
                        if eh[b] > 0:
                            tree.child(t, "lightning", b)
                            strike(
                                i,
                                b,
                                a.atk * (0.8 + 0.27 * shock[b]),
                                1,
                                addr - j * 32 + b * 32,
                            )
                            shock[b] = 0
                            used += 1
                else:
                    strike(i, j, 0.98 * a.atk, 1, addr, True)
                    shock[j] = min(3, shock[j] + 1)
            elif r == 2:
                strike(i, j, 0.5 * a.atk, 1, addr, True)
                dots = [x for x in dots if x[2] > t]
                if eh[j] > 0 and sum(x[1] == j for x in dots) < 10:
                    dots.append(
                        (i, j, t + 5 * U, 0.20 * a.dot, tree.child(t, "poison", j))
                    )
                    used = 1
                    events += 1
            elif r == 3:
                strike(i, j, 0.84 * a.atk, 0, addr, True)
                if budget:
                    used_bank = min(
                        bank[i], 0.09 * model.BASE_EHP * a.relative * (1 + a.shield)
                    )
                    bank[i] -= used_bank
                    sh[i] = min(0.5 * cap[i], sh[i] + used_bank * m[i])
                else:
                    sh[i] = min(0.5 * cap[i], sh[i] + 0.09 * cap[i] * (1 + a.shield))
                tree.child(t, "brace", i)
                taunt[i] = t + 2500000
                events += 1
            elif r == 4:
                strike(i, j, 0.72 * a.atk, 1, addr, True)
                summons = [x for x in summons if x[1] > t]
                if n % 2 == 0 and sum(x[0] == i for x in summons) < 2:
                    summons.append(
                        (
                            i,
                            t + 7 * U,
                            0.64 * a.summon,
                            tree.child(t, "summon", i),
                            False,
                        )
                    )
                    used = 1
                    events += 1
            elif (
                r == 5
                and hp[u := low()] < 0.78 * cap[u]
                and (not wounds or reserves[u] > 0)
            ):
                tree.child(t, "heal", u)
                gain(u, 2.05 * a.heal)
                events += 1
                used = 1
            else:
                strike(i, j, a.atk * (0.88 if r == 5 else 0.8), 1, addr, True)
                if r == 6 and n % 3 == 0:
                    tree.child(t, "formation", j)
                    buff = max(buff, t + 4 * U)
                    mark[j] = max(mark[j], t + 4 * U)
                    used = 1
                    events += 1
            children = max(children, used)
            procs += used
        if sweep == t and remaining and living:
            tree.start(t, "sweep", kind, warning_id)
            j = target()
            for i in range(3):
                if hp[i] > 0:
                    tree.child(t, "sweep_hit", i)
                    incoming(
                        i,
                        atk[j] * wave * (1 - block if guard else 1),
                        1,
                        50000000 + t // 1000 * 32 + i,
                    )
            sweep = INF
            warning = t + (7 if kind == "burst" else 6) * U
        for j, v in enumerate(enemies):
            if foe[j] != t or not living:
                continue
            foe[j] += v[4] * 100000
            ea[j] += 1
            n = ea[j]
            typ = v[5]
            addr = 60000000 + j * 1000000 + 1024 * n
            tree.start(t, "enemy", (j, n, typ))
            if typ == "heal" and n % 2 == 0:
                z = min((z for z in range(ne) if eh[z]), key=lambda z: eh[z] / em[z])
                theft = redesign and any(
                    x[4] and x[1] >= t and hp[x[0]] for x in summons
                )
                eh[z] = min(em[z], eh[z] + v[1] * (0.34 if theft else 3.4))
                events += 1
                continue
            if typ == "purge" and n % 2 == 0:
                dots.clear()
                shock = [0] * ne
                mark = [0] * ne
                events += 1
                continue
            front = 0 if hp[0] else 1 if hp[1] else 2
            if typ == "flank" and n % 3 == 0:
                i = 2 if hp[2] else 1 if hp[1] else 0
            elif typ == "pack" and hp[j]:
                i = j
            elif max(taunt) > t:
                i = next((b for b in range(3) if hp[b] and taunt[b] > t), front)
            else:
                i = front
            # Body still intercepts the primary hit. Other living members share 30%
            # via the same public formation rule, without cloning incoming damage.
            # Explicit budget for this enemy action. The primary damage is the root.
            # Priority is formation shares, disease, then reactive damage.
            derived = []
            if living > 1:
                others = [b for b in range(3) if b != i and hp[b] > 0]
                for b in others:
                    tree.child(t, "share", b)
                    derived.append(("share", b))
                    incoming(
                        b, atk[j] * 0.30 / len(others), typ == "magic", addr + 32 * b
                    )
                incoming(i, 0.70 * atk[j], typ == "magic", addr + 32 * i)
            else:
                incoming(i, atk[j], typ == "magic", addr + 32 * i)
            if typ == "sick" and n % 3 == 0 and hp[i]:
                infection = tree.child(t, "disease", i)
                ill = [x for x in ill if x[1] > t]
                if sum(x[0] == i for x in ill) < 3:
                    ill.append(
                        (i, t + 5 * U, 0.22 * atk[j], addr + 256 + 32 * i, infection)
                    )
                    events += 1
                curse[i] = t + 5 * U
                derived.append(("disease", i))
            if hp[i] and party[i].role == 3:
                if len(derived) < 3:
                    tree.child(t, "reflect", i)
                    derived.append(("reflect", i))
                    strike(i, j, 0.18 * party[i].atk, 0, addr + 512 + 32 * i)
                elif trace is not None:
                    trace.append((t, "blocked_reflect", addr, i))
            children = max(children, len(derived))
            if trace is not None:
                trace.append((t, "enemy_root", addr, i, tuple(derived)))
        if pets == t and remaining and living:
            tree.start(t, "pet", pet)
            pets += 4 * U
            events += 1
            j = target()
            v = 14 * pet_scale * (1 + 0.025 * rank)
            if pet in ("bird", "fire"):
                d = v * (
                    (0.78 if shock[j] else 0.54)
                    if pet == "bird"
                    else 0.48 + 0.12 * min(2, sum(x[1] == j and x[2] > t for x in dots))
                )
                d *= (
                    max(0.2, 45 / (45 + enemies[j][3]))
                    * (1.15 if mark[j] > t else 1)
                    * (1.13 if buff > t else 1)
                )
                d = min(eh[j], d)
                pet_dmg += d
                eh[j] -= d
                if eh[j] == 0:
                    remaining -= 1
                    foe[j] = INF
            elif pet == "fox":
                mark[j] = max(mark[j], t + 3 * U + rank * 200000)
            elif pet == "turtle":
                i = low()
                x = min(
                    0.5 * cap[i] - sh[i],
                    (model.BASE_EHP * pet_scale * m[i] if budget else cap[i])
                    * (0.04 + 0.003 * rank),
                )
                sh[i] += x
                pet_shield += x
            elif pet == "wood":
                pet_heal += gain(low(), v * 0.74)
        peak = max(peak, events)
        assert children <= 3 and peak <= 128
        if trace is not None:
            trace.append((t, "state", tuple(hp), tuple(eh), tuple(nxt), tuple(sh)))
    assert 0 < t <= LIMIT and all(math.isfinite(x) and x >= 0 for x in hp + eh + sh)
    return Result(
        int(not remaining),
        t,
        total_hp / (3 * t),
        total_alive / (3 * t),
        healed,
        guards,
        actions,
        "/".join(map(str, triggers)),
        "/".join(map(str, opps)),
        procs,
        pet_dmg,
        pet_heal,
        pet_shield,
        tree.maxroot,
        tree.peak,
        "win" if not remaining else "dead" if not living else "timeout",
        sum(eh) / sum(em),
    )
