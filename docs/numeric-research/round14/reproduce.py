"""Rebuild only R14 in a temporary directory, with read-only access to R13."""

from pathlib import Path
import shutil, subprocess, tempfile, sys

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / root.name
    shutil.copytree(root, work, ignore=shutil.ignore_patterns("raw", "__pycache__"))
    (work / "raw").mkdir()
    for name in ["round12", "round13"]:
        (work.parent / name).symlink_to(root.parent / name, target_is_directory=True)
    for args in [
        ["-m", "unittest", "test_heal"],
        ["study.py", "dev"],
        ["study.py", "hold"],
        ["audit.py", "record"],
    ]:
        subprocess.run([sys.executable, "-B", *args], cwd=work, check=True)

    def files(folder):
        return {x.name: x.read_bytes() for x in (folder / "raw").iterdir()}

    assert files(work) == files(root)
    print(len(files(root)), "raw outputs matched")
