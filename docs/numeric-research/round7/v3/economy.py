"""Exact journeys. Visit choices are explicit, no presumed sales. Output is research data only."""

from journey import *
from battle import ENEMY
import csv, gzip, sys, statistics
from concurrent.futures import ProcessPoolExecutor

CFG = json.loads((ROOT / "candidate.json").read_text())["cfg"]
HOUR = 3600 * U
OUT = ROOT / "raw"


def value(role, x, anchor):
    # Only prioritizes reversible choices. No destructive ranking.
    v = ratings([x], anchor, ())
    return sum(
        n
        * (
            1.5
            if k in PREF[role][:2]
            else 0.9
            if k in PREF[role] or k in (1, 2, 3)
            else 0.4
        )
        for k, n in enumerate(v)
    )


def available(a, uid):
    return uid in a.hot or uid in a.cold


def choose(a, since):
    # Newly earned items compete for three physical slots. Preserve a completed target on set paths.
    candidates = [a.get(u) for u in range(since + 1, a.uid + 1) if available(a, u)]
    f = max(1, a.best)
    target = a.policy in ("set", "low", "alternate")
    if target:
        for slot, uid in sorted(a.found.items()):
            if available(a, uid):
                a.equip(uid, 0)
    for i, uid in enumerate(a.ids):
        r = a.roster[uid]
        rank = {}
        for x in candidates:
            if not available(a, x.uid):
                continue
            if a.policy == "alternate" and x.tag == "F":
                continue
            k = x.slot
            v = value(r, x, f)
            if k not in rank or rank[k][0] < v:
                rank[k] = (v, x)
        for slot, (v, x) in sorted(rank.items()):
            old = a.gear[i][slot]
            if target and i == 0 and old.tag == a.goal and old.q == 4 and slot < 4:
                continue
            if v > value(r, old, f) * 1.05:
                a.equip(x.uid, i)
    n = sum(x.tag == a.goal and x.q == 4 for x in a.gear[0])
    if n >= 2:
        a.stamp("target2_equipped")
    if n >= 4:
        a.stamp("target4_equipped")


def measure(a, i, j, x, domain, n):
    f = a.best + 1
    kind = (
        "burst"
        if f % 5 == 0
        else ("melee", "pack", "armor", "ward", "healer", "burst")[(f - 1) % 6]
    )
    p = int(f % 5 == 0)
    g = [list(row) for row in a.gear]
    g[i][j] = x
    result = []
    for party in (a.party(f), a.party(f, g)):
        z = [
            fight(
                party,
                kind,
                address(a.seed, domain, a.index * 1024 + k),
                p,
                a.cfg,
                a.pet,
                rank=a.stars[a.pet],
                pet_scale=scale(a.level, f),
            )
            for k in range(n)
        ]
        result.append(
            (
                sum(r.win for r in z) * 3600 * U / sum(r.us + REST for r in z),
                sum(r.hp for r in z) / n,
                sum(r.win for r in z) / n,
            )
        )
    before, after = result
    delta = [
        after[0] / before[0] - 1 if before[0] else 0,
        after[1] - before[1],
        after[2] - before[2],
    ]
    useful = max(delta) >= 0.03 and delta[0] >= -0.10 and delta[2] >= 0 and after[2] > 0
    return dict(
        floor=f, enemy=kind, n=n, before=before, after=after, delta=delta, useful=useful
    )


def improve(a, op):
    f = max(1, a.best)
    opts = []
    for i, g in enumerate(a.gear):
        r = a.roster[a.ids[i]]
        for j, x in enumerate(g):
            key = None
            if op == "wash":
                key = next((k for k in PREF[r] if k in POOLS[j]), POOLS[j][0])
                y = refit(x, key)
                if not y:
                    continue
            elif op == "inherit":
                if x.level > f - 3 or not (x.tag or x.q >= 2 or x.enh):
                    continue
                y = replace(x, level=f)
            else:
                if x.level < f - 6:
                    continue
                y = replace(x, enh=x.enh + 1)
            c = price(f if op == "inherit" else x.level, op, x)
            if not a.afford(c):
                continue
            a.stamp(op + "_executable")
            delta = value(r, y, f) - value(r, x, f)
            opts.append(
                (
                    int(i == 0 and x.q == 4 and x.tag == a.goal and op == "inherit"),
                    delta
                    / max(
                        c.get("iron", 0) / 15,
                        c.get("stone", 0) / 45.6,
                        c.get("essence", 0) / 10.8,
                    ),
                    i,
                    j,
                    key,
                    y,
                )
            )
    if not opts:
        return
    _, _, i, j, key, y = max(opts)
    preview = None
    if op == "wash":
        preview = measure(a, i, j, y, "preview", 32)
        a.counts["preview"] += 1
        if (
            not preview["useful"]
            or max(preview["delta"]) < 0.06
            or preview["after"][2] < 0.5
        ):
            a.audit.append([a.now, "rejected", y.uid, preview, None])
            return
    # First operation per type/path independently confirmed on 256 paired seeds.
    n = 256 if op == "wash" or not a.ops[op] else 16
    audit = measure(a, i, j, y, "audit_" + op, n)
    assert a.upgrade(i, j, op, key)
    a.audit.append([a.now, op, y.uid, preview, audit])
    if audit["useful"]:
        a.stamp(op + "_useful")


def visit(a, since):
    if not a.ensure_idle():
        return
    choose(a, since)
    for pool in ("companion", "pet"):
        while a.recruit(pool):
            pass
    for who in sorted(a.roster) + sorted(a.pets):
        while a.promote(who):
            pass
    if a.policy == "alternate":
        if "wood" in a.pets:
            a.form([0, 1, 2], "wood")
    else:
        a.form(
            [0, 1, 15 if 15 in a.roster else 2],
            "turtle" if "turtle" in a.pets else "none",
        )
    order = {
        "wash": ["wash", "enhance", "inherit"],
        "enhance": ["enhance", "inherit", "wash"],
    }.get(a.policy, ["inherit", "enhance", "wash"])
    for op in order:
        improve(a, op)
        if a.policy == op:
            improve(a, op)
    if a.policy != "inherit" or a.ops["inherit"] == 0:
        f = max(1, a.best)
        if a.afford(price(f, "craft")) and a.room():
            a.stamp("craft_executable")
            slot = min(range(6), key=lambda j: value(0, a.gear[0][j], f))
            if a.craft(slot, plain=a.policy == "alternate"):
                choose(a, a.uid - 1)
    if a.policy in ("set", "low", "alternate") and "target4_equipped" in a.first_at:
        # Explicit once per visit, no repeating resource faucet.
        f = max(1, min(a.level, a.best))
        # Same-seed level-aligned diagnostic, no time or payout. Actual challenge still uses best.
        z = fight(
            a.party(f),
            "ward",
            address(a.seed, "battle", a.index + 1),
            2.2,
            a.cfg,
            a.pet,
            rescue=True,
            rank=a.stars[a.pet],
            pet_scale=scale(a.level, f),
        )
        a.paths.append([a.now, a.level, a.best, f, z.win, z.us])
        a.next_mode = [max(1, a.best), "ward", 2.2]


def snapshot(a, h):
    a.check()
    row = dict(
        h=h,
        policy=a.policy,
        seed=a.seed,
        active_s=a.active / U,
        blocked_s=a.blocked / U,
        level=a.level,
        best=a.best,
        battles=a.counts["battles"],
        wins=a.counts["wins"],
        drops=a.counts["drops"],
        push=a.counts["push"],
        optional=a.counts["challenge"],
        optional_wins=a.counts["optional_wins"],
        aligned_wins=sum(x[4] for x in a.paths),
        hot=len(a.hot),
        cold=len(a.cold),
        pending=len(a.pending),
        deleted=len(a.deleted),
        stone=a.bal["stone"],
        iron=a.bal["iron"],
        essence=a.bal["essence"],
        shards=sum(v for k, v in a.bal.items() if k.startswith("shard")),
        universal=a.bal["universal"],
        craftable=min(a.bal[k] / v for k, v in price(max(1, a.best), "craft").items()),
        companion=a.draws["companion"],
        pet=a.draws["pet"],
        refits=a.ops["wash"],
        wash_useful=sum(
            1 for t, op, u, p, q in a.audit if op == "wash" and q["useful"]
        ),
        ench=a.ops["enhance"],
        inherit=a.ops["inherit"],
        craft=a.ops["craft"],
        equip=a.ops["equip"],
        head=a.head,
        seq=a.seq,
    )
    print(a.policy, a.seed, h, a.best, row["battles"], flush=True)
    return row


def run(args):
    policy, seed, days = args
    a = Journey(seed, CFG, policy)
    name = f"{policy}-{seed}"
    rows = []
    since = 18
    visits = 1 if policy in ("fixed", "auto", "daily") else 2
    with gzip.open(OUT / (name + ".jsonl.gz"), "wt", compresslevel=1) as f:
        a.sink = lambda s: f.write(s + "\n")
        for day in range(days):
            for v in range(visits):
                start = (day * 24 + v * 12) * HOUR
                assert start >= a.now
                a.now = start
                if start == 0:
                    a.advance(HOUR)
                    rows.append(snapshot(a, 1))
                end = start + 8 * HOUR
                if policy not in ("auto", "fixed") and not a.pending:
                    # Visit 2 minutes before end; settle current fight, never abort it.
                    a.advance(end - a.now - 120 * U)
                    if a.fight_state:
                        a.advance(a._result.us + REST - a.fight_state[-1])
                    visit(a, since)
                    since = a.uid
                a.advance(end - a.now)
                if start == 0:
                    rows.append(snapshot(a, 8))
            a.now = (day + 1) * 24 * HOUR
            if day + 1 in (1, 7, 30, 90):
                rows.append(snapshot(a, (day + 1) * 24))
                if day == 6:
                    save = a.save()
                    b = Journey.load(save)
                    assert b.save() == save
                    b.sink = a.sink
                    a = b
                    (OUT / (name + "-7d.json")).write_text(
                        json.dumps(dict(rows=rows, first=a.first_at, audit=a.audit))
                    )
    a.check()
    if policy in ("fixed", "auto"):
        assert (
            not a.ops["craft"]
            and not a.ops["draw"]
            and not a.ops["equip"]
            and not a.ops["wash"]
        )
    report = dict(
        rows=rows,
        diagnostics=a.paths,
        first=a.first_at,
        audit=a.audit,
        source=a.source,
        spent=a.spent,
        balance=a.bal,
        pity=a.pity,
        focus=a.focus,
        team=a.ids,
        pet=a.pet,
    )
    (OUT / (name + ".json")).write_text(json.dumps(report))
    return name


def main():
    jobs = [(p, 1250001, 90) for p in PLAN["economic_policies"]] + [
        (p, 1250002, 7) for p in ("active", "low")
    ]
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(run, jobs))


if __name__ == "__main__":
    main()
