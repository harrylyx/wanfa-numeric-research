"""Read finished runs. Validate locks, coverage and frozen criteria. No fitting or simulation."""

from pathlib import Path
from collections import Counter, defaultdict
import csv, json, gzip, hashlib, math

ROOT = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_text())


def table(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (ROOT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=sorted(set().union(*(x.keys() for x in rows))))
        w.writeheader()
        w.writerows(rows)


def positive(row, threshold, metrics, adjust=True):
    return any(
        row[k]
        and float(row[k]) >= threshold
        and (not adjust or float(row[k + "_adj_lo"]) > 0)
        for k in metrics
    )


def validate(base, cfg):
    for p in base.glob("*.sha256"):
        if p.name == "reproducibility.sha256":
            continue
        for line in p.read_text().splitlines():
            h, name = line.split(None, 1)
            assert hashlib.sha256((base / name).read_bytes()).hexdigest() == h, name
    assert min(read(base / "development.json"), key=lambda r: r["loss"]) == read(
        base / "candidate.json"
    )
    d = cfg["development"]
    h = cfg["holdout"]
    assert not set(d["teams"]) & set(h["teams"]) and not set(d["enemies"]) & set(
        h["enemies"]
    )
    assert cfg["gates"] == read(ROOT / "gates.json")["gates"]
    sizes = {
        "development": len(d["candidates"]) * 24 * 6 * 24,
        "attributes": 11 * 3 * 2 * 256,
        "mechanisms": 5 * 2 * 2 * 3 * 256,
        "pressure": 6 * 24 * 256,
        "dependencies": 128 * 256,
        "qd": len(set(read(base / "qd-aliases.json").values())) * 18 * 8,
        "sensitivity": 21 * 72 * 8,
        "teams": 343 * 3 * 4,
    }
    if base.name == "v3":
        sizes.update(
            transfer=40 * 256,
            paths=50 * 256,
            two=24 * 256,
            confirmation=len(read(base / "qd.json")["all-"]["winners"]) * 18 * 256,
        )
    counts = {}
    for name, expected in sizes.items():
        with gzip.open(base / "raw" / (name + ".csv.gz"), "rt") as f:
            r = csv.reader(f)
            labels = next(r)
            i = labels.index("seed")
            j = labels.index("max_children")
            k = labels.index("max_events")
            groups = defaultdict(set)
            wins = Counter()
            peak = [0, 0]
            for row in r:
                key = tuple(row[:i])
                seed = int(row[i])
                assert seed not in groups[key]
                groups[key].add(seed)
                peak = [max(peak[0], int(row[j])), max(peak[1], int(row[k]))]
                wins[key] += int(row[i + 1])
            n = sum(map(len, groups.values()))
            assert n == expected and peak[0] <= 3 and peak[1] <= 128, (
                name,
                n,
                expected,
                peak,
            )
            for key, seeds in groups.items():
                start, count = {
                    "development": (d["seed"], 24),
                    "qd": (h["qd_seed"], 8),
                    "sensitivity": (d["seed"] + 10000, 8),
                    "teams": (
                        h["screen_seed"] + h["enemies"].index(key[3])
                        if name == "teams"
                        else 0,
                        1,
                    ),
                    "dependencies": (
                        h["sensitivity_seed"] + 1000 * (key[1] == "reopt"),
                        256,
                    ),
                    "transfer": (1260001, 256),
                    "confirmation": (1270001, 256),
                    "paths": (1280001, 256),
                    "two": (1300001, 256),
                }.get(name, (h["seed"], 256))
                assert (
                    len(seeds) == count
                    and min(seeds) == start
                    and max(seeds) == start + count - 1
                ), (name, key, min(seeds), len(seeds))
            if name == "pressure":
                for x in table(base / "pressure-cells.csv"):
                    assert wins[
                        (
                            "pressure",
                            "base",
                            x["team"],
                            x["enemy"],
                            x["p"],
                            "none",
                            "1",
                            "0",
                        )
                    ] == int(x["wins"])
            if name == "qd":
                contexts = Counter()
                for key, v in wins.items():
                    contexts[key[2:5]] += v
                assert sum(v == 0 for v in contexts.values()) == len(
                    read(base / "qd.json")["all-"]["unresolved"]
                )
            counts[name] = dict(rows=n, groups=len(groups), peak=peak)
    return counts


checks = []
snapshots = []
first = []
upgrades = []
useful = []
resources = []


def report(base):
    cfg = read(base / "gates.json")
    version = cfg["id"]
    g = cfg["gates"]
    out = dict(raw=validate(base, cfg))

    def gate(key, value, ok):
        checks.append(
            dict(
                version=version,
                gate=key,
                value=json.dumps(value, ensure_ascii=False, separators=(",", ":")),
                result="MISSING" if ok is None else "PASS" if ok else "FAIL",
            )
        )

    logs = (base / "raw/p0.log").read_text()
    assert "Ran 11 tests" in logs and "\nOK" in logs
    gate("regression", 11, True)
    if base.name in ("v2", "v3"):

        def children(events):
            addr = 60003072
            return (
                sum(x[1] == "taken" and addr < x[3] < addr + 256 for x in events)
                + int(
                    any(
                        x[1] == "taken" and addr + 256 <= x[3] < addr + 512
                        for x in events
                    )
                )
                + int(any(x[1] == "hit" and x[4] == addr + 512 for x in events))
            )

        events = (
            read(base / "raw/child-counterexample.json")["events"]
            if base.name == "v2"
            else read(base / "strict/counterexample.json")["legacy"]
        )
        actual = children(events)
        gate("root_proc_cap", actual, actual <= 3)
    else:
        gate("root_proc_cap", None, None)
    if base.name == "v3":
        for name, n in [("edges", 9), ("acceptance", 5), ("strict-tests", 25)]:
            log = (base / f"raw/{name}.log").read_text()
            assert f"Ran {n} tests" in log and "\nOK" in log
        assert children(read(base / "strict/counterexample.json")["strict"]) == 3
        push = table(base / "push-check.csv")
        assert {(int(r["seed"]), int(r["h"])) for r in push} == {
            (s, h) for s in range(67001, 67005) for h in [8, 24, 168]
        }
        gate(
            "legacy_push",
            sum(int(r["retries"]) for r in push if r["h"] == "168"),
            all(
                int(r["chain"]) <= 3
                and int(r["best"]) > 1
                and int(r["retries"]) > 0
                and float(r["minimum_s"]) >= 900
                for r in push
            ),
        )
    p = read(base / "pressure.json")
    gate("ordinary_min", p["0"]["win"], p["0"]["win"] >= g["ordinary_min"])
    gate(
        "ordinary_p50",
        p["0"]["median"],
        g["ordinary_p50"][0] <= p["0"]["median"] <= g["ordinary_p50"][1],
    )
    a = [p[str(x)]["win"] for x in cfg["pressure"][1:-1]]
    gate("mid", a, any(g["mid"][0] <= x <= g["mid"][1] for x in a))
    for k in ["1.6", "2.2"]:
        gate("max_win_" + k, p[k], p[k]["win"] <= g["max_win_" + k])
    attrs = table(base / "attribute-deltas.csv")
    for k in dict.fromkeys(x["stat"] for x in attrs):
        ys = [x for x in attrs if x["stat"] == k]
        hit = [
            [
                x["p"]
                for x in ys
                if positive(x, g["useful_stat"], ["win", "hp", "per_h"], adj)
            ]
            for adj in [False, True]
        ]
        gate("useful_stat." + k, dict(point=hit[0], adjusted=hit[1]), bool(hit[1]))
    mech = table(base / "mechanism-deltas.csv")
    for k in "ABDEF":
        rows = [x for x in mech if x["effect"] == k]
        win = []
        for adj in [False, True]:
            hit = []
            for pressure in ["1.6", "2.2"]:
                primary = [
                    x for x in rows if x["primary"] == "1" and x["p"] == pressure
                ]
                assert {x["vs"] for x in primary} == {"mute", "refund"}
                if all(
                    int(x["trigger"])
                    and positive(x, g["useful_mechanism"], ["win", "per_h"], adj)
                    for x in primary
                ):
                    hit.append(pressure)
            win.append(hit)
        cost = [
            x["p"]
            for x in rows
            if x["primary"] == "0"
            and x["vs"] == "refund"
            and any(
                x[z] and float(x[z]) <= -g["useful_mechanism"] for z in ["win", "per_h"]
            )
        ]
        gate(
            "useful_mechanism." + k,
            dict(point=win[0], adjusted=win[1], cost=cost),
            bool(win[1] and cost),
        )
    q = read(base / "qd.json")
    for mode in ["all", "advanced"]:
        z = q[mode + "-"]
        gate(mode + ".min_cells", z["cells"], len(z["cells"]) >= g["min_cells"])
        for restrict in ["", "eligible"]:
            z = q[mode + "-" + restrict]
            for k, val in [
                ("max_top_share", z["top"]),
                (
                    "max_single_effect_share",
                    max(z["incidence"].values()) if z["top"] else None,
                ),
            ]:
                gate(
                    mode + "-" + restrict + "." + k,
                    val,
                    val is not None and val <= g[k],
                )
    deps = table(base / "dependency-cells.csv")
    assert len(deps) == 128
    for pressure in ("1.6", "2.2"):
        for support in (False, True):
            dr = [
                r
                for r in deps[32:]
                if r["p"] == pressure and bool(set(r["team"]) & set("35")) == support
            ]
            v = Counter(
                (r["pair"] + "-" + r["guard"])
                for r in dr
                if float(r["win"]) >= g["viable"]
            )
            gate(
                "viable." + pressure + (".support" if support else ".other"),
                dict(cells=len(dr), viable=v),
                any(k.endswith("True") for k in v),
            )
    out["screen"] = {
        p: sum(
            r["p"] == p and float(r["win"]) >= g["viable"]
            for r in table(base / "ordered-screen.csv")
        )
        for p in ("0", "1.6", "2.2")
    }
    s = table(base / "sensitivity.csv")
    out["best_efficiency_change"] = max(
        float(x["per_h"]) / float(s[0]["per_h"]) - 1 for x in s
    )
    gate("two_neighborhoods", out["best_efficiency_change"], None)
    ledger = table(base / "ledger-check.csv")
    assert len(ledger) == 12 and {x["audit"] for x in ledger} == {"PASS"}
    assert {x["path"].split("-")[0] for x in ledger} == set(cfg["economic_policies"])
    out["battles"] = sum(int(x["battles"]) for x in ledger)
    gate("ledger", out["battles"], True)
    starts = []
    for entry in ledger:
        path = entry["path"]
        a = read(base / "raw" / (path + ".json"))
        end = a["rows"][-1]
        who = end["policy"]
        seed = end["seed"]
        assert seed == cfg["holdout"]["economic_seed"] or (
            seed == cfg["holdout"]["economic_seed"] + 1 and who in ("active", "low")
        )
        assert [x["h"] for x in a["rows"]] == [1, 8, 24, 168] + (
            [720, 2160]
            if base.name != "v2" and seed == cfg["holdout"]["economic_seed"]
            else []
        )
        assert end["head"] == entry["hash"] and end["battles"] == int(entry["battles"])
        assert all(
            x["pending"] == x["deleted"] == x["blocked_s"] == 0 for x in a["rows"]
        )
        snapshots.extend(dict(version=version, **r) for r in a["rows"])
        info = dict(version=version, policy=who, seed=seed, censor_s=end["h"] * 3600)
        starts.append(dict(**info, **a["first"]))
        for key, balance in a["balance"].items():
            income = a["source"].get(key, 0)
            spent = a["spent"].get(key, 0)
            assert income - spent == balance >= 0
            resources.append(
                dict(**info, asset=key, income=income, spent=spent, balance=balance)
            )
        for op in ["wash", "inherit", "enhance"]:
            obs = [(t / 1e6, uid, m) for t, k, uid, _, m in a["audit"] if k == op]
            assert (
                len(obs)
                == end[{"wash": "refits", "inherit": "inherit", "enhance": "ench"}[op]]
            )
            if obs:
                assert obs[0][2]["n"] == 256
            if base.name == "v3" and op == "wash":
                assert all(m["n"] == 256 for t, u, m in obs)
            last = 0
            for t, uid, m in obs:
                delta = m["delta"]
                assert m["useful"] == (
                    max(delta) >= g["wash_useful"]
                    and delta[0] >= -0.10
                    and delta[2] >= 0
                    and m["after"][2] > 0
                )
                if m["useful"]:
                    useful.append(
                        dict(
                            **info,
                            operation=op,
                            uid=uid,
                            at_s=t,
                            wait_s=t - last,
                            n=m["n"],
                        )
                    )
                    last = t
            upgrades.append(
                dict(
                    **info,
                    operation=op,
                    paid=len(obs),
                    useful=sum(m["useful"] for t, u, m in obs),
                    n256=sum(m["n"] == 256 for t, u, m in obs),
                    useful256=sum(m["n"] == 256 and m["useful"] for t, u, m in obs),
                    right_censored_s=info["censor_s"] - last,
                )
            )
    first.extend(starts)
    for key, fields in [
        ("first_item", ["drop"]),
        ("craft_or_enhance_funded", ["craft_funded", "enhance_funded"]),
        ("wash_funded", ["wash_funded"]),
    ]:
        vals = [min(r.get(k, math.inf) for k in fields) for r in starts]
        gate(
            key,
            max(vals) if all(map(math.isfinite, vals)) else None,
            max(vals) <= g[key],
        )
    low = [r.get("target2_equipped") for r in starts if r["policy"] == "low"]
    gate("low_two", low, len(low) == 2 and all(low))
    gate(
        "four_pity",
        1040 if base.name == "v3" else None,
        "test_actual_worst_case_four" in (base / "raw/acceptance.log").read_text()
        if base.name == "v3"
        else None,
    )
    gate("seven_day_paths", len(starts), True)
    gate(
        "90d_primary",
        sum(r["censor_s"] == 2160 * 3600 for r in starts),
        True if base.name != "v2" else None,
    )
    paid = [x for x in upgrades if x["version"] == version and x["operation"] == "wash"]
    out["wash"] = dict(
        paid=sum(x["paid"] for x in paid), useful=sum(x["useful"] for x in paid)
    )
    gate(
        "wash_useful_per_payment",
        out["wash"],
        out["wash"]["paid"] > 0 and out["wash"]["paid"] == out["wash"]["useful"],
    )
    # This reports exceptions to the R6 individual threshold, no new pass-rate target.
    if base.name == "v3":
        items = read(base / "path-items.json")
        out["low_first_visit"] = [
            r
            for r in table(base / "path-check.csv")
            if r["path"].startswith("low")
            and int(r["anchor"]) == items[r["path"]]["best"]
        ]
    if base.name == "v3":
        out["strict_diagnostic"] = dict(
            pairs=24 * 256,
            changed_cells=sum(
                r["old"] != r["new"] for r in table(base / "strict/effect.csv")
            ),
        )
    out["checks"] = [x for x in checks if x["version"] == version]
    out["freeze"] = all(x["result"] == "PASS" for x in out["checks"])
    (base / "gates-results.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )
    print(
        version,
        out["battles"],
        out["wash"],
        out["screen"],
        out["best_efficiency_change"],
        [x["gate"] for x in out["checks"] if x["result"] == "FAIL"],
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    for base in [ROOT, ROOT / "v2", ROOT / "v3"]:
        report(base)
    for name, rows in [
        ("gate-summary", checks),
        ("economy-snapshots", snapshots),
        ("economy-first", first),
        ("upgrade-audits", upgrades),
        ("useful-waits", useful),
        ("resources", resources),
    ]:
        write(name, rows)
