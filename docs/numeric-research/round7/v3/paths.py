"""Follow-up tests using existing ledger items. No replay of completed economic simulations."""

import gzip, json, itertools
from journey import *
from experiments import Raw, CFG, stat, write


def push():
    summary = []
    for seed in range(67001, 67005):
        a = Journey(seed, CFG)
        identity = canonical(
            [a.gear[0][0].uid, [[pack(i) for i in row] for row in a.gear], a.ids, a.pet]
        )
        retry = 0
        delay = 10**20
        failure = None
        chain = peak = 0
        farm = 0
        rows = []

        def log(line):
            nonlocal retry, delay, failure, chain, peak, farm
            n, t, active, op, delta, z = json.loads(line)
            mode = a.fight_state[3]
            if mode == "push":
                start = active - (z[2] if op == "first" else z[-1])
                if failure:
                    elapsed = (start - failure[0]) / U
                    assert (
                        farm
                        and elapsed >= 900
                        and (a.level > failure[1] or elapsed >= 7200)
                    )
                    retry += 1
                    delay = min(delay, elapsed)
                rows.append(
                    dict(
                        seed=seed,
                        index=z[0],
                        start=start,
                        end=active,
                        floor=z[1],
                        level_before=a.level,
                        result=op,
                        farm_since_failure=farm,
                    )
                )
                if op == "first":
                    chain += 1
                    peak = max(peak, chain)
                    assert chain <= 3
                    failure = None
                else:
                    failure = (active, a.level)
                farm = 0
            else:
                chain = 0
                if failure and op == "repeat" and any(delta.values()):
                    farm += 1

        a.sink = log
        for hours in [8, 24, 168]:
            a.advance(hours * 3600 * U - a.active)
            a.check()
            assert identity == canonical(
                [
                    a.gear[0][0].uid,
                    [[pack(i) for i in row] for row in a.gear],
                    a.ids,
                    a.pet,
                ]
            )
            assert (
                not any(v for k, v in a.spent.items() if k != "xp")
                and not a.deleted
                and not a.pending
            )
            assert a.best > 1 and retry
            summary.append(
                dict(
                    seed=seed,
                    h=hours,
                    best=a.best,
                    battles=a.index - int(bool(a.fight_state)),
                    chain=peak,
                    retries=retry,
                    minimum_s=delay,
                    head=a.head,
                )
            )
        write("push-" + str(seed), rows)
    write("push-check", summary)


def reconstruct(policy, seed):
    stem = ROOT / "raw" / f"{policy}-{seed}"
    doc = json.loads(stem.with_suffix(".json").read_text())
    cut = doc["rows"][3]["seq"]
    ts = round(doc["first"]["target2_equipped"] * U) if policy == "low" else None
    a = Journey(seed, CFG, policy)
    with gzip.open(stem.with_suffix(".jsonl.gz"), "rt") as f:
        for line in f:
            n, t, active, op, delta, p = json.loads(line)
            if n > cut or ts and t > ts:
                break
            if op in ("repeat", "first"):
                a.level = p[3]
                if op == "first":
                    a.best = p[1]
                for x in p[-1]:
                    a.place(unpack(x))
            elif op == "craft":
                a.place(unpack(p))
            elif op == "equip":
                i, uid, old = p
                x = a.remove(uid)
                assert a.gear[i][x.slot].uid == old
                a.place(a.gear[i][x.slot])
                a.gear[i][x.slot] = x
            elif op in ("wash", "inherit", "enhance"):
                x, y = map(unpack, p)
                row = next(g for g in a.gear if g[x.slot] == x)
                row[x.slot] = y
            elif op == "draw":
                pool, _, who, out, *rest = p
                if out != "low":
                    if pool == "companion":
                        a.roster[who] = who - 10
                    else:
                        a.pets.add(who)
            elif op == "formation":
                a.ids, a.pet = p
            elif op == "star":
                a.stars[p] += 1
            elif op != "loss":
                raise ValueError(op)
            a.head = sha(a.head + line.rstrip("\n"))
            a.seq = n
    if not ts:
        assert a.seq == cut and a.head == doc["rows"][3]["head"]
    else:
        assert node(a.gear[0])[0] >= 2 and node(a.gear[0])[1] == "F"
    return a


def test():
    rows = []
    snapshots = {}
    raw = Raw("paths")
    for policy, seed in [("low", 1250001), ("low", 1250002), ("active", 1250001)]:
        a = reconstruct(policy, seed)
        key = f"{policy}-{seed}"
        snapshots[key] = dict(
            seq=a.seq,
            head=a.head,
            level=a.level,
            best=a.best,
            gear=[[pack(x) for x in row] for row in a.gear],
            ids=a.ids,
            pet=a.pet,
            roster=a.roster,
            pets=sorted(a.pets),
            stars=a.stars,
        )
        ids = a.ids[:]

        def probe(arm, f, e, p):
            t = "".join(str(a.roster[i]) for i in a.ids)
            # Use direct fight to include the real pet level and stars in both arms.
            z = []
            for s in range(1280001, 1280257):
                x = fight(
                    a.party(f),
                    e,
                    s,
                    p,
                    CFG,
                    a.pet,
                    True,
                    True,
                    a.stars[a.pet],
                    scale(a.level, f),
                )
                raw.w.writerow([key, arm, t, e, p, a.pet, 1, 1, s, *x])
                z.append(x)
            rows.append(
                dict(
                    path=key,
                    arm=arm,
                    team=t,
                    third=a.ids[2],
                    pet=a.pet,
                    anchor=f,
                    enemy=e,
                    p=p,
                    **stat(z),
                )
            )

        for f in [a.level, a.best]:
            for e, p in [("melee", 0), ("ward", 1.6), ("ward", 2.2)]:
                probe("base-" + str(f), f, e, p)
            if policy == "active":
                old = a.stars
                for rank in ("real", "zero"):
                    a.stars = old if rank == "real" else Counter()
                    for i, pet in itertools.product(
                        sorted(set(a.roster) - set(ids[:2])), ["none"] + sorted(a.pets)
                    ):
                        a.ids = ids[:2] + [i]
                        a.pet = pet
                        probe(f"{rank}-{f}-{i}", f, "ward", 2.2)
                a.stars = old
                a.ids = ids[:]
                a.pet = snapshots[key]["pet"]
    raw.close()
    write("path-check", rows)
    (ROOT / "path-items.json").write_text(
        json.dumps(snapshots, indent=2, sort_keys=True)
    )


if __name__ == "__main__":
    push()
    test()
