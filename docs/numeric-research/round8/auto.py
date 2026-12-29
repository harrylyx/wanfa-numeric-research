"""Follow-up tests using existing ledger items. No replay of completed economic simulations."""

import gzip, json, itertools
from journey import *
from experiments import Raw, CFG, stat, write


def push():
    summary = []
    for seed in range(67001, 67005):
        a = Journey(seed, CFG)
        identity = canonical(
            [a.gear[0][0].uid, [[pack(i) for i in row] for row in a.gear], a.ids, a.pet]
        )
        retry = 0
        delay = 10**20
        failure = None
        chain = peak = 0
        farm = 0
        rows = []

        def log(line):
            nonlocal retry, delay, failure, chain, peak, farm
            n, t, active, op, delta, z = json.loads(line)
            mode = a.fight_state[3]
            if mode == "push":
                start = active - (z[2] if op == "first" else z[-1])
                if failure:
                    elapsed = (start - failure[0]) / U
                    assert (
                        farm
                        and elapsed >= 900
                        and (a.level > failure[1] or elapsed >= 7200)
                    )
                    retry += 1
                    delay = min(delay, elapsed)
                rows.append(
                    dict(
                        seed=seed,
                        index=z[0],
                        start=start,
                        end=active,
                        floor=z[1],
                        level_before=a.level,
                        result=op,
                        farm_since_failure=farm,
                    )
                )
                if op == "first":
                    chain += 1
                    peak = max(peak, chain)
                    assert chain <= 3
                    failure = None
                else:
                    failure = (active, a.level)
                farm = 0
            else:
                chain = 0
                if failure and op == "repeat" and any(delta.values()):
                    farm += 1

        a.sink = log
        for hours in [8, 24, 168]:
            a.advance(hours * 3600 * U - a.active)
            a.check()
            assert identity == canonical(
                [
                    a.gear[0][0].uid,
                    [[pack(i) for i in row] for row in a.gear],
                    a.ids,
                    a.pet,
                ]
            )
            assert (
                not any(v for k, v in a.spent.items() if k != "xp")
                and not a.deleted
                and not a.pending
            )
            assert a.best > 1 and retry
            summary.append(
                dict(
                    seed=seed,
                    h=hours,
                    best=a.best,
                    battles=a.index - int(bool(a.fight_state)),
                    chain=peak,
                    retries=retry,
                    minimum_s=delay,
                    head=a.head,
                )
            )
        write("push-" + str(seed), rows)
    write("push-check", summary)


if __name__ == "__main__": push()
