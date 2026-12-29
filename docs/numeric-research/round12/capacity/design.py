from pathlib import Path
from dataclasses import dataclass, replace
from functools import lru_cache
import csv, hashlib, itertools, json, math, random, sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "raw"
sys.path.insert(0, str(ROOT.parent.parent / "round11"))
sys.path.append(str(ROOT.parent))
import gear as prev
from gear import (
    H,
    D,
    build,
    make,
    relative,
    Scene,
    scenes,
    stages,
    CAT,
    CODES,
    TASKS,
    ROUTES,
    time_ms,
    costs,
    parse,
    encode,
    decode,
    codes,
)
from loadout import B
import arena
from arena import POSTURES, penalty, shares


def lock(name):
    manifest = ROOT / name
    if not manifest.is_file():
        manifest = ROOT.parent / name
    for line in manifest.read_text().splitlines():
        h, f = line.split("  ", 1)
        if hashlib.sha256((manifest.parent / f).read_bytes()).hexdigest() != h:
            raise ValueError(f)


def write(name, rows):
    with (OUT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def read(name):
    with (
        (ROOT.parent / "raw" if name in ("prices", "mixed") else OUT) / (name + ".csv")
    ).open() as f:
        return list(csv.DictReader(f))


def save(name, d):
    (OUT / (name + ".json")).write_text(
        json.dumps(d, indent=2, ensure_ascii=False, allow_nan=False)
    )


@dataclass(frozen=True)
class Power:
    splash: float = 0
    pierce: float = 0
    shields: tuple = ()


def resolve(items, pos, level, mode="on"):
    if mode not in ["on", "mute", "refund"]:
        raise ValueError
    ordered = sorted(items, key=lambda x: x.slot)
    squad, fee = build(ordered, mode, level, level, pos)
    a = squad[pos]
    slots = [x for x in ordered if x.tag][: a.rank]
    funding = [0.24 * B[x.slot] * relative(x.level, level) / 100 for x in slots]
    if mode != "mute":
        assert math.isclose(sum(funding), fee)
    first = min(1.0, sum(funding[:2]) / 0.0576)
    second = min(1.0, sum(funding[2:]) / 0.0432)
    if math.isclose(first, 1):
        first = 1.0
    if math.isclose(second, 1):
        second = 1.0
    fx = Power(
        splash=0.55 * first + 0.35 * second if a.node == "M" else 0,
        pierce=0.4 * (first + second) if a.node == "K" else 0,
        shields=((first, first, second, second)[: a.rank] if a.node == "S" else ()),
    )
    assert math.isclose(
        a.base.total() + fee,
        2 + sum(B[x.slot] * relative(x.level, level) / 100 for x in ordered),
    )
    return a, fx, fee, tuple(x.uid for x in ordered)


def physical(i, code, p, levels, cheap=False):
    tag, k = code[0], int(code[1])
    g = make(p, tag if k else "", k)
    return tuple(
        replace(
            x,
            uid=x.uid + 100 * i,
            level=levels[x.slot],
            tag=(tag if x.slot >= 2 else "") if cheap else x.tag,
        )
        for x in g
    )


@lru_cache(None)
def one(i, j, level, ilv, mode="on"):
    return resolve(physical(i, *CAT[j], (ilv,) * 6), i, level, mode)


PANELS = {
    "base": (30, 30, 90),
    "lag": (30, 20, 90),
    "high": (30, 30, 180),
    "both": (30, 20, 180),
}


def assemble(sets):
    return prev.assemble(sets)


def party(panel, combo, modes=("on",) * 3):
    lv, ilv, _ = PANELS[panel]
    return assemble([one(i, j, lv, ilv, modes[i]) for i, j in enumerate(combo)])


def play(panel, combo, posture="0", config=None, modes=("on",) * 3, **kw):
    g, f, fee = party(panel, combo, modes)
    return [
        arena.fight(g, e, factor=f, posture=posture, **kw)
        for e in scenes(config or stages(PANELS[panel][2]))
    ]


def power(code, fx):
    return (
        fx.splash
        if code[0] == "M"
        else fx.pierce
        if code[0] == "K"
        else 0.08 * H * sum(fx.shields)
    )
