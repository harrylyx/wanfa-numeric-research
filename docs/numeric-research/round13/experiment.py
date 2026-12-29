from careers import d, fight, ROOT
from scenes12 import panel as new
from itertools import permutations, product
import csv, json, sys, hashlib, subprocess

teams = {
    "guard": ((14, 0, 0), "12"),
    "plain": ((14, 0, 0), "0"),
    "shield": ((140, 0, 0), "0"),
    "mix": ((114, 72, 30), "0"),
    "K": ((72, 72, 72), "1"),
    "M": ((30, 30, 30), "12"),
}
actions = (
    ["---"]
    + ["-" * i + c + "-" * (2 - i) for c in "LTH" for i in range(3)]
    + ["".join(a) for a in permutations("LTH")]
)


def check(file):
    for line in (ROOT / file).read_text().splitlines():
        h, f = line.split("  ", 1)
        assert hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h, f


def save(name, rows):
    with (ROOT / "raw" / (name + ".csv")).open("x") as file:
        w = csv.DictWriter(file, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def trial(p, k, roles, seed=0):
    combo, pos = teams[k]
    g, f, _ = d.party(p, combo)

    def run(e):
        return fight(g, e, posture=pos, roles=roles, factor=f)

    cfg = new(seed)[0] if seed else d.stages(90)
    meta = dict(
        seed=seed, panel=p, team=k, id=d.encode(combo), posture=pos, roles=roles
    )
    x = [run(e) for e in d.scenes(cfg)]
    rows = []
    for name, z in zip(d.TASKS, x):
        r = z.copy()
        s = r.pop("stats")
        rows.append(
            {
                **meta,
                "task": name,
                **r,
                **{
                    key: s[key]
                    for key in (
                        "actions",
                        "L",
                        "T",
                        "H",
                        "budget",
                        "direct",
                        "split",
                        "overkill",
                        "spentT",
                        "block_credit",
                        "spentH",
                        "heal_credit",
                    )
                },
            }
        )
    out = dict(
        **meta,
        flags="".join("C" if d.time_ms(r) else "D" if r["win"] else "L" for r in x),
        route=d.costs(x)[3],
        **dict(zip(d.TASKS, d.costs(x))),
    )
    if not seed:
        ok = [
            i
            for i in range(161)
            if d.time_ms(run(d.Scene("stress", 1, 1560, 0, i / 4)))
        ]
        out.update(
            limit=max(ok) / 4,
            holes=[i / 4 for i in range(max(ok)) if i not in ok],
            censored=160 in ok,
            grid="".join("1" if i in ok else "0" for i in range(161)),
        )
    return out, rows


def stage(transfer):
    check("protocol.sha256")
    check("dev.sha256")
    assert json.loads((d.OUT / "decision.json").read_text())["structural"]
    if transfer:
        check("picks.sha256")
        assert json.loads((ROOT / "raw/decision.json").read_text())["next"]
    else:
        subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "test_roles"], cwd=ROOT, check=True
        )
    results = []
    raw = []
    for seed, p, k in product(
        range(7013001, 7013013) if transfer else [0], ["base", "lag"], teams
    ):
        for a in actions:
            row, detail = trial(p, k, a, seed)
            if a == "---":
                ref = row
            row["pack_gain"] = (
                ref["pack"] - row["pack"] if row["pack"] and ref["pack"] else None
            )
            if not transfer:
                row["limit_gain"] = row["limit"] - ref["limit"]
            results.append(row)
            raw += detail
    stem = "hold" if transfer else "dev"
    save(stem, results)
    save(stem + "_events", raw)
    if not transfer:
        ok = {}
        for a in "LTH":
            key = "pack_gain" if a == "L" else "limit_gain"
            vals = [
                x[key]
                for x in results
                if x["roles"].count("-") == 2 and a in x["roles"] and x[key] != None
            ]
            ok[a] = max(vals) > 0
            print(a, min(vals), max(vals), sum(v > 0 for v in vals), len(vals))
        ok["guard"] = any(
            x["team"] == "guard"
            and "-" not in x["roles"]
            and x["panel"] == "lag"
            and x["route"]
            for x in results
        )
        with (ROOT / "raw/decision.json").open("x") as f:
            json.dump(dict(gates=ok, next=all(ok.values()), formal=False), f, indent=2)
        print(ok)
    else:
        pairs = []
        for p, k, a in product(["base", "lag"], teams, actions):
            z = [r for r in results if (r["panel"], r["team"], r["roles"]) == (p, k, a)]
            base = [
                r
                for r in results
                if (r["panel"], r["team"], r["roles"]) == (p, k, "---")
            ]
            assert len(z) == 12 and [r["seed"] for r in z] == [r["seed"] for r in base]
            pairs.append(
                dict(
                    panel=p,
                    team=k,
                    roles=a,
                    clears=sum(bool(r["route"]) for r in z),
                    loss=sum("L" in r["flags"] for r in z),
                    gained=sum(
                        bool(r["route"]) and not b["route"] for r, b in zip(z, base)
                    ),
                    lost=sum(
                        bool(b["route"]) and not r["route"] for r, b in zip(z, base)
                    ),
                    pack_faster=sum((r["pack_gain"] or 0) > 0 for r in z),
                    pack_slower=sum((r["pack_gain"] or 0) < 0 for r in z),
                )
            )
        save("pairs", pairs)
    print(stem, len(results), len(raw))


if __name__ == "__main__":
    assert sys.argv[1:] in [["dev"], ["transfer"]]
    stage(sys.argv[1] == "transfer")
