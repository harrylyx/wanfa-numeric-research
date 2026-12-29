"""Post-selection diagnostics, no refitting or new samples."""

from experiment import *


def load(name):
    with (ROOT / "raw" / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def compare(name, rows):
    if sys.argv[1:] == ["record"]:
        save(name, rows)
    else:
        assert load(name) == [{k: str(v) for k, v in r.items()} for r in rows]


def diagnostic():
    cut = []
    events = []
    for x in load("dev"):
        grid = x["grid"]
        assert len(grid) == 161 and float(x["limit"]) == grid.rindex("1") / 4
        first = grid.find("0")
        ceiling = (first - 1 if first != -1 else 160) / 4
        cut.append(
            dict(
                panel=x["panel"],
                team=x["team"],
                roles=x["roles"],
                continuous=ceiling,
                peak=x["limit"],
                holes=x["holes"],
            )
        )
        if ceiling == float(x["limit"]):
            continue
        g, f, _ = d.party(x["panel"], teams[x["team"]][0])
        for j in range(first - 1, grid.rindex("1") + 2):
            ledger = []
            z = fight(
                g,
                d.Scene("stress", 1, 1560, 0, j / 4),
                posture=x["posture"],
                roles=x["roles"],
                factor=f,
                ledger=ledger,
            )
            assert bool(d.time_ms(z)) == (grid[j] == "1")
            events.append(
                dict(
                    panel=x["panel"],
                    team=x["team"],
                    roles=x["roles"],
                    d=j / 4,
                    alive=z["alive"],
                    ms=z["ms"],
                    deaths=z["deaths"],
                    hp=z["lead_hp"],
                    healed=z["healed"],
                    credit=z["stats"]["block_credit"],
                    heals=[(r[0], r[-1]) for r in ledger if r[2] == "H"],
                    guards=[r[0] for r in ledger if r[2] == "T"],
                )
            )
    compare("continuous", cut)
    compare("holes", events)
    print(
        "gaps", len({(r["panel"], r["team"], r["roles"]) for r in events}), len(events)
    )
    for name, n in [("dev", 1), ("hold", 12)]:
        data = load(name + "_events")
        assert len(data) == n * 192 * 3
        for x in data:
            assert (
                abs(
                    float(x["budget"])
                    - sum(float(x[k]) for k in ("direct", "split", "spentT", "spentH"))
                )
                < 1e-6
            )
            assert int(x["actions"]) >= sum(int(x[k]) for k in "LTH")
            assert float(x["spentH"]) + 1e-8 >= float(x["heal_credit"])
            assert float(x["spentT"]) + 1e-8 >= float(x["block_credit"])
    for c in "TH":
        gains = []
        for row in cut:
            if row["roles"].count("-") == 2 and c in row["roles"]:
                b = next(
                    r
                    for r in cut
                    if r["roles"] == "---"
                    and r["panel"] == row["panel"]
                    and r["team"] == row["team"]
                )
                gains.append(row["continuous"] - b["continuous"])
        print(
            "continuous",
            c,
            sum(v > 0 for v in gains),
            sum(v < 0 for v in gains),
            max(gains),
        )


if __name__ == "__main__":
    diagnostic()
