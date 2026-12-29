"""Ordered historical entry points. Run in a new isolated copy via rebuild.py."""

import shutil
import subprocess
import sys


def log_test(folder, name, *args):
    path = folder / "raw" / (name + ".log")
    print("Running tests:", path, flush=True)
    with path.open("w") as f:
        result = subprocess.run(
            [sys.executable, "-B", *args],
            cwd=folder,
            stdout=f,
            stderr=subprocess.STDOUT,
        )
    if result.returncode:
        print(path.read_text()[-2400:])
    result.check_returncode()


def legacy(root, stage, run, compare, expected):
    def batch(w, scripts):
        for name in scripts.split():
            run(w, name + ".py")

    def check(n):
        compare(root, [p for p in expected if p.startswith("round" + n + "/")])

    r6 = root / "round6"
    if stage in ("early", "all"):
        run(root, "research.py", "--section", "combat")
        run(root, "candidate2.py")
        batch(root / "round3", "fit verify")
        batch(root / "round4", "compare generic pool wash pool-holdout attribute-test")
        batch(root / "round5", "response summarize cadence qd upgrades stress pressure")
        batch(
            r6,
            "engine-tests fit6a fit6b fit6c fit6d qd6 qd6b qd6c holdout6 qd6-holdout highpressure-dev highpressure-holdout qd6-high-holdout mech6 mech6-holdout role-viability rescue-dev rescue-holdout micro concentrate",
        )
        run(r6 / "auto-push-check", "check.py")
        compare(
            root,
            [
                p
                for p in expected
                if "/" not in p
                or p.split("/")[0] in ("round3", "round4", "round5", "round6")
            ],
        )
    else:
        # R7–R9 test two R6 regression tables. Neither is an input download.
        batch(r6, "qd6-high-holdout mech6-holdout")
        compare(
            root, ["round6/qd6-high-holdout-raw.csv", "round6/mech6-holdout-raw.csv"]
        )
    if stage in ("7", "all"):
        w = root / "round7"
        for v in (".", "v2", "v3"):
            sub = w / v
            run(sub, "develop.py")
            log_test(sub, "p0", "regression.py")
            batch(sub, "experiments economy")
            run(w, "audit.py", v)
        sub = w / "v3"
        log_test(sub, "edges", "edges.py")
        run(sub, "edges.py", "--transfer")
        log_test(sub, "acceptance", "acceptance.py")
        batch(sub, "confirmation paths two strict_check")
        log_test(sub, "strict-tests", "verify_strict.py")
        run(w, "summarize.py")
        check("7")
    if stage in ("8", "all"):
        w = root / "round8"
        shutil.copyfile(w / "initial.json", w / "candidate.json")
        run(w, "experiments.py", "dev")
        run(w, "allocation.py")
        log_test(
            w,
            "final-tests",
            "-m",
            "unittest",
            "-v",
            "regression",
            "edges",
            "acceptance",
            "hard",
            "transactions",
        )
        run(w, "experiments.py", "holdout")
        run(w, "-c", "from economy import run;run(('low',2121111,1))")
        batch(w, "economy auto")
        for test in ("roles", "winners", "owned"):
            run(w, "isolation.py", test)
        batch(w, "tree_check diagnosis verify")
        check("8")
    if stage in ("9", "all"):
        w = root / "round9"
        log_test(
            w,
            "final-tests",
            "-m",
            "unittest",
            "-v",
            "regression",
            "edges",
            "acceptance",
            "hard",
            "transactions",
            "checks",
        )
        batch(w, "budget study archive forge economy paths bounds diagnostic verify")
        run(w, "-c", "import crosscheck;crosscheck.audit()")
        check("9")
