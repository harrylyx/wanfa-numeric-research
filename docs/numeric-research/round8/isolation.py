"""Conditional substitution, selected-build recheck and inventory-derived tests."""

from experiments import *
from journey import unpack


def roles():
    w = Raw("roles")
    g = [kit(int(r), i) for i, r in enumerate("016")]
    rows = []
    pairs = []
    for e, p in itertools.product(H["enemies"], [1.6, 2.2]):
        z = {}
        for role, pet in itertools.product(range(7), PETS):
            t = "01" + str(role)
            z[role, pet] = w.collect(
                "roles", "third", t, e, p, team(t, g), pet, start=2250001
            )
            rows.append(dict(team=t, pet=pet, enemy=e, p=p, **stat(z[role, pet])))
        for (role, pet), x in z.items():
            for kind, key in [("third", (6, pet)), ("pet", (role, "none"))]:
                if key == (role, pet):
                    continue
                pairs.append(
                    dict(
                        team="01" + str(role),
                        pet=pet,
                        enemy=e,
                        p=p,
                        vs=kind,
                        **compare(x, z[key], 1704),
                    )
                )
    w.close()
    write("roles", rows)
    write("role-deltas", pairs)


def winners():
    groups = defaultdict(lambda: defaultdict(Counter))
    with gzip.open(OUT / "qd.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            d = groups[r["team"], r["enemy"], float(r["p"])][r["arm"]]
            d["wins"] += int(r["win"])
            d["time"] += int(r["us"]) + REST
    raw = Raw("winner-check")
    rows = []
    for (t, e, p), g in groups.items():
        score = {b: d["wins"] * 3600 * U / d["time"] for b, d in g.items()}

        def best(ban):
            choices = {b: v for b, v in score.items() if not set(b[:2]) & set(ban)}
            v = max(choices.values())
            return sorted(b for b, w in choices.items() if abs(w - v) < 1e-8)

        full = best("")
        if score[full[0]] == 0:
            continue
        restricted = best("DF")
        # A full tie at zero is unresolved. Preserve it and identify one fixed representative for validation.
        if not score[restricted[0]]:
            restricted = restricted[:1]
        z = {}
        for b in sorted(set(full + restricted)):
            pair, form, profile = b.split("-")
            a = team(t, builds(t, pair, int(form), profile))
            z[b] = raw.collect("winner", b, t, e, p, a, start=2270001)
        for b, c in itertools.product(full, restricted):
            rows.append(
                dict(
                    team=t,
                    enemy=e,
                    p=p,
                    overall=b,
                    noDF=c,
                    original=score[b],
                    restricted=score[c],
                    wins=stat(z[b])["wins"],
                    control=stat(z[c])["wins"],
                    **compare(z[b], z[c], max(72, 72 * len(full) * len(restricted))),
                )
            )
    raw.close()
    write("winner-check", rows)


def owned():
    raw = Raw("owned")
    rows = []
    deltas = []
    for path in (
        "low-2240001",
        "low-2240002",
        "set-2240001",
        "alternate-2240001",
        "active-2240001",
    ):
        doc = json.loads((OUT / (path + ".json")).read_text())
        for key, s in doc["loadouts"].items():
            if (key == "day7") != path.startswith("active"):
                continue
            tag = "E" if path.startswith("alternate") else "F"
            original = [[unpack(x) for x in g] for g in s["gear"]]

            def sample(arm, gear, ids, pet, f, p, zero=False, mode="on"):
                roster = [s["roster"][str(i)] for i in ids]
                rank = lambda i: 0 if zero else s["stars"].get(str(i), 0)
                party = tuple(
                    hero(
                        uid,
                        role,
                        gear[i],
                        s["level"],
                        f,
                        rank(uid),
                        want=""
                        if (
                            (mode == "refund" and i == 0)
                            or (tag == "E" and any(x.tag == "F" for x in gear[i]))
                        )
                        else None,
                        off=mode == "mute" and i == 0,
                    )
                    for i, (uid, role) in enumerate(zip(ids, roster))
                )
                z = []
                t = "".join(map(str, roster))
                for seed in range(2260001, 2260257):
                    r = fight(
                        party,
                        "ward",
                        seed,
                        p,
                        CFG,
                        pet,
                        True,
                        True,
                        rank(pet),
                        scale(s["level"], f),
                    )
                    raw.w.writerow(
                        [path + "-" + key, arm, t, "ward", p, pet, 1, 1, seed, *r]
                    )
                    z.append(r)
                rows.append(
                    dict(
                        path=path,
                        key=key,
                        team=t,
                        pet=pet,
                        arm=arm,
                        level=s["level"],
                        best=s["best"],
                        anchor=f,
                        p=p,
                        tag=party[0].effect,
                        tier=party[0].tier,
                        **stat(z),
                    )
                )
                return z

            for where, f in [("current", s["best"]), ("aligned", s["level"])]:
                if key == "day7":
                    for zero in [True, False]:
                        for i, pet in itertools.product(
                            sorted(set(map(int, s["roster"])) - {0, 1}),
                            ["none"] + s["pets"],
                        ):
                            sample(
                                f"{where}-{i}-{zero}",
                                original,
                                [0, 1, i],
                                pet,
                                f,
                                2.2,
                                zero,
                            )
                    continue
                for p in [1.6, 2.2]:
                    for label in ["actual", "exact2"] if key == "2" else ["actual"]:
                        gear = [g[:] for g in original]
                        if label == "exact2":
                            target = [
                                x.slot for x in gear[0] if x.tag == tag and x.q == 4
                            ]
                            for j in target[2:]:
                                gear[0][j] = unpack(s["spares"][j])
                            assert node(gear[0])[:2] == (2, tag)
                        assert len({x.uid for g in gear for x in g}) == 18
                        z = {
                            m: sample(
                                f"{where}-{label}-{m}",
                                gear,
                                s["ids"],
                                s["pet"],
                                f,
                                p,
                                mode=m,
                            )
                            for m in ["on", "mute", "refund"]
                        }
                        for m in ["mute", "refund"]:
                            deltas.append(
                                dict(
                                    path=path,
                                    key=key,
                                    where=where,
                                    p=p,
                                    label=label,
                                    vs=m,
                                    wins=stat(z["on"])["wins"],
                                    control=stat(z[m])["wins"],
                                    **compare(z["on"], z[m], 288),
                                )
                            )
    raw.close()
    write("owned", rows)
    write("owned-deltas", deltas)


if __name__ == "__main__":
    import sys

    {"roles": roles, "winners": winners, "owned": owned}[sys.argv[1]]()
