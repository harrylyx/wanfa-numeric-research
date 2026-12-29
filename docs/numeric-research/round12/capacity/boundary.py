"""Known failures and outer corner of the development range, diagnostic only."""

from design import *
from grid import LABELS


def dev_edges():
    earlier = json.loads((ROOT.parent / "raw/worlds.json").read_text())
    failed = json.loads((ROOT.parent / "raw/decision.json").read_text())["blocked"]
    rows = []
    for seed in failed:
        z = play("lag", (14, 0, 0), "12", earlier[str(seed)]["scenes"])
        rows.append(
            dict(
                seed=seed,
                flags=[time_ms(r) > 0 for r in z],
                last_ms=z[2]["ms"],
                alive=z[2]["alive"],
                deaths=z[2]["deaths"],
            )
        )
    write("revisit", rows)
    # Most demanding corner for single targets. Keep the registered preset.
    cfg = [(3, 340, 12, 15), (1, 720, 150, 10), (1, 1670, 8, 20)]
    out = []
    for p in ["base", "lag"]:
        for pos in POSTURES:
            g, f, fee = party(p, (14, 0, 0))
            ms = [a.base.ehp(0.5) for a in g]
            tax = penalty(pos, ms)
            x = play(p, (14, 0, 0), pos, cfg)
            out.append(
                dict(
                    panel=p,
                    position=pos,
                    ehp=ms,
                    weights=shares(pos, [1] * 3, ms),
                    tax=tax,
                    alive=x[2]["alive"],
                    time=x[2]["ms"],
                    death=x[2]["deaths"],
                    route=costs(x)[3],
                )
            )
    write("corner", out)
    # Count alternative pure loadouts at that same max corner, not used
    # for selection. All are fixed across all three encounters.
    opt = []
    for pos in POSTURES:
        wins = []
        for combo in itertools.product(range(15), repeat=3):
            g, f, fee = party("lag", combo)
            s = arena.fight(g, Scene("stress", *cfg[2]), factor=f, posture=pos)
            if not time_ms(s):
                continue
            ms = costs(play("lag", combo, pos, cfg))[3]
            if ms:
                wins.append((ms, combo))
        opt.append(
            dict(position=pos, ok=len(wins), example=min(wins) if wins else None)
        )
    write("corner_alternatives", opt)


if __name__ == "__main__":
    dev_edges()
