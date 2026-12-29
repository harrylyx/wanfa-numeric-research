"""Stage strict battle as the research engine with its own rules hash. No historical outputs modified."""

from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
import subprocess, sys

source = Path(__file__).resolve().parent
with TemporaryDirectory() as folder:
    tmp = Path(folder)
    tests = tmp / "round7" / "v3"
    tests.mkdir(parents=True)
    (tmp / "round6").mkdir()
    for name in ["qd6-high-holdout-raw.csv", "mech6-holdout-raw.csv"]:
        copyfile(source.parent.parent / "round6" / name, tmp / "round6" / name)
    for name in [
        "model.py",
        "journey.py",
        "gates.json",
        "baseline.json",
        "candidate.json",
        "regression.py",
        "edges.py",
        "acceptance.py",
        "recovery.py",
        "experiments.py",
        "economy.py",
    ]:
        copyfile(source / name, tests / name)
    copyfile(source / "strict" / "battle.py", tests / "battle.py")
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "-v",
            "regression",
            "edges",
            "acceptance",
        ],
        cwd=tests,
        check=True,
    )
