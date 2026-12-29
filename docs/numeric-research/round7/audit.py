"""Independent read-only recomputation of event streams. Run once per directory."""

import csv, gzip, hashlib, sys, json
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

root = Path(__file__).resolve().parent


def check(path):
    sys.path.insert(0, str(path.parent.parent))
    from journey import Journey

    doc = json.loads(path.read_text())
    last = doc["rows"][-1]
    seed = last["seed"]
    # Constructor event occurs before the logging sink attaches.
    head = Journey(seed, [1, 1], last["policy"]).head
    seq = 1
    active = wall = best = battles = drops = spent = 0
    uid = 18
    bal = Counter()
    inc = Counter()
    sink = Counter()
    known = {r["seq"]: r for r in doc["rows"]}
    with gzip.open(path.with_suffix(".jsonl.gz"), "rb") as stream:
        for line in stream:
            seq += 1
            head = hashlib.sha256(head.encode() + line.rstrip(b"\n")).hexdigest()
            n, t, elapsed, op, d, payload = json.loads(line)
            assert n == seq and wall <= t and active <= elapsed <= t
            wall = t
            if op in ("first", "repeat", "loss", "optional"):
                battles += 1
                assert payload[0] == battles
                dt = payload[2] if op in ("first", "repeat") else payload[-1]
                assert elapsed - active == dt and 3_000_000 < dt <= 73_000_000
                active = elapsed
                if op == "first":
                    best += 1
                    assert payload[1] == best
                if op == "repeat":
                    assert 1 <= payload[1] <= best
                if op in ("first", "repeat"):
                    for it in payload[-1]:
                        uid += 1
                        drops += 1
                        assert it[0] == uid
                    assert all(a < 160 and b < 260 for a, b in payload[-2].values())
            if op == "craft":
                uid += 1
                assert payload[0] == uid
            if op in ("inherit", "enhance", "wash"):
                assert payload[0][0] == payload[1][0]
                if op == "wash":
                    assert sum(v[2] for v in payload[0][4]) == sum(
                        v[2] for v in payload[1][4]
                    )
            for key, v in d.items():
                bal[key] += v
                assert type(v) == int and bal[key] >= 0
                if v > 0:
                    inc[key] += v
                if v < 0:
                    sink[key] -= v
            if seq in known:
                r = known[seq]
                assert (
                    r["head"] == head
                    and r["best"] == best
                    and r["drops"] == drops
                    and r["battles"] == battles
                )
                assert r["hot"] + r["cold"] + r["pending"] + r["deleted"] + 18 == uid
    assert (
        seq == last["seq"]
        and bal == Counter(doc["balance"])
        and inc == Counter(doc["source"])
        and sink == Counter(doc["spent"])
    )
    return [path.stem, seq, battles, best, drops, head, "PASS"]


def main(folder):
    base = root / folder
    files = sorted((base / "raw").glob("*-[0-9]*.json"))
    files = [p for p in files if not p.name.endswith("-7d.json")]
    assert len(files) == 12, len(files)
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(check, files))
    with (base / "ledger-check.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["path", "events", "battles", "best", "drops", "hash", "audit"])
        w.writerows(rows)
    print(folder, "battles", sum(x[2] for x in rows), "paths", len(rows))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
