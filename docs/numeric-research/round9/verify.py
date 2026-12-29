"""Audit the locked development screen. Never starts a simulation or a holdout."""

from bounds import rows
from experiments import *
import hashlib


def doc(name):
    return json.loads((ROOT / (name + ".json")).read_text())


def check_hash(path):
    lines = (ROOT / path).read_text().splitlines()
    for line in lines:
        digest, name = line.split("  ", 1)
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    return len(lines)


def samples():
    counts = []
    sizes = {
        "common": (3100001, 12, 486),
        "curves": (3111001, 12, 396),
        "ablation": (3110001, 12, 544),
        "forge": (3130001, 256, 132),
        "owned": (3150001, 32, 136),
    }
    for v in "BR":
        sizes[v + "-archive"] = (3120001, 4, 1488)
        sizes[v + "-mechanism"] = (3100001, 12, 60)
    assert set(OUT.glob("*.csv.gz")) == {OUT / (k + ".csv.gz") for k in sizes}
    for key, (start, n, cells) in sizes.items():
        seen = defaultdict(set)
        peak = root = 0
        with gzip.open(OUT / (key + ".csv.gz"), "rt") as f:
            for r in csv.DictReader(f):
                label = tuple(list(r.values())[:8])
                seed = int(r["seed"])
                assert (
                    seed not in seen[label]
                    and seed < 3900001
                    and r["enemy"] not in H["enemies"]
                )
                seen[label].add(seed)
                assert int(r["win"]) == int(r["failure"] == "win")
                assert all(
                    0 <= float(r[k]) <= 1.0000001 for k in ["hp", "alive", "enemy_hp"]
                )
                assert 0 < int(r["us"]) <= 70 * U
                peak = max(peak, int(r["max_events"]))
                root = max(root, int(r["max_children"]))
        for old in [False, True] if key == "owned" else [False]:
            groups = [
                s
                for label, s in seen.items()
                if label[0].startswith("historical-") == old
            ]
            a, b, c = (2260001, 256, 24) if old else (start, n, cells)
            assert len(groups) == c and all(
                s == set(range(a, a + b)) for s in groups
            ), (key, len(groups))
            counts.append(
                dict(
                    file=key,
                    first=a,
                    n=b,
                    cells=c,
                    battles=b * c,
                    file_peak=peak,
                    file_root=root,
                )
            )
    write("samples", counts)
    return counts


def journeys():
    snapshots = []
    orders = []
    summary = []
    for name in ["active", "low", "alternate", "enhance"]:
        path = "raw/" + name + "-3140001"
        d = doc(path)
        for k in set(d["source"]) | set(d["balance"]) | set(d["spent"]):
            assert (
                d["source"].get(k, 0) - d["spent"].get(k, 0)
                == d["balance"].get(k, 0)
                >= 0
            )
        assert [x["h"] for x in d["rows"]] == [1, 8, 24, 168]
        assert d["rows"] == doc(path + "-7d")["rows"]
        paid = Counter()
        with gzip.open(ROOT / (path + ".jsonl.gz"), "rt") as f:
            for line in f:
                seq, wall, active, op, delta, x = json.loads(line)
                if op.startswith("batch_"):
                    paid[op[6:]] += 1
        last = d["rows"][-1]
        assert (
            last["active_s"] == 403200
            and not last["pending"]
            and not last["deleted"]
            and last["seed"] == 3140001
        )
        assert last["hot"] + last["cold"] == last["drops"] + last["craft"]
        snapshots += d["rows"]
        a = d["first"]
        summary.append(
            dict(
                policy=name,
                **{
                    k: a.get(k)
                    for k in (
                        "drop",
                        "craft_funded",
                        "enhance_funded",
                        "wash_funded",
                        "wash_item",
                        "equipped",
                        "enhance_used",
                        "inherit_used",
                        "wash_used",
                        "set2_owned",
                        "set4_owned",
                        "target2_equipped",
                        "target4_equipped",
                    )
                },
            )
        )
        for op in ["enhance", "inherit", "wash"]:
            q = [x for _, o, _, _, x in d["audit"] if o == op]
            assert len(q) == paid[op]
            if q:
                assert q[0]["n"] == 256
            if op == "wash":
                assert all(x["n"] == 256 for x in q)
            orders.append(
                dict(
                    policy=name,
                    op=op,
                    rejected=sum(o == "reject_" + op for _, o, *_ in d["audit"]),
                    paid=len(q),
                    useful=sum(x["useful"] for x in q),
                    first_single=q[0].get("first_item", q[0])["useful"] if q else None,
                )
            )
    write("orders", orders)
    write("snapshots", snapshots)
    write("first", summary)
    return summary, orders, sum(x["battles"] for x in snapshots if x["h"] == 168)


def screen():
    for lock in ["prereg", "core", "study", "archive", "forge", "paths"]:
        check_hash(lock + ".sha256")
    log = (OUT / "final-tests.log").read_text()
    assert "Ran 37 tests" in log and "\nOK\n" in log and log.count(" ... ok") == 37
    sample = samples()
    summary, orders, battles = journeys()
    gates = []

    def gate(scope, key, ok, value):
        gates.append(
            dict(
                scope=scope,
                gate=key,
                outcome="UNTESTED" if ok is None else "MET_DEV" if ok else "FAIL_DEV",
                value=json.dumps(value, separators=(",", ":")),
            )
        )

    gate("core", "regression", True, 37)
    for k, cap in [("file_peak", 128), ("file_root", 3)]:
        high = max(s[k] for s in sample)
        gate("core", k, high <= cap, high)
    p = doc("common-pressure")
    gate(
        "common",
        "ordinary",
        p["0"]["win"] >= 0.85 and 10 <= p["0"]["median"] <= 35,
        p["0"],
    )
    mid = [p[k]["win"] for k in ["0.7", "1", "1.3", "1.6"]]
    gate("common", "middle", any(0.4 <= x <= 0.85 for x in mid), mid)
    for k in ["1.6", "2.2"]:
        gate("common", k, p[k]["win"] <= 0.5, p[k])
    for k in KEYS:
        a = [x for x in rows("common-attribute-deltas") if x["stat"] == k]
        assert len(a) == 9
        hits = [x["p"] for x in a if x["tier"] == "3" and x["passed"] == "True"]
        assert bool(hits) == (k in doc("single-pass"))
        gate("common", "stat." + k, bool(hits), hits)
    for v in "BR":
        mech = doc(v + "-mechanism")
        for k in EFFECTS:
            gate(
                v,
                "effect." + k,
                k in mech["joint"],
                dict(gain=k in mech["gain"], cost=k in mech["loss"]),
            )
        for pool in [EFFECTS, "BDF"]:
            scope = v + "-" + pool
            if pool != EFFECTS:
                gate(scope, "original_effects_removed", None, ["A", "E"])
            for r in doc(v + "-restricted"):
                if r["pool"] != pool or r["kind"] not in ["full", "eligible"]:
                    continue
                key = r["mode"] + "." + r["kind"] + "."
                if r["kind"] == "full":
                    gate(scope, key + "coverage", r["cells"] >= 3, r["cells"])
                    if r["mode"] != "all":
                        for party in ["other", "support"]:
                            gate(
                                scope,
                                key + party,
                                r[party] > 0,
                                dict(fraction=r[party], count=round(6 * r[party])),
                            )
                for metric, limit in [("top", 0.60), ("max_incidence", 0.75)]:
                    gate(
                        scope,
                        key + metric,
                        r[metric] is not None and r[metric] <= limit,
                        r[metric],
                    )
    z = [
        r for r in rows("forge") if r["arm"] == "step-enhance-one" and r["vs"] == "none"
    ]
    assert len(z) == 12
    gate(
        "forge",
        "first",
        any(x["useful"] == "True" for x in z),
        sum(x["useful"] == "True" for x in z),
    )
    for k, tags, lim in [
        ("first_item", ["drop"], 300),
        ("craft_or_enhance_funded", ["enhance_funded", "craft_funded"], 3600),
        ("wash_funded", ["wash_funded"], 7200),
    ]:
        m = max(min(x[tag] for tag in tags) for x in summary)
        gate("R-ABDEF", "day7." + k, m <= lim, m)
    w = [x for x in orders if x["op"] == "wash"]
    gate(
        "R-ABDEF",
        "day7.wash",
        sum(x["paid"] for x in w) > 0 and all(x["paid"] == x["useful"] for x in w),
        sum(x["paid"] for x in w),
    )
    z = [
        r
        for r in rows("owned")
        if r["policy"] == "low"
        and r["key"] == "2"
        and r["where"] == "current"
        and r["arm"] == "on"
    ]
    assert len(z) == 2 and all(r["tier"] == "2" for r in z)
    gate(
        "R-ABDEF",
        "day7.low2",
        any(float(x["win"]) >= 0.6 for x in z),
        [x["wins"] for x in z],
    )
    gate("core", "four_pity", "test_actual_worst_case_four" in log, 1040)
    gate("R-ABDEF", "day7.ledger", True, battles)
    for k in [
        "independent_256",
        "full_archive",
        "all_policies",
        "day30_90",
        "two_neighborhoods",
    ]:
        gate("certification", k, None, None)
    write("results", gates)
    reasons = {
        v + "-" + p: [
            r["gate"]
            for r in gates
            if r["outcome"] == "FAIL_DEV"
            and r["scope"] in ["common", "core", "forge", v, v + "-" + p]
            and (not r["gate"].startswith("effect.") or r["gate"][-1] in p)
        ]
        for v in "BR"
        for p in [EFFECTS, "BDF"]
    }
    assert all(reasons.values())
    save(
        "decision",
        dict(
            approved=False,
            holdout_opened=False,
            days90=False,
            development_failures=reasons,
            raw_battles=sum(r["battles"] for r in sample),
            journey_battles=battles,
        ),
    )
    print("STOP", doc("decision")["raw_battles"], battles)


if __name__ == "__main__":
    screen()
