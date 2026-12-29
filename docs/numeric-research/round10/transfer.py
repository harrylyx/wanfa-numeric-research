from matrix import *
import random, statistics as st


def scenes(seed):
    r = random.Random(seed)
    n = r.choice([2, 3])
    return (
        Scene("pack", n, r.randint(825, 975) / n, r.randint(0, 8), r.randint(10, 14)),
        Scene("plate", 1, r.randint(580, 700), r.randint(72, 108), r.randint(6, 8)),
        Scene("stress", 1, r.randint(1420, 1700), r.randint(0, 8), 0),
    )


def phase7():
    rows = []
    summaries = []
    detail = []
    for seed in range(4910301, 4910313):
        grid = scenes(seed)
        winners = best(matrix(grid))
        detail.extend(dict(seed=seed, **x) for x in winners)
        for t in grid:
            x, y = [r for r in winners if r["task"] == t.name][:2]
            rows.append(
                dict(
                    seed=seed,
                    **vars(t),
                    all_best=x["score"],
                    ban_best=y["score"],
                    delta=x["score"] - y["score"],
                    no_clear=not x["wins"],
                    winners=x["ties"],
                    example=x["tag"],
                    rank=x["rank"],
                )
            )
    for t in TARGETS:
        g = [r for r in rows if r["name"] == t.name]
        values = [r["delta"] for r in g]
        strict = sum(x > 0 for x in values)
        assert min(values) >= 0
        summaries.append(
            dict(
                task=t.name,
                n=len(values),
                strict=strict,
                tied=values.count(0),
                no_clear=sum(r["no_clear"] for r in g),
                lo=min(values),
                median=st.median(values),
                hi=max(values),
                direction=strict > len(values) / 2,
            )
        )
    return dict(transfer=rows, summary=summaries, transfer_best=detail)
