from model import *
from battle import *
import csv, gzip, itertools, statistics

D = PLAN["development"]


def train():
    scores = []
    with gzip.open(ROOT / "raw" / "development.csv.gz", "wt") as f:
        out = csv.writer(f)
        out.writerow(["cfg", "team", "enemy", "pressure", "seed", *Result._fields])
        for idx, cfg in enumerate(D["candidates"]):
            wins = []
            for p in PLAN["pressure"]:
                ys = []
                for t, e in itertools.product(D["teams"], D["enemies"]):
                    a = team(t)
                    for seed in range(D["seed"], D["seed"] + D["n"]):
                        x = fight(a, e, seed, p, cfg)
                        ys.append(x.win)
                        out.writerow([idx, t, e, p, seed, *x])
                wins.append(statistics.mean(ys))
            loss = sum(
                abs(x - y) for x, y in zip(wins, [0.97, 0.93, 0.75, 0.58, 0.42, 0.22])
            )
            scores.append(dict(id=idx, cfg=cfg, loss=loss, wins=wins))
            print(scores[-1], flush=True)
    (ROOT / "development.json").write_text(json.dumps(scores, indent=2))
    (ROOT / "candidate.json").write_text(
        json.dumps(min(scores, key=lambda x: x["loss"]), indent=2)
    )


if __name__ == "__main__":
    train()
