from gear import *
import hashlib, subprocess, tempfile

LABELS = TASKS + ["111", "411", "141", "114"]


def check(lock):
    for line in (ROOT / lock).read_text().splitlines():
        hash0, name = line.split("  ", 1)
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != hash0:
            raise ValueError(name)


def native(exe, panel, combos=()):
    level, lv, link, armor = PANELS[panel]
    stages0 = scenes(stages(armor))
    lines = [[x.count, x.hp, 16 * 45 / (45 + x.armor)] for x in stages0]
    for i, w in enumerate([0.6, 0.25, 0.15]):
        for code, p in CAT:
            a, f, _, _ = unit(i, code, p, level, lv, link)
            assert a.period <= 2000 and a.base.h == 0
            row = [CODES.index(code)]
            for scene in stages0:
                # Alive until each pulse. First shield is available at pulse 2.
                death = 70001
                for n in range(1, 36):
                    charges = min(n - 1, a.rank) if a.node == "S" else 0
                    taken = 2 * scene.incoming * w * n * a.base.m(scene.mix)
                    if (
                        taken
                        >= H * a.base.v
                        + charges * 0.08 * H * a.base.credit() * f
                        - 1e-9
                    ):
                        death = 2000 * n
                        break
                raw = D * a.base.a * a.period / 1000
                ignore = 0.2 * a.rank * f if a.node == "K" else 0
                direct = raw * 45 / (45 + scene.armor * (1 - ignore))
                side = (
                    raw * (0.55 if a.rank == 2 else 0.90) * f * 45 / (45 + scene.armor)
                    if a.node == "M"
                    else 0
                )
                row.extend((death, direct, side))
            lines.append(row)
    lines.append([len(combos)])
    lines.extend([[i * 141**2 + j * 141 + k] for i, j, k in combos])
    payload = "\n".join(" ".join(map(str, x)) for x in lines) + "\n"
    output = subprocess.run(
        [str(exe)], input=payload, text=True, capture_output=True, check=True
    )
    return [list(map(int, s.split())) for s in output.stdout.splitlines()]


def options(name):
    nodes = name[::2].replace("-", "")
    types = set(nodes)
    yield "all"
    if not nodes:
        yield "plain"
    if len(nodes) == 3 and len(types) == 1:
        yield "triple"
    if len(types) >= 2:
        yield "mixed"
    if len(types) == 3:
        yield "distinct3"
    if len(nodes) == len(types):
        yield "noRepeat"
    for k in "MKS":
        yield k + str(nodes.count(k))


def summarize(panel, blocks):
    data = []
    by = {}
    for code, j, n, ok, best, ties, first in blocks:
        node = "".join(CODES[k] for k in [code // 49, code // 7 % 7, code % 7])
        combo = (first // 141**2, first // 141 % 141, first % 141)
        if best:
            assert codes(combo) == node
        row = dict(
            panel=panel,
            nodes=node,
            task=LABELS[j],
            n=n,
            ok=ok,
            ms=best,
            ties=ties,
            id=encode(combo) if best else "",
        )
        data.append(row)
        for scope in options(node):
            by.setdefault((LABELS[j], scope), []).append(row)
    summary = []
    for (label, scope), group in by.items():
        active = [r for r in group if r["ms"]]
        t = min((r["ms"] for r in active), default=0)
        winners = [r for r in active if r["ms"] == t]
        rep = min((parse(r["id"]) for r in winners), default=None)
        summary.append(
            dict(
                panel=panel,
                task=label,
                scope=scope,
                n=sum(r["n"] for r in group),
                ok=sum(r["ok"] for r in group),
                ms=t,
                ties=sum(r["ties"] for r in winners),
                node_ties=len(winners),
                id=encode(rep) if rep else "",
                nodes=codes(rep) if rep else "",
                gear=decode(rep) if rep else "",
            )
        )
    assert all(r["n"] == 141**3 for r in summary if r["scope"] == "all")
    return data, summary


def search():
    for lock in ("protocol", "probe", "search"):
        check(lock + ".sha256")
    differential = []
    raw = []
    choices = []
    checks = []
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "search"
        subprocess.run(
            [
                "clang++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                str(ROOT / "solver.cpp"),
                "-o",
                str(exe),
            ],
            check=True,
        )
        combos = [
            tuple(random.Random(seed * 10 + i).randrange(141) for i in range(3))
            for seed in range(5111001, 5111257)
        ]
        for panel in PANELS:
            results = native(exe, panel, combos)
            assert len(results) == 256
            for seed, (combo, r) in enumerate(zip(combos, results), 5111001):
                ref = costs(full(panel, combo))
                assert r == ref, (panel, combo, r, ref)
                differential.append(
                    dict(
                        panel=panel, seed=seed, id=encode(combo), **dict(zip(LABELS, r))
                    )
                )
            print("checked", panel, flush=True)
        for panel in PANELS:
            blocks = native(exe, panel)
            assert len(blocks) == 343 * 7
            g, h = summarize(panel, blocks)
            raw += g
            choices += h
            # All node-class representatives, not only overall winners.
            replay = {}
            for x in g:
                if not x["id"]:
                    continue
                if x["id"] not in replay:
                    replay[x["id"]] = costs(full(panel, parse(x["id"])))
                assert replay[x["id"]][LABELS.index(x["task"])] == x["ms"]
            checks.append(dict(panel=panel, unique_replayed=len(replay)))
            print(panel, len(replay), flush=True)
    write("differential", differential)
    write("nodes", raw)
    write("choices", choices)
    write("checks", checks)


if __name__ == "__main__":
    search()
