"""Independent checks of registered samples and exact plain-build pressure limits."""

from design import *
from scenes12 import panel as generate
from collections import Counter


def verify():
    for root, start, fails in [(ROOT.parent, 6912001, 6), (ROOT, 6922001, 0)]:
        for m in root.glob("*.sha256"):
            if m.name == "reproducibility.sha256":
                continue
            lock(m)

        def records(name):
            with (root / "raw" / (name + ".csv")).open() as file:
                return list(csv.DictReader(file))

        checks = records("dev")
        assert len(set(r["case"] for r in checks if r["met"] == "True")) == 176
        seeds = set(range(start, start + 24))
        ls = records("level_hold")
        assert {int(r["seed"]) for r in ls} == seeds and len(ls) == 24
        for r in ls:
            assert int(r["checks"]) == 270 and float(r["old_peak_ratio"]) < 1
            assert float(r["pack_old_damage_bound_before"]) < 900
            assert not int(r["hit"]) or int(r["old_best_bound_ms"]) >= int(
                r["plain_ms"]
            )
        picks = {(r["panel"], r["task"], r["scope"]): r for r in records("picks")}
        ctr = Counter()
        totals = Counter()
        failed = set()
        for r in records("hold"):
            k = (r["panel"], r["task"], r["scope"])
            seed = int(r["seed"])
            assert all(r[j] == v for j, v in picks[k].items())
            assert (int(r["elapsed"]) > 0) == (r["flags"] == "CCC")
            ctr[k, seed] += 1
            totals[k] += r["flags"] == "CCC"
            if k[-1] == "preset":
                assert r["id"] == "14.0.0" and r["formation"] == "12"
                if r["flags"] != "CCC":
                    failed.add(seed)
                if root == ROOT:
                    z = play(k[0], (14, 0, 0), "12", generate(seed)[0])
                    assert all(
                        x["win"] and x["alive"] == 3 and x["absorbed"] == 0 for x in z
                    )
                    assert sum(x["ms"] + 3000 for x in z) == int(r["elapsed"])
        assert ctr == Counter(itertools.product(picks, seeds))
        for r in records("summary"):
            k = (r["panel"], r["task"], r["scope"])
            assert (
                totals[k] == int(r["success"])
                and int(r["loss"]) + int(r["casualty"]) + totals[k] == 24
            )
        d = json.loads((root / "raw/decision.json").read_text())
        assert (
            sorted(failed) == d["blocked"]
            and len(failed) == fails
            and d["structural"] == (not fails)
            and not d["formal"]
        )
        print(
            root.name,
            len(ctr),
            sum(int(x["representatives"]) for x in records("rechecked")),
            len(failed),
        )
    assert len(read("revisit")) == 6 and all(
        x["flags"] == "[True, True, True]" for x in read("revisit")
    )
    assert [int(x["ok"]) for x in read("corner_alternatives")] == [0, 0, 0, 411]


def diagnostic():
    # For a plain stance-12 team each pulse drains an equal fraction of every
    # initial HP pool. All player hits at the lethal tick precede the pulse.
    rows = []
    for panel, combo in [
        ("base", (14, 0, 0)),
        ("lag", (14, 0, 0)),
        ("lag", (13, 0, 14)),
    ]:
        g, f, _ = party(panel, combo)
        E = [a.base.ehp(0.5) for a in g]
        tax = [max(0, h / sum(E) - w) for h, w in zip(E, (0.6, 0.25, 0.15))]

        def output(t, ar):
            return (
                (
                    16 * (t // 4000)
                    + sum(
                        (t // a.period) * 16 * a.base.a * a.period / 1000 * (1 - p)
                        for a, p in zip(g, tax)
                    )
                )
                * 45
                / (45 + ar)
            )

        for name, n, lo, hi, ars, ds in [
            ("stress", 1, 1450, 1670, range(9), range(15, 21)),
            ("plate", 1, 580, 720, [150], [10]),
            ("pack", 2, 810, 1020, [12], [15]),
            ("pack", 3, 810, 1020, [12], [15]),
        ]:
            for ar, d in itertools.product(ars, ds):
                t = min(70000, 2000 * math.ceil(sum(E) / (2 * d)))
                # For a group, over any window of floor(t/n) each periodic clock
                # fires at least floor(window/period) times. Overkill is lost.
                bound = n * output(t // n, ar)
                passed = 0
                for hp in range(lo, hi + 1):
                    r = arena.fight(
                        g, Scene(name, n, hp / n, ar, d), factor=f, posture="12"
                    )
                    ok = bool(r["win"] and r["alive"] == 3)
                    if n == 1:
                        assert ok == (hp <= bound + 1e-9)
                    if hp <= bound + 1e-9:
                        assert ok
                    passed += ok
                rows.append(
                    dict(
                        panel=panel,
                        id=encode(combo),
                        scene=name,
                        n=n,
                        armor=ar,
                        d=d,
                        deadline=t,
                        bound=bound,
                        passed=passed,
                        total=hi - lo + 1,
                    )
                )
        print(
            panel,
            combo,
            [
                (
                    name,
                    sum(
                        r["passed"]
                        for r in rows
                        if r["panel"] == panel
                        and r["id"] == encode(combo)
                        and r["scene"] == name
                    ),
                )
                for name in ("stress", "plate", "pack")
            ],
        )
    return rows


if __name__ == "__main__":
    verify()
    rows = diagnostic()
    if sys.argv[1:] == ["record"]:
        assert not (OUT / "frontier.csv").exists()
        write("frontier", rows)
    else:
        assert [{k: str(v) for k, v in r.items()} for r in rows] == read("frontier")
