from design import *
import tempfile, subprocess
from search import LABELS, summarize


def native(exe, panel, posture, combos=()):
    level, lv, armor = PANELS[panel]
    grid = scenes(stages(armor))
    tax = penalty(posture)
    lines = [[x.count, x.hp, 16 * 45 / (45 + x.armor)] for x in grid]
    for i, w in enumerate(shares(posture, [1] * 3)):
        for j, (code, p) in enumerate(CAT):
            a, fx, _, _ = one(i, j, level, lv)
            assert a.period <= 2000 and a.base.h == 0
            row = [CODES.index(code)]
            for scene in grid:
                death = 70001
                for n in range(1, 36):
                    added = sum(fx.shields[: n - 1]) * 0.08 * H * a.base.credit()
                    dmg = 2 * scene.incoming * w * n * a.base.m(scene.mix)
                    if dmg >= H * a.base.v + added - 1e-9:
                        death = 2000 * n
                        break
                raw = D * a.base.a * (1 - tax[i]) * a.period / 1000
                direct = raw * 45 / (45 + scene.armor * (1 - fx.pierce))
                side = raw * fx.splash * 45 / (45 + scene.armor)
                row.extend([death, direct, side])
            lines.append(row)
    lines.append([len(combos)])
    lines.extend([[i * 141**2 + j * 141 + k] for i, j, k in combos])
    data = "\n".join(" ".join(map(str, x)) for x in lines) + "\n"
    z = subprocess.run(
        [str(exe)], input=data, text=True, capture_output=True, check=True
    )
    return [list(map(int, row.split())) for row in z.stdout.splitlines()]


def preflight():
    assert len(read("prices")) == 72
    for posture, health in itertools.product(
        POSTURES, itertools.product((0, 1), repeat=3)
    ):
        if not sum(health):
            continue
        w = shares(posture, health)
        assert math.isclose(sum(w), 1) and all(
            bool(x) == bool(y) for x, y in zip(w, health)
        )
        if not health[0]:
            assert w == shares("0", health)
    for posture in POSTURES:
        d = penalty(posture)
        assert d[0] == 0 and math.isclose(
            sum(d), 0.60 - shares(posture, [1] * 3)[0], abs_tol=1e-12
        )
    rows = []
    for panel, posture in itertools.product(PANELS, POSTURES):
        for combo in [(14, 0, 0), (0, 0, 0), (140, 0, 0), (89, 72, 72)]:
            for mode, pay, cover in [
                ("actual", 1, 1),
                ("noCost", 0, 1),
                ("noShare", 1, 0),
                ("old", 0, 0),
            ]:
                r = play(panel, combo, posture, pay=pay, cover=cover)
                rows.append(
                    dict(
                        panel=panel,
                        formation=posture,
                        id=encode(combo),
                        mode=mode,
                        **dict(zip(LABELS, costs(r))),
                        stress_win=r[2]["win"],
                        stress_alive=r[2]["alive"],
                        death=r[2]["first_death_ms"],
                        remaining=r[2]["lead_hp"],
                    )
                )
    write("controls", rows)


def group(raw):
    z = []
    for panel, task, scope in itertools.product(
        PANELS, LABELS, sorted(set(x["scope"] for x in raw))
    ):
        g = [
            r
            for r in raw
            if (r["panel"], r["task"], r["scope"]) == (panel, task, scope)
        ]
        assert len(g) == 4
        for ban in ["none", *POSTURES]:
            v = [x for x in g if x["formation"] != ban]
            t = min((x["ms"] for x in v if x["ms"]), default=0)
            picked = [x for x in v if x["ms"] == t and t]
            best = min(
                picked,
                key=lambda x: (POSTURES.index(x["formation"]), parse(x["id"])),
                default={},
            )
            z.append(
                dict(
                    panel=panel,
                    task=task,
                    scope=scope,
                    ban=ban,
                    ok=sum(x["ok"] for x in v),
                    ms=t,
                    ties=sum(x["ties"] for x in picked),
                    formation=best.get("formation", ""),
                    id=best.get("id", ""),
                    gear=best.get("gear", ""),
                )
            )
    return z


def main():
    for f in ("protocol", "price", "grid"):
        lock(f + ".sha256")
    preflight()
    diff = []
    raw = []
    summary = []
    counts = []
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "s"
        subprocess.run(
            [
                "clang++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                str(ROOT.parent / "round11/solver.cpp"),
                "-o",
                str(exe),
            ],
            check=True,
        )
        combos = [
            tuple(random.Random(seed * 10 + i).randrange(141) for i in range(3))
            for seed in range(6112001, 6112257)
        ]
        for panel, pos in itertools.product(PANELS, POSTURES):
            for idx, (x, y) in enumerate(
                zip(combos, native(exe, panel, pos, combos), strict=True)
            ):
                ref = play(panel, x, pos)
                assert costs(ref) == y, (x, panel, pos, costs(ref), y)
                if pos == "0":
                    oldpanel = dict(base="base", lag="linked", high="high").get(panel)
                    if oldpanel:
                        r0 = prev.full(oldpanel, x)
                        assert costs(r0) == y and all(
                            u["ms"] == v["ms"] and u["alive"] == v["alive"]
                            for u, v in zip(ref, r0)
                        )
                diff.append(
                    dict(
                        panel=panel,
                        formation=pos,
                        seed=6112001 + idx,
                        id=encode(x),
                        **dict(zip(LABELS, y)),
                    )
                )
        print("different clock checks", len(diff), flush=True)
        write("checks", diff)
        for panel, pos in itertools.product(PANELS, POSTURES):
            data, rows = summarize(panel, native(exe, panel, pos))
            raw.extend(dict(formation=pos, **x) for x in data)
            summary.extend(dict(formation=pos, **x) for x in rows)
            cache = {}
            for x in data:
                if not x["ms"]:
                    continue
                key = x["id"]
                if key not in cache:
                    cache[key] = costs(play(panel, parse(key), pos))
                assert cache[key][LABELS.index(x["task"])] == x["ms"]
            counts.append(dict(panel=panel, formation=pos, representatives=len(cache)))
            print(panel, pos, len(cache), flush=True)
    write("nodes", raw)
    write("by_posture", summary)
    write("rechecked", counts)
    write("pool", group(summary))


if __name__ == "__main__":
    main()
