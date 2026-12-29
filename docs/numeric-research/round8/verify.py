"""No simulation: independently check sample sets, outcome aggregates and economic checkpoints."""

from pathlib import Path
from collections import Counter, defaultdict
import csv, json, hashlib, gzip, statistics as st, math, sys

R = Path(__file__).resolve().parent


def read(name):
    return json.loads((R / (name + ".json")).read_text())


def rows(name):
    with (R / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def write(name, data):
    with (R / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=sorted(set().union(*(r.keys() for r in data))))
        w.writeheader()
        w.writerows(data)


cfg = read("gates")
G = cfg["gates"]
checks = []


def gate(name, value, result):
    checks.append(
        dict(
            gate=name,
            value=json.dumps(value, separators=(",", ":")),
            result="MISSING" if result is None else "PASS" if result else "FAIL",
        )
    )


def check():
    assert __debug__
    for p in R.glob("*.sha256"):
        if p.name == "reproducibility.sha256":
            continue
        for line in p.read_text().splitlines():
            h, name = line.split(None, 1)
            assert hashlib.sha256((R / name).read_bytes()).hexdigest() == h, name
    assert G == read("../round7/gates")["gates"]
    assert read("candidate") == min(read("development"), key=lambda r: r["loss"])
    assert read("candidate")["variant"] == read("metrics")["variant"]
    D, H = cfg["development"], cfg["holdout"]
    assert not set(D["teams"]) & set(H["teams"])
    assert not set(D["enemies"]) & set(H["enemies"])
    assert all(sorted(x) == sorted(y) for x, y in zip(D["teams"], H["teams"]))
    for grid in [D, H]:
        assert Counter(("3" in t, "5" in t) for t in grid["teams"]) == Counter(
            {(False, False): 6, (True, False): 2, (False, True): 2, (True, True): 2}
        )
    logs = (R / "raw/final-tests.log").read_text()
    assert "Ran 31 tests" in logs and "\nOK" in logs
    gate("regression", 31, True)
    data = []
    for name, start, n, count in [
        (f"dev-{v}-paired", 2100001, 12, 546) for v in "STW"
    ] + [
        ("allocation", 2110001, 256, 84),
        ("paired", 2200001, 256, 546),
        ("teams", 2210001, 1, 4116),
        ("qd", 2220001, 8, 240 * 24),
        ("dependencies", 2230001, 256, 224),
        ("roles", 2250001, 256, 336),
        ("winner-check", 2270001, 256, None),
        ("owned", 2260001, 256, None),
    ]:
        raw = R / "raw" / (name + ".csv.gz")
        if name == "owned" and "--combat" in sys.argv:
            continue
        cells = defaultdict(set)
        wins = Counter()
        m = c = 0
        with gzip.open(raw, "rt") as f:
            rr = csv.reader(f)
            h = next(rr)
            i = h.index("seed")
            j = h.index("max_children")
            for r in rr:
                key = tuple(r[:i])
                s = int(r[i])
                assert s not in cells[key]
                cells[key].add(s)
                assert (
                    0 < int(r[i + 2]) <= 70000000
                    and 0 <= float(r[i + 3]) <= 1.00000001
                    and 0 <= float(r[i + 4]) <= 1.00000001
                )
                wins[key] += int(r[i + 1])
                c = max(c, int(r[j]))
                m = max(m, int(r[j + 1]))
        for k, seeds in cells.items():
            lo = start
            if name == "teams":
                lo += H["enemies"].index(k[3])
            if name == "dependencies" and k[1] == "reopt":
                lo += 1000
            assert min(seeds) == lo and max(seeds) == lo + n - 1 and len(seeds) == n, (
                name,
                k,
            )
        assert cells and c <= 3 and m <= 128 and (not count or len(cells) == count), (
            name,
            len(cells),
        )
        data.append(
            dict(
                name=name,
                groups=len(cells),
                n=n,
                rows=len(cells) * n,
                max_children=c,
                max_events=m,
            )
        )
        if name == "paired":
            for x in rows("pressure-cells"):
                k = (
                    "pressure",
                    "base",
                    x["team"],
                    x["enemy"],
                    x["p"],
                    "none",
                    "1",
                    "0",
                )
                assert wins[k] == int(x["wins"])
            for x in rows("mechanism-cells"):
                k = (
                    x["effect"],
                    x["arm"],
                    x["team"],
                    x["enemy"],
                    x["p"],
                    "none",
                    "1",
                    "1",
                )
                assert wins[k] == int(x["wins"])
            for x in rows("attribute-deltas"):
                for arm, val in [("stat", "wins"), ("control", "base")]:
                    k = (
                        x["stat"] + "-" + x["tier"],
                        x[arm],
                        x["team"],
                        x["enemy"],
                        x["p"],
                        "none",
                        "1",
                        "0",
                    )
                    assert wins[k] == int(x[val])
        if name == "qd":
            contexts = Counter()
            for k, v in wins.items():
                contexts[k[2:5]] += v
            assert len(contexts) == 24 and sum(not v for v in contexts.values()) == len(
                read("qd")["all-"]["unresolved"]
            )
    write("samples", data)
    gate(
        "root_proc_cap",
        max(x["max_children"] for x in data),
        all(x["max_children"] <= 3 for x in data),
    )
    gate(
        "events",
        max(x["max_events"] for x in data),
        all(x["max_events"] <= 128 for x in data),
    )
    p = read("pressure")
    for k, x in p.items():
        assert x["win"] == sum(
            int(r["wins"]) for r in rows("pressure-cells") if r["p"] == k
        ) / (48 * 256)
    gate(
        "ordinary",
        p["0"],
        p["0"]["win"] >= G["ordinary_min"]
        and G["ordinary_p50"][0] <= p["0"]["median"] <= G["ordinary_p50"][1],
    )
    mid = [x["win"] for k, x in p.items() if k not in ("0", "2.2")]
    gate("middle", mid, any(G["mid"][0] <= x <= G["mid"][1] for x in mid))
    for k in ["1.6", "2.2"]:
        gate(k, p[k], p[k]["win"] <= G["max_win_" + k])
    d = read("metrics")
    for key in sorted(set(x["stat"] for x in rows("attribute-deltas"))):
        tiers = {
            str(i): [
                x["p"]
                for x in rows("attribute-deltas")
                if x["stat"] == key and x["tier"] == str(i) and x["passed"] == "True"
            ]
            for i in (1, 3, 5)
        }
        assert bool(tiers["3"]) == (key in d["attributes"])
        gate("stat." + key, tiers, bool(tiers["3"]))
    for k in "ABDEF":
        gate(
            "effect." + k,
            dict(gain=k in d["gain"], cost=k in d["cost"]),
            k in d["effects"],
        )
    for mode in ["advanced", "all"]:
        for suffix in ["", "eligible"]:
            key = mode + "-" + suffix
            z = read("qd")[key]
            gate(key + ".cells", z["cells"], len(z["cells"]) >= G["min_cells"])
            gate(
                key + ".top",
                z["top"],
                z["top"] is not None and z["top"] <= G["max_top_share"],
            )
            gate(
                key + ".incidence",
                z["incidence"],
                bool(z["winners"])
                and max(z["incidence"].values()) <= G["max_single_effect_share"],
            )
    for pressure in ("1.6", "2.2"):
        for sup in [True, False]:
            a = [
                x
                for x in rows("dependency-cells")[32:]
                if bool(set(x["team"]) & set("35")) == sup and x["p"] == pressure
            ]
            options = Counter(
                x["pair"] + x["guard"] for x in a if float(x["win"]) >= G["viable"]
            )
            gate(
                "viable." + pressure + "." + str(sup),
                options,
                any(x.endswith("True") for x in options),
            )
    gate("two_neighborhoods", None, None)
    if "--combat" not in sys.argv:
        economy()
    write("results", checks)
    print(
        "rows",
        sum(x["rows"] for x in data),
        "failures",
        [x["gate"] for x in checks if x["result"] != "PASS"],
    )


def economy():
    push = rows("push-check")
    assert len(push) == 12
    gate(
        "retry",
        sum(int(x["retries"]) for x in push if x["h"] == "168"),
        all(
            int(x["chain"]) <= 3 and float(x["minimum_s"]) >= 900 and int(x["best"]) > 1
            for x in push
        ),
    )
    snapshots = []
    first = []
    purchases = []
    audits = []
    ledgers = []
    for policy, seed in [(p, 2240001) for p in cfg["economic_policies"]] + [
        (p, 2240002) for p in ("active", "low")
    ]:
        name = f"raw/{policy}-{seed}"
        a = read(name)
        r = a["rows"][-1]
        assert read(name + "-7d")["rows"] == a["rows"][:4]
        assert [x["h"] for x in a["rows"]] == [1, 8, 24, 168] + (
            [720, 2160] if seed == 2240001 else []
        )
        assert all(
            x["hot"] <= 480
            and x["cold"] <= 200000
            and x["pending"] == x["blocked_s"] == x["deleted"] == 0
            and x["hot"] + x["cold"] == x["drops"] + x["craft"]
            for x in a["rows"]
        )
        for k in set(a["source"]) | set(a["spent"]) | set(a["balance"]):
            assert (
                a["balance"].get(k, 0)
                == a["source"].get(k, 0) - a["spent"].get(k, 0)
                >= 0
            )
        if policy in ("fixed", "auto"):
            assert not sum(
                r[k]
                for k in [
                    "refits",
                    "ench",
                    "inherit",
                    "craft",
                    "equip",
                    "pet",
                    "companion",
                ]
            )
        assert len(a["chunks"]) == r["seq"] // 4096
        seen = Counter()
        t = seq = 0
        with gzip.open(R / (name + ".jsonl.gz"), "rt") as f:
            for line in f:
                n, wall, active, op, d, payload = json.loads(line)
                assert seq < n <= r["seq"] and t <= wall
                t = wall
                seq = n
                seen[op] += 1
                if op == "first":
                    assert payload[1] == seen[op]
        assert (
            seen["first"] == r["best"]
            and seen["batch_wash"] == r["refits"]
            and seen["batch_inherit"] == r["inherit"]
            and seen["batch_enhance"] == r["ench"]
        )
        snapshots += a["rows"]
        first.append(
            dict(policy=policy, seed=seed, censor_s=r["h"] * 3600, **a["first"])
        )
        ledgers.append(
            dict(
                policy=policy,
                seed=seed,
                events=r["seq"],
                head=r["head"],
                battles=r["battles"],
                balance=True,
                first=seen["first"],
                chunks=len(a["chunks"]),
            )
        )
        for op in ["wash", "enhance", "inherit"]:
            paid = [(t, ids, q) for t, k, ids, p, q in a["audit"] if k == op]
            assert len(paid) == seen["batch_" + op]
            if paid:
                assert paid[0][2]["n"] == 256
            last = 0
            for t, ids, q in paid:
                if op == "wash":
                    assert q["n"] == 256
                single = q.get("first_item", q)
                assert q["useful"] == (
                    max(q["delta"]) >= G["wash_useful"]
                    and q["delta"][0] >= -0.1
                    and q["delta"][2] >= 0
                    and q["after"][2] > 0
                )
                audits.append(
                    dict(
                        policy=policy,
                        seed=seed,
                        op=op,
                        t=t / 1e6,
                        n=q["n"],
                        items=len(ids),
                        first_item=int(single["useful"]),
                        useful=int(q["useful"]),
                        wait=(t - last) / 1e6 if q["useful"] else None,
                        **q["cost"],
                    )
                )
                if q["useful"]:
                    last = t
            purchases.append(
                dict(
                    policy=policy,
                    seed=seed,
                    op=op,
                    paid=len(paid),
                    items=sum(len(ids) for t, ids, q in paid),
                    useful=sum(q["useful"] for t, ids, q in paid),
                    first_success=int(paid[0][2]["useful"]) if paid else None,
                    first_single=int(paid[0][2].get("first_item", paid[0][2])["useful"])
                    if paid
                    else None,
                    censored_s=r["h"] * 3600 - last / 1e6,
                )
            )
    for name, data in [
        ("snapshots", snapshots),
        ("first", first),
        ("orders", purchases),
        ("payments", audits),
        ("ledger", ledgers),
    ]:
        write(name, data)
    gate("ledger", sum(r["battles"] for r in ledgers), len(ledgers) == 12)
    for k, tags in [
        ("first_item", ["drop"]),
        ("craft_or_enhance_funded", ["craft_funded", "enhance_funded"]),
        ("wash_funded", ["wash_funded"]),
    ]:
        m = max(min(r.get(t, math.inf) for t in tags) for r in first)
        gate(k, m, m <= G[k])
    for op in ["wash", "inherit", "enhance"]:
        g = [x for x in purchases if x["op"] == op and x["paid"]]
        print(
            op,
            {
                k: sum(x[k] for x in g)
                for k in ["paid", "useful", "items", "first_success", "first_single"]
            },
            len(g),
        )
        if op == "wash":
            gate(
                "wash_exceptions",
                sum(x["paid"] - x["useful"] for x in g),
                bool(g) and all(x["paid"] == x["useful"] for x in g),
            )
    for x in first:
        if x["policy"] == "low":
            z = [
                r
                for r in rows("owned-deltas")
                if r["path"] == f"low-{x['seed']}"
                and r["label"] == "exact2"
                and r["where"] == "current"
                and r["vs"] == "refund"
            ]
            gate(
                "low2." + str(x["seed"]),
                [r["wins"] for r in z],
                "target2_equipped" in x
                and any(int(r["wins"]) >= 256 * G["viable"] for r in z),
            )
    gate(
        "four_pity",
        1040,
        "test_actual_worst_case_four" in (R / "raw/final-tests.log").read_text(),
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    check()
