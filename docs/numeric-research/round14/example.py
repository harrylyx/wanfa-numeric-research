"""Reproduce the price of an extra pulse at the old success island."""

from study import *


def explain():
    g, f, _ = d.party("base", teams["shield"][0])
    rows = []
    for roles, v, amount in product(("H--", "HLT", "HTL"), ("AF", "BR"), (24, 24.5)):
        ledger = []
        tr = []
        z = fight(
            g,
            d.Scene("stress", 1, 1560, 0, amount),
            roles=roles,
            factor=f,
            policy=v,
            trace=tr,
            ledger=ledger,
        )
        h = [(r[0], r[7]) for r in ledger if r[2] == "H"]
        remaining = next((e[0] for t, _, e, _ in tr if t == 26000), None)
        rows.append(
            dict(
                roles=roles,
                policy=v,
                pressure=amount,
                heals=h,
                remaining_26=remaining,
                ms=z["ms"],
                death=z["deaths"][0],
                spent=z["stats"]["spentH"],
            )
        )
        if roles != "H--" and amount == 24.5:
            assert (len(h), z["ms"], z["deaths"][0]) == (
                (4, 26000, None) if v == "AF" else (5, 27000, 26000)
            )
    return rows


if __name__ == "__main__":
    rows = explain()
    if sys.argv[1:] == ["record"]:
        with (ROOT / "example.csv").open("x") as f:
            w = csv.DictWriter(f, fieldnames=rows[0])
            w.writeheader()
            w.writerows(rows)
    else:
        assert load(ROOT / "example.csv") == [
            {k: ("" if v is None else str(v)) for k, v in r.items()} for r in rows
        ]
