"""Consume each canonical event once. Retain non-passive events and batch digests."""

import hashlib, json
from collections import Counter


class Auditor:
    def __init__(self, a, stream):
        self.stream = stream
        self.seq = 1
        self.uid = 18
        self.head = a.head
        self.bal = Counter()
        self.battles = self.best = self.active = self.wall = self.drops = 0
        self.chunks = []

    def __call__(self, line):
        seq, wall, active, op, delta, x = json.loads(line)
        assert (
            seq == self.seq + 1 and wall >= self.wall and self.active <= active <= wall
        )
        self.seq = seq
        self.wall = wall
        self.head = hashlib.sha256(self.head.encode() + line.encode()).hexdigest()
        if op in ("first", "repeat", "loss", "optional"):
            self.battles += 1
            assert self.battles == x[0]
            elapsed = x[2] if op in ("first", "repeat") else x[-1]
            assert 3000000 < elapsed <= 73000000 and self.active + elapsed == active
            self.active = active
            if op == "first":
                self.best += 1
                assert self.best == x[1]
            if op == "repeat":
                assert 1 <= x[1] <= self.best
            if op in ("first", "repeat"):
                for it in x[-1]:
                    self.uid += 1
                    self.drops += 1
                    assert self.uid == it[0]
                assert all(0 <= m < 160 and 0 <= h < 260 for m, h in x[-2].values())
        if op == "craft":
            self.uid += 1
            assert x[0] == self.uid
        if op.startswith("batch_"):
            assert len(set(old[0] for old, new in x)) == len(x)
            for old, new in x:
                assert old[0] == new[0]
                if op == "batch_wash":
                    assert sum(a[2] for a in old[4]) == sum(a[2] for a in new[4])
        for k, v in delta.items():
            self.bal[k] += v
            assert type(v) == int and self.bal[k] >= 0
        if op != "repeat" or seq % 4096 == 0:
            self.stream.write(line + "\n")
        if seq % 4096 == 0:
            self.chunks.append([seq, self.head, self.uid, self.best, self.battles])

    def verify(self, a):
        assert self.bal == a.bal and self.head == a.head and self.seq == a.seq
        assert (
            self.best == a.best
            and self.battles == a.counts["battles"]
            and self.uid == a.uid
        )
        assert self.drops == a.counts["drops"]
        a.check()
