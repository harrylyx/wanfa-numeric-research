import random


def panel(seed):
    r = random.Random(seed)
    n = r.choice([2, 3])
    targets = [
        (n, r.randint(810, 1020) / n, r.randint(0, 12), r.randint(10, 15)),
        (1, r.randint(580, 720), r.randint(65, 150), r.randint(6, 10)),
        (1, r.randint(1450, 1670), r.randint(0, 8), r.randint(15, 20)),
    ]
    level = r.randint(1700, 100000)
    old = r.randint(1, level // 10)
    levels = [
        r.choice((level, level - 10, old, level - 100, level + 5)) for _ in range(6)
    ]
    return targets, level, old, levels
