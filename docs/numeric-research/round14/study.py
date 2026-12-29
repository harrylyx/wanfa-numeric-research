from policy import ROOT, d, teams, POLICIES
from engine import fight
from scenes12 import panel
from itertools import product, permutations
import csv, sys, json, hashlib

OUT = ROOT / "raw"
STACK = ["".join(v) for v in product("-H", repeat=3)]
MIX = ["".join(v) for v in permutations("LTH")]
ROLES = STACK + MIX + [v.replace("H", "-") for v in MIX]


def load(f):
    with f.open() as fd:
        return list(csv.DictReader(fd))


def read(k):
    return load(OUT / (k + ".csv"))


def key(x):
    return x["panel"], x["team"], x["roles"]


OLD = {key(x): x for x in load(ROOT.parent / "round13/raw/dev.csv")}
CASES = {k for k, x in OLD.items() if x["holes"] != "[]"}
assert len(CASES) == 9


def save(k, data):
    with (OUT / (k + ".csv")).open("x") as f:
        w = csv.DictWriter(f, fieldnames=data[0])
        w.writeheader()
        w.writerows(data)


def check(file):
    for row in (ROOT / file).read_text().splitlines():
        h, p = row.split("  ", 1)
        assert hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h, p


def run(k, policy, seed):
    p, team, roles = k
    combo, pos = teams[team]
    g, f, _ = d.party(p, combo)

    def trial(scene):
        r = fight(g, scene, posture=pos, roles=roles, factor=f, policy=policy)
        s = r["stats"]
        assert (
            abs(s["budget"] - s["direct"] - s["split"] - s["spentT"] - s["spentH"])
            < 1e-7
        )
        if policy[0] == "B":
            assert abs(s["spentH"] - s["heal_credit"]) < 1e-7
        return r

    cfg = panel(seed)[0] if seed else d.stages(90)
    z = [trial(e) for e in d.scenes(cfg)]

    def sums(name):
        return sum(r["stats"][name] for r in z)

    row = dict(
        seed=seed,
        panel=p,
        team=team,
        roles=roles,
        policy=policy,
        original_gap=int(k in CASES),
        flags="".join("C" if d.time_ms(r) else "D" if r["win"] else "L" for r in z),
        route=d.costs(z)[3],
        completion=sum(r["ms"] + 3000 for r in z) if all(r["win"] for r in z) else 0,
        ms=[r["ms"] for r in z],
        alive=[r["alive"] for r in z],
        removed=[r["removed"] for r in z],
        deaths=[r["deaths"] for r in z],
        casts=sums("H"),
        spent=sums("spentH"),
        used=sums("heal_credit"),
        healed=sum(r["healed"] for r in z),
    )
    if seed:
        return row
    grid = "".join(
        "C" if d.time_ms(r) else "D" if r["win"] else "L"
        for r in (trial(d.Scene("stress", 1, 1560, 0, i / 4)) for i in range(161))
    )
    top = grid.rfind("C")
    safe = next((i for i, v in enumerate(grid) if v != "C"), len(grid)) - 1
    row.update(safe=safe / 4, top=top / 4, holes=top + 1 - grid.count("C"), grid=grid)
    if k in OLD and policy in ("AF", "--"):
        assert "".join("1" if v == "C" else "0" for v in grid) == OLD[k]["grid"]
        assert row["route"] == int(OLD[k]["route"])
    return row


def pairs(data, versions):
    rows = []
    for seed, p, t, a in product(
        sorted({x[0] for x in data}),
        ("base", "lag"),
        teams,
        [r for r in ROLES if "H" in r],
    ):
        for v in versions:
            x = data[seed, p, t, a, v]
            for ref, b in [("ordinary", a.replace("H", "-")), ("old", a)] + [
                ("drop" + str(i), a[:i] + "-" + a[i + 1 :])
                for i in range(3)
                if a[i] == "H" and a.count("H") > 1
            ]:
                y = data[
                    seed, p, t, b, "AF" if ref == "old" else v if "H" in b else "--"
                ]
                r = {
                    k: x[k]
                    for k in [
                        "seed",
                        "panel",
                        "team",
                        "roles",
                        "policy",
                        "original_gap",
                    ]
                }
                r.update(
                    ref=ref,
                    other=b,
                    change=int(bool(x["route"])) - int(bool(y["route"])),
                    common=int(bool(x["route"] and y["route"])),
                    neither=int(not x["route"] and not y["route"]),
                    both_loss=int("L" in x["flags"] and "L" in y["flags"]),
                    extra_ms=x["route"] - y["route"]
                    if x["route"] and y["route"]
                    else None,
                    extra_completion=x["completion"] - y["completion"]
                    if x["completion"] and y["completion"]
                    else None,
                    cast_delta=x["casts"] - y["casts"],
                )
                if not seed:
                    r.update(
                        safe_delta=x["safe"] - y["safe"],
                        saved=sum(
                            i == "C" and j != "C" for i, j in zip(x["grid"], y["grid"])
                        ),
                        lost=sum(
                            i != "C" and j == "C" for i, j in zip(x["grid"], y["grid"])
                        ),
                        rescued_holes=sum(
                            i == "C" and j != "C"
                            for i, j in zip(
                                x["grid"], y["grid"][: y["grid"].rfind("C") + 1]
                            )
                        ),
                        both_fail_grid=sum(
                            i == "L" and j == "L" for i, j in zip(x["grid"], y["grid"])
                        ),
                    )
                rows.append(r)
    return rows


def study(hold):
    check("dev.sha256")
    check("protocol.sha256")
    if hold:
        check("diagnostic.sha256")
    data = {}
    versions = ("AF", "BR") if hold else POLICIES
    for seed, p, t, a in product(
        range(7140001, 7140013) if hold else [0], ("base", "lag"), teams, ROLES
    ):
        for v in versions if "H" in a else ["--"]:
            data[seed, p, t, a, v] = run((p, t, a), v, seed)
    name = "hold" if hold else "dev"
    save(name, list(data.values()))
    paired = pairs(data, versions)
    save(name + "_pairs", paired)
    print(name, len(data), len(paired))
    if hold:
        return
    focus = [
        r
        for r in paired
        if r["policy"] == "BR" and r["original_gap"] and r["ref"] == "old"
    ]
    assert len(focus) == 9
    gates = dict(
        continuous=all(r["safe_delta"] >= 0 for r in focus),
        rescued=sum(r["rescued_holes"] for r in focus) > sum(r["lost"] for r in focus),
        fixed=all(r["change"] >= 0 for r in focus),
        single=any(
            r["ref"] == "ordinary"
            and r["policy"] == "BR"
            and r["roles"] in STACK
            and r["roles"].count("H") == 1
            and r["safe_delta"] > 0
            for r in paired
        ),
    )
    print(gates)
    with (OUT / "decision.json").open("x") as f:
        json.dump(
            dict(gates=gates, local=all(gates.values()), formal=False), f, indent=2
        )


if __name__ == "__main__":
    assert sys.argv[1:] in (["dev"], ["hold"])
    study(sys.argv[1] == "hold")
