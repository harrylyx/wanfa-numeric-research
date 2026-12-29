"""Rebuild from checked-in models and locks only, never reading previous outputs from a sibling project."""

import argparse, csv, gzip, hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SRC = TOOLS.parent / "docs/numeric-research"
EXPECTED = json.loads((TOOLS / "generated.json").read_text())


def require(ok, msg):
    if not ok:
        raise SystemExit(str(msg))


def digest(p):
    with gzip.open(p, "rb") if p.suffix == ".gz" else p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(w, *args):
    print(w.name, " ".join(args)[:95], flush=True)
    subprocess.run([sys.executable, "-B", *args], check=True, cwd=w)


def prepare(root, stages):
    # Copy the slim input set. Exclude materialised outputs even if a previous
    # run has populated the source tree. Retain only historical timing logs.
    for f in SRC.rglob("*"):
        if not f.is_file() or "__pycache__" in f.parts or ".ruff_cache" in f.parts:
            continue
        p = f.relative_to(SRC)
        if str(p) in EXPECTED:
            continue
        if (
            p.parts[0] in stages
            and "raw" in p.parts
            and "correction" not in p.parts
            and f.suffix != ".log"
        ):
            continue
        dest = root / p
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest)
    for name in stages:
        (root / name / "raw").mkdir(exist_ok=True)
    if "round12" in stages:
        (root / "round12/capacity/raw").mkdir(exist_ok=True)


def verify_stage(w):
    count = 0
    for line in (w / "reproducibility.sha256").read_text().splitlines():
        h, p = line.split("  ", 1)
        if (
            "raw" not in Path(p).parts
            or "correction" in Path(p).parts
            or p.endswith(".log")
        ):
            continue
        require(digest(w / p) == h, f"Rerun mismatch: {w.name}/{p}")
        count += 1
    print(w.name, count, "raw outputs matched", flush=True)


def current(root, stages):
    if "round10" in stages:
        w = root / "round10"
        run(w, "run.py", "7", "raw")
        # Original rejected timing formula, preserved in correction/access.py.
        run(
            w,
            "-c",
            """import csv, sys
sys.path.insert(0,'correction')
from access import phase6
for name, rows in phase6().items():
    with open('correction/raw/'+name+'.csv','w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)""",
        )
        verify_stage(w)
        w = root / "round11"
        run(w, "gear.py")
        run(w, "search.py")
        run(w, "validate.py", "dev")
        run(w, "-m", "unittest", "test_structure")
        run(w, "validate.py", "transfer")
        run(w, "audit11.py")
        verify_stage(w)
        w = root / "round12"
        run(w, "pricing.py")
        for s in [w, w / "capacity"]:
            run(s, "grid.py")
            run(s, "gate.py", "dev")
            if s != w:
                run(s, "boundary.py")
            run(s, "-m", "unittest", "test_core")
            run(s, "gate.py", "transfer")
        run(w / "capacity", "verify.py", "record")
        verify_stage(w)
        w = root / "round13"
        run(w, "experiment.py", "dev")
        run(w, "experiment.py", "transfer")
        run(w, "audit.py", "record")
        verify_stage(w)
    w = root / "round14"
    run(w, "study.py", "dev")
    run(w, "study.py", "hold")
    run(w, "audit.py", "record")
    run(w, "example.py")
    from regressions import verify

    verify(w / "raw")
    verify_stage(w)


def compare(root, selected):
    faults = []
    for p in selected:
        f = root / p
        if not f.is_file():
            faults.append(("missing", p))
        elif digest(f) != EXPECTED[p]:
            faults.append(("changed", p))
    print(
        len(selected) - len(faults),
        "/",
        len(selected),
        "generated digests matched",
        flush=True,
    )
    require(not faults, faults)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage", choices=["current", "14", "early", "7", "8", "9", "fixtures", "all"]
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="new directory to retain the reconstructed research tree",
    )
    args = parser.parse_args()
    require(__debug__, "Python assertions must be enabled")
    if args.out:
        out = args.out.resolve()
        require(
            not out.exists() and not out.is_relative_to(SRC),
            "Choose a new directory outside docs/numeric-research",
        )
        out.mkdir(parents=True)
        execute(out, args.stage)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            execute(Path(tmp), args.stage)


def execute(out, stage):
    root = out / "docs/numeric-research"
    stages = (
        ["round" + str(i) for i in range(10, 15)]
        if stage in ("current", "all")
        else ["round14"]
        if stage == "14"
        else []
    )
    prepare(root, stages)
    if stages:
        current(root, stages)
        compare(root, [p for p in EXPECTED if p.split("/")[0] in stages])
    if stage not in ("current", "14"):
        from history import legacy

        legacy(root, stage, run, compare, EXPECTED)


if __name__ == "__main__":
    main()
