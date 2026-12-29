"""Post-lock counterexample plus isolated regression. Never used by the official holdouts."""

from experiments import CFG, team, fight, write, stat, compare, builds
from strict.battle import fight as strict
import csv, gzip, itertools, json


def main():
    legacy = []
    patched = []
    party = team("361")
    fight(party, "rot3", 1241001, 1.6, CFG, trace=legacy)
    strict(party, "rot3", 1241001, 1.6, CFG, trace=patched)
    # Actor 0 is primary. Two shares and disease are already queued when reflection fires.
    addr = 60003072

    def trace_budget(rows):
        shares = [x for x in rows if x[1] == "taken" and addr < x[3] < addr + 256]
        infection = any(
            x[1] == "taken" and addr + 256 <= x[3] < addr + 512 for x in rows
        )
        reflect = any(x[1] == "hit" and x[4] == addr + 512 for x in rows)
        return len(shares) + int(infection) + int(reflect)

    assert trace_budget(legacy) == 4 and trace_budget(patched) == 3
    assert any(x[1] == "blocked_reflect" and x[2] == addr for x in patched)
    with open("strict/counterexample.json", "w") as f:
        json.dump(
            {
                "seed": 1241001,
                "legacy": [x for x in legacy if x[0] in (5400000, 6000000)],
                "strict": [x for x in patched if x[0] in (5400000, 6000000)],
            },
            f,
            indent=2,
        )
    rows = []
    with gzip.open("raw/strict.csv.gz", "wt") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "team",
                "enemy",
                "p",
                "arm",
                "seed",
                "blocked",
                "win",
                "us",
                "hp",
                "alive",
                "children",
                "events",
            ]
        )
        for t, e, p in itertools.product(
            ["361", "130", "333", "260"], ["rot3", "plague", "ward3"], [1.6, 2.2]
        ):
            party = team(t)
            z = []
            other = []
            total = 0
            for seed in range(1290001, 1290257):
                trace = []
                a = fight(party, e, seed, p, CFG)
                b = strict(party, e, seed, p, CFG, trace=trace)
                roots = [x for x in trace if x[1] == "enemy_root"]
                assert len({x[2] for x in roots}) == len(roots)
                assert all(len(x[4]) <= 3 for x in roots)
                blocked = sum(x[1] == "blocked_reflect" for x in trace)
                if not blocked:
                    assert a[:13] == b[:13] and a[14:] == b[14:]
                if t == "260" or e == "ward3":
                    assert not blocked
                total += blocked
                for name, r in [("legacy", a), ("strict", b)]:
                    w.writerow(
                        [
                            t,
                            e,
                            p,
                            name,
                            seed,
                            blocked if name == "strict" else "",
                            r.win,
                            r.us,
                            r.hp,
                            r.alive,
                            r.max_children,
                            r.max_events,
                        ]
                    )
                z.append(a)
                other.append(b)
            rows.append(
                dict(
                    team=t,
                    enemy=e,
                    p=p,
                    blocked=total,
                    old=stat(z)["wins"],
                    new=stat(other)["wins"],
                    **compare(other, z, 72),
                )
            )
    write("strict/effect", rows)
    print(
        "original=4 strict=3 blocked",
        sum(r["blocked"] for r in rows),
        "changed win totals",
        sum(r["old"] != r["new"] for r in rows),
    )


if __name__ == "__main__":
    main()
