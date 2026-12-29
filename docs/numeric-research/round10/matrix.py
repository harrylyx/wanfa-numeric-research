from loadout import *

TARGETS = (
    Scene("pack", 3, 300, 0, 12),
    Scene("plate", 1, 640, 90, 7),
    Scene("stress", 1, 1560, 0, 0),
)


def pressure(g, scene, z):
    # Up to the first death there is no change to the attack calendar.
    # A shield becomes ready between consecutive 2s hits for the 1.5s lead.
    ref = fight(g, scene, True, z)
    if not ref["win"]:
        return -1, ref
    pulses = (ref["ms"] - 1) // 2000
    assert pulses > 0
    bounds = []
    for i, (a, w) in enumerate(zip(g, (0.6, 0.25, 0.15))):
        shields = a.rank if a.node == "S" else 0
        for n in range(1, pulses + 1):
            hp = H * a.base.v + H * 0.08 * min(n - 1, shields) * a.base.credit()
            bounds.append(hp / (2 * n * w * a.base.m(scene.mix)))
    # Strict inequality. An exact tie on incoming kills.
    m = min(160, math.ceil(min(bounds) * 4 - 1e-8) - 1) / 4
    r = fight(g, replace(scene, incoming=m), True, z)
    assert r["win"] and r["alive"] == 3
    if m < 40:
        x = fight(g, replace(scene, incoming=m + 0.25), True, z)
        assert x["alive"] < 3 or not x["win"]
    return m, r


def matrix(targets=TARGETS, level=30, floor=30, itemlv=30):
    z = relative(level, floor)
    rows = []
    for p in PATTERNS:
        for tag, k in [("", 0), *product("MKS", (2, 4))]:
            g, fee = build(make(p, tag, k, itemlv), level=level, floor=floor)
            for scene in targets:
                if scene.name == "stress":
                    score, r = pressure(g, scene, z)
                else:
                    r = fight(g, scene, True, z)
                    score = r["rate"]
                rows.append(
                    dict(
                        task=scene.name,
                        pattern=p,
                        tag=tag or "-",
                        rank=k,
                        fee=fee,
                        score=score,
                        **r,
                    )
                )
    return rows


def best(rows):
    result = []
    for task, tag in zip(("pack", "plate", "stress"), "MKS"):
        group = [r for r in rows if r["task"] == task]
        for label, subset in [
            ("all", group),
            ("restricted", [r for r in group if r["tag"] != tag]),
        ] + [
            (a + str(k), [r for r in group if r["tag"] == a and r["rank"] == k])
            for a, k in [("-", 0), *product("MKS", (2, 4))]
        ]:
            high = max(x["score"] for x in subset)
            winners = [r for r in subset if r["score"] == high and r["win"]]
            first = winners[0] if winners else {}
            result.append(
                dict(
                    task=task,
                    arm=label,
                    score=high,
                    wins=sum(r["win"] for r in subset),
                    ties=len(winners),
                    pattern=first.get("pattern"),
                    tag=first.get("tag"),
                    rank=first.get("rank"),
                    proc=first.get("proc"),
                    ms=first.get("ms"),
                )
            )
    return result


def phase5():
    primary = matrix()
    summary = best(primary)
    for task, tag in zip(("pack", "plate", "stress"), "MKS"):
        a, b = [x for x in summary if x["task"] == task][:2]
        print(task, a, b, flush=True)
        assert (
            a["tag"] == tag
            and a["proc"] > 0
            and 0 < b["score"] < a["score"]
            and (task != "stress" or a["score"] < 40)
        )
    diagnostics = []
    for key, floor, item in [("up5", 35, 30), ("up15", 45, 30), ("oldGear", 30, 20)]:
        diagnostics.extend(
            dict(case=key, **r) for r in best(matrix(floor=floor, itemlv=item))
        )
    matched = []
    for x in summary:
        if x["arm"] != "all":
            continue
        s = next(t for t in TARGETS if t.name == x["task"])
        if s.name == "stress":
            s = replace(s, incoming=x["score"])
        for mode in ("on", "mute", "refund"):
            party, fee = build(make(x["pattern"], x["tag"], x["rank"]), mode)
            matched.append(dict(task=s.name, arm=mode, fee=fee, **fight(party, s)))
    return dict(matrix=primary, best=summary, diagnostics=diagnostics, matched=matched)
