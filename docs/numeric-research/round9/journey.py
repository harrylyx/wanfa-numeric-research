"""R9 deterministic single-writer research state. No UI, storage or system-clock reads."""

import base64, hashlib, zlib
from collections import Counter
import model
from model import *
from battle import fight, U, REST, ENEMY

VERSION = "r9-state-1"


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(x):
    return hashlib.sha256(x.encode()).hexdigest()


def pack(x):
    return [x.uid, x.slot, x.level, x.q, x.aff, x.tag, x.enh, x.refit, x.locked]


def unpack(x):
    return Item(*x[:4], tuple(map(tuple, x[4])), *x[5:]).check()


def encode(x):
    return base64.b85encode(zlib.compress(canonical(pack(x)).encode())).decode()


def decode(blob):
    return unpack(json.loads(zlib.decompress(base64.b85decode(blob))))


def address(seed, domain, n):
    return int.from_bytes(
        hashlib.blake2b(f"{seed}/{domain}/{n}".encode(), digest_size=8).digest(), "big"
    )


def price(lv, op, it=None):
    factor = (1 + lv / 100) ** 0.35
    if op == "craft":
        return dict(stone=math.ceil(160 * factor), iron=math.ceil(64 * factor))
    if op == "inherit":
        x = 1 + 0.1 * math.log1p(lv - it.level)
        return {k: math.ceil(v * x) for k, v in price(lv, "craft").items()}
    if op == "enhance":
        return dict(
            essence=(3 if model.FORGE == "step" and it.enh == 0 else 1)
            * math.ceil(35 * factor * (1 + it.enh) ** 1.35 * (1 + 0.08 * it.q))
        )
    if op == "wash":
        return dict(stone=math.ceil(50 * factor), essence=math.ceil(25 * factor))
    raise ValueError(op)


def draw(g, miss, guarantee, rng):
    assert 0 <= miss < g["hard"]
    p = (
        1
        if miss + 1 == g["hard"]
        else min(1, g["base"] + max(0, miss + 1 - g["soft_start"]) * g["slope"])
    )
    if rng.random() >= p:
        return miss + 1, guarantee, "low"
    if guarantee or rng.random() < g["target"]:
        return 0, False, "target"
    return 0, True, "other"


def focus(rng, uid, lv, tag, slot, miss, setmiss, boss, low):
    # Per exact (tag,slot) counters. Q4 is always a success for both goals.
    assert 0 <= miss < 160 and 0 <= setmiss < 260
    if setmiss == 259:
        x = roll(rng, uid, lv, slot, 4, tag)
    elif miss == 159:
        x = roll(rng, uid, lv, slot, 3, tag)
    else:
        x = roll(
            rng,
            uid,
            lv,
            slot if rng.random() < 0.45 else None,
            None,
            tag if rng.random() < 0.65 else None,
            boss,
            low,
        )
    hit = x.slot == slot and x.tag == tag
    return x, 0 if hit else miss + 1, 0 if hit and x.q == 4 else setmiss + 1


class Journey:
    def __init__(self, seed, cfg, policy="auto", hot=480, cold=200000):
        self.seed = seed
        self.cfg = list(cfg)
        self.policy = policy
        self.hot_max = hot
        self.cold_max = cold
        self.hot = {}
        self.cold = {}
        self.pending = []
        self.moves = {}
        self.deleted = set()
        self.uid = 18
        self.gear = [list(kit(r, i, 1, 0)) for i, r in enumerate((0, 1, 6))]
        # Stable identities and independent upgrades. One hero and two companions.
        self.ids = [0, 1, 2]
        self.roster = {0: 0, 1: 1, 2: 6}
        self.stars = Counter()
        self.pet = "none"
        self.pets = set()
        self.draws = Counter()
        self.pity = {"companion": [0, False], "pet": [0, False]}
        self.focus = {}
        self.goal = "E" if policy == "alternate" else "F"
        self.found = {}
        self.bal = Counter()
        self.source = Counter()
        self.spent = Counter()
        self.credit = Counter()
        self.ops = Counter()
        self.seq = 0
        self.head = "0" * 64
        self.sink = None
        self.level = 1
        self.xp = 0
        self.best = 0
        self.first = set()
        self.floor_lock = 1 if policy == "fixed" else None
        self.now = 0
        self.wall = 0
        self.active = 0
        self.blocked = 0
        self.paused = False
        self.index = 0
        self.last_award = -1
        self.fight_state = None
        self.chain = 0
        self.retry = 0
        self.failed = None
        self.counts = Counter()
        self.first_at = {}
        self.audit = []
        self.paths = []
        self.next_mode = None
        self.record("initial", {}, [pack(i) for g in self.gear for i in g])

    def stamp(self, name):
        if name not in self.first_at:
            self.first_at[name] = self.now / U

    def record(self, op, delta, data=None):
        if any(type(v) != int or self.bal[k] + v < 0 for k, v in delta.items()):
            raise ValueError("invalid balance")
        row = [self.seq + 1, self.now, self.active, op, delta, data]
        serial = canonical(row)
        if self.sink:
            self.sink(serial)
        self.seq += 1
        self.head = sha(self.head + serial)
        self.ops[op] += 1
        for k, v in delta.items():
            self.bal[k] += v
            if v > 0:
                self.source[k] += v
            elif v < 0:
                self.spent[k] -= v

    def afford(self, cost):
        return all(self.bal[k] >= v for k, v in cost.items())

    def room(self):
        return self.hot_max + self.cold_max - len(self.hot) - len(self.cold)

    def ensure_idle(self):
        return not self.fight_state and not self.pending

    def place(self, x):
        if len(self.hot) < self.hot_max:
            self.hot[x.uid] = x
        elif len(self.cold) < self.cold_max:
            self.cold[x.uid] = encode(x)
        else:
            raise ValueError("no destination")
        self.moves[x.uid] = self.moves.get(x.uid, 0) + 1

    def get(self, uid):
        return self.hot[uid] if uid in self.hot else decode(self.cold[uid])

    def remove(self, uid):
        if uid in self.hot:
            return self.hot.pop(uid)
        return decode(self.cold.pop(uid))

    def resume(self):
        while self.pending and self.room():
            self.place(self.pending.pop(0))

    def claim(self, uid, revision, swap=None):
        if uid not in self.cold or self.moves[uid] != revision:
            return False
        if swap is None and len(self.hot) >= self.hot_max:
            return False
        if swap is not None and swap not in self.hot:
            return False
        x = self.get(uid)
        blob = encode(self.hot[swap]) if swap is not None else None
        self.record("claim", {}, [uid, revision, swap])
        del self.cold[uid]
        self.hot[uid] = x
        self.moves[uid] += 1
        if swap is not None:
            del self.hot[swap]
            self.cold[swap] = blob
            self.moves[swap] += 1
        self.resume()
        return True

    def lock(self, uid, revision, enabled):
        if (
            not self.ensure_idle()
            or self.moves.get(uid) != revision
            or uid not in self.hot
            and uid not in self.cold
        ):
            return False
        x = replace(self.get(uid), locked=bool(enabled))
        self.record("lock", {}, [uid, revision, enabled])
        if uid in self.hot:
            self.hot[uid] = x
        else:
            self.cold[uid] = encode(x)
        self.moves[uid] += 1
        return True

    def disconnect(self):
        if getattr(self, "away", None) is None:
            self.away = self.now

    def reconnect(self, wall):
        self.offline_at(wall)
        self.away = None

    def offline_at(self, wall):
        """Process an interrupted offline session, including its already consumed cap."""
        session_start = self.away
        if session_start is None:
            raise ValueError("invalid session")
        left = max(0, session_start + 28800 * U - self.now)
        delta = max(0, wall - self.now)
        self.advance(min(delta, left))
        self.now = max(self.now, wall)
        self.wall = self.now

    def salvage(self, uid, revision, confirm=False):
        # Explicit individual confirmation; no auto-salvage, no effective-score dominance.
        if (
            not confirm
            or self.moves.get(uid) != revision
            or uid not in self.hot
            and uid not in self.cold
        ):
            return False
        x = self.get(uid)
        if (
            x.locked
            or x.tag
            or x.q >= 2
            or x.enh
            or x.refit
            or any(t >= 4 for _, t, _ in x.aff)
        ):
            return False
        self.record("manual_salvage", {"iron": 1, "essence": 1}, [uid, revision])
        self.remove(uid)
        self.deleted.add(uid)
        del self.moves[uid]
        self.resume()
        return True

    def craft(self, slot=0, plain=False):
        if not self.ensure_idle() or self.room() < 1 or slot not in range(6):
            return False
        lv = max(1, self.best)
        cost = price(lv, "craft")
        if not self.afford(cost):
            return False
        rng = random.Random(address(self.seed, "craft", self.ops["craft"]))
        x = roll(rng, self.uid + 1, lv, slot, tag="" if plain else None)
        self.record("craft", {k: -v for k, v in cost.items()}, pack(x))
        self.uid += 1
        self.place(x)
        self.stamp("craft_used")
        return True

    def equip(self, uid, pos):
        if (
            not self.ensure_idle()
            or pos not in range(3)
            or uid not in self.hot
            and uid not in self.cold
        ):
            return False
        x = self.get(uid)
        old = self.gear[pos][x.slot]
        self.record("equip", {}, [pos, uid, old.uid])
        self.remove(uid)
        self.gear[pos][x.slot] = x
        self.place(old)
        self.stamp("equipped")
        return True

    def upgrade(self, pos, slot, op, key=None):
        if not self.ensure_idle() or pos not in range(3) or slot not in range(6):
            return False
        x = self.gear[pos][slot]
        lv = max(1, self.best)
        if x.locked:
            return False
        if op == "inherit" and lv - x.level >= 3:
            new = replace(x, level=lv)
        elif op == "enhance":
            new = replace(x, enh=x.enh + 1)
        elif op == "wash":
            new = refit(x, key)
        else:
            return False
        if not new:
            return False
        cost = price(lv if op == "inherit" else x.level, op, x)
        if not self.afford(cost):
            return False
        new.check()
        self.record(op, {k: -v for k, v in cost.items()}, [pack(x), pack(new)])
        self.gear[pos][slot] = new
        self.stamp(op + "_used")
        return True

    def quote(self, op, requests, redeem=False):
        """Same prices as single-item operations. One immutable plan, no partial debit."""
        if not self.ensure_idle() or not 1 <= len(requests) <= 3:
            return
        if len({(i, j) for i, j, key in requests}) != len(requests):
            return
        changes = []
        total = Counter()
        lv = max(1, self.best)
        for i, j, key in requests:
            if i not in range(3) or j not in range(6):
                return
            x = self.gear[i][j]
            if x.locked:
                return
            if op == "enhance":
                y = replace(x, enh=x.enh + 1)
            elif op == "inherit" and lv >= x.level + 3:
                y = replace(x, level=lv)
            elif op == "wash":
                y = refit(x, key)
            else:
                return
            if not y:
                return
            changes.append((i, j, x, y.check()))
            total.update(price(lv if op == "inherit" else x.level, op, x))
        # Opt-in alternative tender on an existing purchase, never on ordinary drops.
        if redeem:
            if op != "enhance" or self.bal["universal"] < 70 + 2 * total["essence"]:
                return
            return changes, {"universal": 2 * total["essence"]}
        if not self.afford(total):
            return
        return changes, dict(total)

    def bundle(self, op, requests, expected, redeem=False):
        q = self.quote(op, requests, redeem)
        if q is None or self.seq != expected:
            return False
        changes, cost = q
        self.record(
            "batch_" + op,
            {k: -v for k, v in cost.items()},
            [[pack(x), pack(y)] for i, j, x, y in changes],
        )
        for i, j, x, y in changes:
            self.gear[i][j] = y
        self.stamp(op + "_used")
        return True

    def recruit(self, pool):
        token = pool + "_tokens"
        if not self.ensure_idle() or not self.bal[token]:
            return False
        rng = random.Random(address(self.seed, pool, self.draws[pool]))
        a, b, out = draw(P["gacha"][pool], *self.pity[pool], rng)
        comp = pool == "companion"
        target = 15 if comp else "turtle"
        choices = tuple(range(10, 17)) if comp else PETS[1:]
        who = (
            target
            if out == "target"
            else rng.choice([k for k in choices if k != target or out == "low"])
        )
        owns = who in (self.roster if comp else self.pets)
        reward = {token: -1}
        key = "shard_" + str(who)
        if out == "low" or owns:
            if self.stars[str(who)] >= 5:
                key = "universal"
            reward[key] = 1 if out == "low" else 5
        self.record("draw", reward, [pool, self.draws[pool], who, out, a, b])
        self.draws[pool] += 1
        self.pity[pool] = [a, b]
        if out != "low":
            if comp:
                self.roster[who] = who - 10
            else:
                self.pets.add(who)
        if out == "target":
            self.stamp(pool + "_target")
        return True

    def promote(self, who):
        if not self.ensure_idle() or who not in self.roster and who not in self.pets:
            return False
        k = str(who)
        s = self.stars[k]
        key = "shard_" + k
        if s >= 5:
            return False
        need = 6 + 4 * s
        pay = min(self.bal[key], need)
        extra = need - pay
        if self.bal["universal"] < extra:
            return False
        residual = self.bal[key] - pay if s == 4 else 0
        self.record("star", {key: -pay - residual, "universal": residual - extra}, k)
        self.stars[k] += 1
        return True

    def form(self, ids, pet):
        if not self.ensure_idle() or len(ids) != 3 or ids[0] != 0 or len(set(ids)) != 3:
            return False
        if (
            not all(i in self.roster for i in ids)
            or pet != "none"
            and pet not in self.pets
        ):
            return False
        self.record("formation", {}, [ids, pet])
        self.ids = list(ids)
        self.pet = pet
        return True

    def party(self, f, gear=None):
        return tuple(
            hero(
                uid,
                self.roster[uid],
                (gear or self.gear)[i],
                self.level,
                f,
                self.stars[str(uid)],
                want=""
                if self.policy == "alternate"
                and any(x.tag == "F" for x in (gear or self.gear)[i])
                else None,
            )
            for i, uid in enumerate(self.ids)
        )

    def award(self, f, first, boss, us, count=None):
        # A whole fight is one commit. One pending envelope may contain both drops.
        if (
            self.index <= self.last_award
            or self.pending
            or first
            and (f in self.first or f != self.best + 1)
            or not first
            and f not in self.first
        ):
            return False
        factor = (1 + f / 100) ** 0.35
        dur = us / U
        credit = min(1, dur / 30)
        credit *= 1 + 0.25 * (1 - credit)
        delta = {}
        rem = {}
        for name, rate in [
            ("stone", 0.38),
            ("iron", 0.125),
            ("essence", 0.09),
            ("xp", 6),
        ]:
            amount = (
                rate
                * credit
                * (
                    factor
                    if name != "xp"
                    else 1 / math.sqrt(1 + max(0, self.level - f) / 20)
                )
                * (1.5 if boss else 1)
            )
            val = round(amount * U) + self.credit[name]
            delta[name], rem[name] = divmod(val, U)
        for pool, den in [("companion", 5400), ("pet", 9000)]:
            key = pool + "_tokens"
            delta[key], rem[key] = divmod(self.credit[key] + us, den * U)
        if first:
            delta["stone"] += 10
            delta["companion_tokens"] += int(f % 5 == 0)
            delta["pet_tokens"] += int(f % 10 == 0)
            if f == 1:
                for op in ("craft", "enhance", "wash"):
                    for k, v in price(1, op, self.gear[0][0]).items():
                        delta[k] += (
                            v // 3 if op == "enhance" and model.FORGE == "step" else v
                        )
        rng = random.Random(address(self.seed, "loot", self.index))
        low = self.policy == "low"
        dr = min(1, dur / 45)
        if count is None:
            count = int(
                boss
                or rng.random() < 0.62 * (0.75 if low else 1) * dr * (1.25 - 0.25 * dr)
            )
        assert count in (0, 1, 2)
        batch = []
        updates = {}
        found = {}
        for j in range(count):
            slot = next(
                (s for s in range(4) if s not in self.found and s not in found),
                self.counts["drops"] % 6,
            )
            key = self.goal + str(slot)
            x, m, h = focus(
                rng,
                self.uid + j + 1,
                f,
                self.goal,
                slot,
                *updates.get(key, self.focus.get(key, [0, 0])),
                boss,
                low,
            )
            updates[key] = [m, h]
            if x.q == 4 and x.tag == self.goal:
                found[x.slot] = x.uid
            batch.append(x)
        xp = self.xp + delta["xp"]
        level = self.level
        while xp >= 60 + 12 * (level - 1):
            req = 60 + 12 * (level - 1)
            xp -= req
            level += 1
        delta["xp"] = xp - self.xp
        self.record(
            "first" if first else "repeat",
            delta,
            [self.index, f, us, level, rem, updates, [pack(x) for x in batch]],
        )
        self.credit.update({k: v - self.credit[k] for k, v in rem.items()})
        self.last_award = self.index
        self.xp = xp
        self.level = level
        self.focus.update(updates)
        self.found.update(found)
        if first:
            self.first.add(f)
            self.best = f
        for x in batch:
            self.uid += 1
            self.counts["drops"] += 1
            self.stamp("drop")
            if self.room():
                self.place(x)
            else:
                self.pending.append(x)
            if x.q >= 2:
                self.stamp("wash_item")
        if len(self.found) >= 2:
            self.stamp("set2_owned")
        if len(self.found) >= 4:
            self.stamp("set4_owned")
        for op in ("craft", "enhance", "wash"):
            if op + "_funded" not in self.first_at and self.afford(
                price(1, op, self.gear[0][0])
            ):
                self.stamp(op + "_funded")
        return True

    def begin(self):
        assert self.ensure_idle()
        manual = self.next_mode
        if manual:
            f, kind, p = manual
            mode = "challenge"
            self.next_mode = None
        else:
            can = (
                not self.failed
                or self.level > self.failed[0]
                or self.active >= self.failed[1] + 7200 * U
            )
            push = self.floor_lock is None and self.active >= self.retry and can
            f = self.best + 1 if push else self.floor_lock or max(1, self.best - 1)
            mode = "push" if push else "farm"
            kind = (
                "burst"
                if push and f % 5 == 0
                else ("melee", "pack", "armor", "ward", "healer", "burst")[(f - 1) % 6]
            )
            p = int(push and f % 5 == 0)
        self.index += 1
        self.fight_state = [f, kind, p, mode, 0]
        self.frozen_cfg = tuple(self.cfg)
        self._result = self.simulate()

    def simulate(self, trace=None):
        f, kind, p, mode, _ = self.fight_state
        return fight(
            self.party(f),
            kind,
            address(self.seed, "battle", self.index),
            p,
            self.frozen_cfg,
            self.pet,
            rescue=mode == "challenge",
            rank=self.stars[self.pet],
            pet_scale=scale(self.level, f),
            trace=trace,
        )

    def lock_floor(self, f):
        if f is not None and (f < 1 or f > max(1, self.best)):
            return False
        self.floor_lock = f
        return True

    def finish(self):
        f, kind, p, mode, elapsed = self.fight_state
        result = self._result
        assert elapsed == result.us + REST
        self.counts["battles"] += 1
        self.counts[mode] += 1
        if mode == "challenge":
            self.record("optional", {}, [self.index, kind, p, result.win, elapsed])
            self.counts["optional_wins"] += result.win
        elif result.win:
            if not self.award(f, f not in self.first, bool(p), elapsed):
                raise RuntimeError("invalid reward")
            self.counts["wins"] += 1
        else:
            self.record("loss", {}, [self.index, f, result.failure, elapsed])
        if mode == "push":
            if result.win:
                self.failed = None
                self.chain += 1
                if self.chain == 3:
                    self.retry = self.active + 900 * U
                    self.chain = 0
            else:
                self.failed = [self.level, self.active]
                self.retry = self.active + 900 * U
                self.chain = 0
        self.fight_state = None
        self._result = None

    def advance(self, us):
        if not isinstance(us, int) or us < 0:
            raise ValueError("integer microseconds")
        self.wall = max(self.wall, self.now) + us
        while us:
            if self.paused or self.pending:
                self.blocked += us
                self.now += us
                return
            if not self.fight_state:
                self.begin()
            left = self._result.us + REST - self.fight_state[-1]
            dt = min(left, us)
            us -= dt
            self.active += dt
            self.now += dt
            self.fight_state[-1] += dt
            if dt == left:
                self.finish()

    def offline(self, wall):
        if getattr(self, "away", None) is not None:
            raise ValueError("use reconnect")
        self.wall = max(self.wall, self.now)
        if wall <= self.wall:
            return
        dt = wall - self.wall
        used = min(28800 * U, dt)
        self.advance(used)
        self.now += dt - used
        self.wall = wall

    def check(self):
        keys = (
            [x.uid for g in self.gear for x in g]
            + list(self.hot)
            + list(self.cold)
            + [x.uid for x in self.pending]
            + list(self.deleted)
        )
        assert (
            len(keys) == len(set(keys)) == self.uid
            and min(keys) == 1
            and max(keys) == self.uid
        )
        assert (
            len(self.hot) <= self.hot_max
            and len(self.cold) <= self.cold_max
            and len(self.pending) <= 2
        )
        assert (
            self.first == set(range(1, self.best + 1))
            and self.ops["first"] == self.best
        )
        assert self.xp == self.bal["xp"] and all(
            self.bal[k] == self.source[k] - self.spent[k] >= 0 for k in self.bal
        )
        assert all(m < 160 and h < 260 for m, h in self.focus.values())
        for g in self.gear:
            for i, x in enumerate(g):
                assert x.check().slot == i
        for uid, x in self.hot.items():
            assert x.check().uid == uid
        for uid, v in self.cold.items():
            assert decode(v).uid == uid

    def save(self):
        data = {k: v for k, v in vars(self).items() if k not in ("sink", "_result")}
        for k, v in data.items():
            if isinstance(v, set):
                data[k] = sorted(v)
        data.update(
            gear=[[pack(i) for i in g] for g in self.gear],
            hot=[pack(self.hot[k]) for k in sorted(self.hot)],
            pending=list(map(pack, self.pending)),
        )
        # Encode integer indexes explicitly, for identical ordering after JSON recovery.
        for k in ("cold", "moves", "roster", "found"):
            data[k] = {str(i): v for i, v in data[k].items()}
        blob = canonical([VERSION, rule_hash(), data])
        return canonical([sha(blob), blob])

    @classmethod
    def load(cls, encoded):
        digest, blob = json.loads(encoded)
        version, config, data = json.loads(blob)
        if not (digest == sha(blob) and version == VERSION and config == rule_hash()):
            raise ValueError("snapshot mismatch")
        a = cls.__new__(cls)
        a.__dict__.update(data)
        a.sink = None
        for k in ("cold", "moves", "roster", "found"):
            setattr(a, k, {int(i): v for i, v in data[k].items()})
        for k in (
            "bal",
            "source",
            "spent",
            "credit",
            "ops",
            "counts",
            "draws",
            "stars",
        ):
            setattr(a, k, Counter(data[k]))
        for k in ("deleted", "first", "pets"):
            setattr(a, k, set(data[k]))
        a.hot = {x[0]: unpack(x) for x in a.hot}
        a.gear = [list(map(unpack, g)) for g in a.gear]
        a.pending = list(map(unpack, a.pending))
        a.check()
        a._result = a.simulate() if a.fight_state else None
        return a


@lru_cache(1)
def rule_hash():
    return sha(
        "".join(
            (ROOT / k).read_text()
            for k in (
                "model.py",
                "battle.py",
                "journey.py",
                "baseline.json",
                "gates.json",
                "candidate.json",
            )
        )
    )


class Store:
    """Reference compare-and-swap. Staged mutations never touch the committed snapshot."""

    def __init__(self, a):
        self.version = 0
        import threading

        self._lock = threading.RLock()
        self.snapshot = a.save()

    def transact(self, expected, fn):
        with self._lock:
            if expected != self.version:
                return False
            old = self.snapshot
        a = Journey.load(old)
        if fn(a) is False:
            return False
        a.check()
        staged = a.save()
        with self._lock:
            if expected != self.version:
                return False
            self.snapshot = staged
            self.version += 1
            return True


def recover(
    store: Store, revision: int, snapshot_hash: str, reserved_bytes: int, confirm=False
):
    """Use a storage reservation supplied by the caller. Does not invent free space.
    Atomic with respect to the research single-writer Store. One slot per pending UID.
    """
    if confirm is not True or type(reserved_bytes) is not int or reserved_bytes <= 0:
        return False

    def stage(a):
        if a.room() or not a.pending or a.fight_state or sha(a.save()) != snapshot_hash:
            return False
        ids = [x.uid for x in a.pending]
        before = a.cold_max
        a.cold_max += len(ids)
        a.record("reserved_cold", {}, [before, a.cold_max, ids, reserved_bytes])
        a.resume()
        blob = a.save()
        if len(blob.encode()) > reserved_bytes or a.pending:
            return False
        replay = Journey.load(blob)
        return replay.save() == blob and all(replay.get(i) == a.get(i) for i in ids)

    return store.transact(revision, stage)
