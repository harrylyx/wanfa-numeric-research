from pathlib import Path
import sys, math, csv, json, random, itertools
from functools import lru_cache
from dataclasses import replace

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "raw"
sys.path.insert(0, str(ROOT.parent / "round10"))
from loadout import make, build, BASE, PATTERNS, relative, D, H, Scene, fight
from audit import signature
from observed import fight as observe

TASKS = ["pack", "plate", "stress"]
ROUTES = [(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)]
PANELS = {
    "base": (30, 30, False, 90),
    "old": (30, 20, False, 90),
    "linked": (30, 20, True, 90),
    "high": (30, 30, False, 180),
}
CODES = ["-0", "M2", "M4", "K2", "K4", "S2", "S4"]


def stages(armor):
    return [(3, 300, 0, 12), (1, 640, armor, 7), (1, 1560, 0, 18)]


def scenes(config):
    return [Scene(t, *x) for t, x in zip(TASKS, config)]


def write(name, data):
    with (OUT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=data[0].keys())
        w.writeheader()
        w.writerows(data)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def save(name, d):
    (OUT / (name + ".json")).write_text(
        json.dumps(d, indent=2, ensure_ascii=False, allow_nan=False)
    )


def load(name):
    return json.loads((OUT / (name + ".json")).read_text())


def catalogue():
    ids = {}
    codes = []
    for code, p in itertools.product(CODES, PATTERNS):
        key = signature(dict(pattern=p, rank=code[1], tag=code[0]))
        if key not in ids:
            ids[key] = len(codes)
            codes.append((code, p))
    assert len(codes) == 141
    return codes


CAT = catalogue()


def codes(combo):
    return "".join(CAT[j][0] for j in combo)


def decode(combo):
    return "/".join(":".join(CAT[j]) for j in combo)


def encode(combo):
    return ".".join(map(str, combo))


def parse(s):
    return tuple(map(int, s.split(".")))


@lru_cache(None)
def unit(pos, code, p, level, ilv, linked, mode="on", cheap=False):
    tag, k = code[0], int(code[1])
    items = make(p, tag if k else "", k, ilv)
    if cheap:
        assert k == 4
        items = tuple(replace(x, tag=tag if x.slot >= 2 else "") for x in items)
    items = tuple(replace(x, uid=x.uid + pos * 100) for x in items)
    party, fee = build(items, mode, level, level, pos)
    member = party[pos]
    cost = 0.0576 if k == 2 else 0.1008
    f = min(1.0, fee / cost) if linked and member.rank else 1.0
    if math.isclose(f, 1):
        f = 1.0
    assert math.isclose(member.base.total() + fee, 2 + 0.6 * relative(ilv, level))
    return member, f, fee, tuple(x.uid for x in items)


def assemble(units):
    assert len(units) == 3 and len(set(uid for u in units for uid in u[3])) == 18
    assert [x[0].uid for x in units] == [0, 1, 2]
    return (
        tuple(u[0] for u in units),
        tuple(u[1] for u in units),
        sum(u[2] for u in units),
    )


def equip(panel, combo, modes=("on",) * 3):
    lv, ilv, link, _ = PANELS[panel]
    return assemble(
        [unit(i, *CAT[x], lv, ilv, link, modes[i]) for i, x in enumerate(combo)]
    )


def full(panel, combo, config=None, modes=("on",) * 3, drop=None, silent=(), pet=True):
    g, f, fee = equip(panel, combo, modes)
    if drop is not None:
        g = g[:drop] + g[drop + 1 :]
        f = f[:drop] + f[drop + 1 :]
    results = []
    for scene in scenes(config or stages(PANELS[panel][3])):
        r = observe(g, scene, pet=pet, factor=f, silent=silent)
        if f == (1,) * len(g) and not silent:
            ref = fight(g, scene, pet=pet)
            assert all(r[k] == v for k, v in ref.items())
        results.append(r)
    return results


def time_ms(r):
    return r["ms"] + 3000 if r["win"] and not r["first_death_ms"] else 0


def costs(results):
    x = [time_ms(r) for r in results]
    return x + [sum(a * b for a, b in zip(x, w)) if all(x) else 0 for w in ROUTES]


def probes():
    rows = []
    for level, ilv in [
        (30, 30),
        (30, 20),
        (900, 900),
        (1700, 1700),
        (1700, 1690),
        (1700, 1600),
        (1700, 900),
        (1700, 1),
        (10**6, 1),
    ]:
        for tag, cheap, linked in itertools.product(
            "MKS", [False, True], [False, True]
        ):
            specs = [
                unit(i, tag + "4", "AVAVAV", level, ilv, linked, cheap=cheap)
                for i in range(3)
            ]
            g, f, fee = assemble(specs)
            enemy = {
                "M": Scene("multi", 3, 850, 0, 8),
                "K": Scene("armor", 1, 1800, 90, 7),
                "S": Scene("load", 1, 1560, 0, 18),
            }[tag]
            for mode in ["on", "mute", "refund"]:
                g, f, fee = assemble(
                    [
                        unit(i, tag + "4", "AVAVAV", level, ilv, linked, mode, cheap)
                        for i in range(3)
                    ]
                )
                result = observe(g, enemy, factor=f)
                if not linked:
                    assert time_ms(result) == time_ms(fight(g, enemy))
                potency = (
                    (0.9 if tag == "M" else 0.8 if tag == "K" else 56.32) * f[0]
                    if mode == "on"
                    else 0
                )
                rows.append(
                    dict(
                        tag=tag,
                        level=level,
                        item=ilv,
                        cheap=cheap,
                        linked=linked,
                        arm=mode,
                        fee=fee / 3,
                        potency=potency,
                        **result,
                    )
                )
    write("lag", rows)
    hits = []
    for armor, mask in itertools.product(
        (0, 45, 90, 180, 450), itertools.product((0, 1), repeat=3)
    ):
        g, f, _ = assemble(
            [
                unit(i, "K4", "AVAVAV", 30, 30, False, "on" if b else "mute")
                for i, b in enumerate(mask)
            ]
        )
        # No kills or deaths, 70 seconds of independent actions.
        r = observe(g, Scene("dummy", 1, 100000, armor, 0))
        for i, a in enumerate(g):
            expect = (
                (70000 // a.period)
                * 16
                * a.base.a
                * a.period
                / 1000
                * 45
                / (45 + armor * (1 - 0.8 * mask[i]))
            )
            assert math.isclose(expect, r["damage"][i])
        hits.append(
            dict(
                armor=armor,
                mask="".join(map(str, mask)),
                hero=r["damage"][0],
                one=r["damage"][1],
                two=r["damage"][2],
                pet=r["pet_damage"],
                total=sum(r["damage"]),
            )
        )
    write("K", hits)


if __name__ == "__main__":
    probes()
    write("catalog", [dict(idx=i, node=k, pattern=p) for i, (k, p) in enumerate(CAT)])
