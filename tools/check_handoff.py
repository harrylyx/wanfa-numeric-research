"""Read-only checks for the R14 publication. Run from any working directory."""

import argparse
from rebuild import EXPECTED
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1] / "docs/numeric-research"
LAST = BASE / "round14"


def require(ok, label):
    if not ok:
        raise SystemExit("FAILED " + str(label))


def verify(folder):
    entries = (folder / "reproducibility.sha256").read_text().splitlines()
    deferred = 0
    for line in entries:
        digest, name = line.split("  ", 1)
        path = folder / name
        require(path.resolve().is_relative_to(BASE), name)
        k = path.relative_to(BASE).as_posix()
        if k in EXPECTED:
            if path.suffix != ".gz":
                require(EXPECTED[k] == digest, k)
            deferred += 1
            continue
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, path)
    print(
        folder.name,
        len(entries) - deferred,
        "digests OK, generated separately:",
        deferred,
        flush=True,
    )


def run(folder, *args):
    subprocess.run([sys.executable, "-B", *args], cwd=folder, check=True)


def summary(name):
    with (LAST / "raw" / (name + "_summary.csv")).open(newline="") as f:
        return {(r["policy"], r["group"], r["ref"]): r for r in csv.DictReader(f)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--replay",
        action="store_true",
        help="also rebuild R14 raw files in a temporary tree",
    )
    args = parser.parse_args()
    require(__debug__, "leave Python assertions enabled")
    for i in range(7, 15):
        verify(BASE / f"round{i}")
    run(LAST, "-m", "unittest", "test_heal")
    run(LAST, "example.py")
    result = json.loads((LAST / "raw/decision.json").read_text())
    require(result["local"] and not result["formal"], "R14 decision")
    dev = summary("dev")
    hold = summary("hold")

    def match(row, **vals):
        for k, v in vals.items():
            require(float(row[k]) == v, (k, row[k], v))

    match(dev["BR", "nine", "old"], n=9, improved=7, worse=0, rescued=15, grid_loss=4)
    match(dev["BR", "1", "old"], worse=7)
    match(dev["BR", "2", "old"], worse=1)
    match(hold["BR", "2", "add"], n=864, gained=32, median_ms=3100)
    match(hold["BR", "3", "add"], n=432, gained=0, median_ms=2700)
    if args.replay:
        run(BASE.parent.parent, "tools/rebuild.py", "14")
    print("R14 handoff OK | local=True | formal=False")


if __name__ == "__main__":
    main()
