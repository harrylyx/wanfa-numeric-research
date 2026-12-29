import random


def unseen(seed):
    r = random.Random(seed)
    n = r.choice([2, 3])
    return [
        (n, r.randint(810, 1020) / n, r.randint(0, 12), r.randint(10, 15)),
        (1, r.randint(580, 720), r.randint(65, 150), r.randint(6, 10)),
        (1, r.randint(1450, 1670), r.randint(0, 8), r.randint(15, 20)),
    ]
