"""Independent tree walk on the final engine, all ordered teams and six pet states."""

from experiments import *
from journey import sha, canonical


def run():
    rows = []
    for index, roles in enumerate(itertools.product(range(7), repeat=3)):
        t = "".join(map(str, roles))
        for j, pet in enumerate(PETS):
            e = ["ward8", "flank8", "rot8", "healer8", "pack", "plague"][j]
            pair = EFFECTS[(index + j) % 5] + EFFECTS[(index + j + 1) % 5]
            party = team(t, builds(t, pair, 4))
            trace = []
            seed = 2310001 + index * 6 + j
            r = fight(party, e, seed, 2.2, CFG, pet, True, True, trace=trace)
            seen = {}
            roots = Counter()
            kids = Counter()
            times = Counter()
            sources = {
                "dot_tick": {"poison"},
                "summon_tick": {"guardian", "summon"},
                "sickness_tick": {"disease"},
                "sweep": {"warning"},
            }
            addr = set()
            step = 0
            parent = None
            for v in trace:
                at, kind = v[:2]
                assert step <= at <= r.us
                step = at
                if kind == "event":
                    _, _, key, ref, cause, tag, actor = v
                    assert key == len(seen) + 1
                    if ref:
                        assert ref == parent and seen[ref][0] == at and not cause
                        kids[ref] += 1
                        assert kids[ref] <= 3
                    else:
                        parent = key
                        if tag in sources:
                            assert (
                                seen[cause][0] < at and seen[cause][1] in sources[tag]
                            )
                        else:
                            assert not cause
                        roots[tag] += 1
                    seen[key] = (at, tag)
                    times[at] += 1
                elif kind in ("hit", "taken"):
                    assert parent and seen[parent][0] == at
                    a = v[4] if kind == "hit" else v[3]
                    if a:
                        assert a not in addr
                        addr.add(a)
            assert (
                roots["action"] == r.actions
                and max(times.values()) == r.max_events <= 128
            )
            assert max(kids.values(), default=0) == r.max_children
            if index == 0:
                save("trace-" + e, trace)
            rows.append(
                dict(
                    team=t,
                    pet=pet,
                    enemy=e,
                    seed=seed,
                    pair=pair,
                    roots=sum(roots.values()),
                    children=sum(kids.values()),
                    peak=r.max_events,
                    cap=r.max_children,
                    head=sha(canonical(trace)),
                )
            )
    write("tree-check", rows)


if __name__ == "__main__":
    run()
