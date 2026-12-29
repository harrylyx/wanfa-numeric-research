"""Rebuild both sealed stages in a temporary tree and compare raw bytes."""

from pathlib import Path
import shutil, sys, tempfile, subprocess

ROOT = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    work = Path(d) / ROOT.name
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns("raw", "__pycache__"))
    for name in ("round10", "round11"):
        (work.parent / name).symlink_to(ROOT.parent / name, target_is_directory=True)
    for stage in (".", "capacity"):
        w = work / stage
        (w / "raw").mkdir()

        def run(*args):
            subprocess.run([sys.executable, "-B", *args], check=True, cwd=w)

        if stage == ".":
            run("pricing.py")
        run("grid.py")
        run("gate.py", "dev")
        if stage == "capacity":
            run("boundary.py")
        run("-m", "unittest", "test_core")
        run("gate.py", "transfer")
        if stage == "capacity":
            run("verify.py", "record")
        expected = ROOT / stage / "raw"
        assert {f.name for f in expected.iterdir()} == {
            f.name for f in (w / "raw").iterdir()
        }
        for f in sorted(expected.iterdir()):
            assert f.read_bytes() == (w / "raw" / f.name).read_bytes(), f.name
        print(stage, len(list(expected.iterdir())), "raw files matched")
