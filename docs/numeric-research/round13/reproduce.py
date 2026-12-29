"""Replay fixed samples with byte comparisons, never overwrite the study."""

from pathlib import Path
import tempfile, subprocess, sys, shutil

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / root.name
    shutil.copytree(root, work, ignore=shutil.ignore_patterns("raw", "__pycache__"))
    (work / "raw").mkdir()
    (work.parent / "round12").symlink_to(
        root.parent / "round12", target_is_directory=True
    )
    for script, step in [
        ("experiment", "dev"),
        ("experiment", "transfer"),
        ("audit", "record"),
    ]:
        subprocess.run(
            [sys.executable, "-B", script + ".py", step], check=True, cwd=work
        )

    def contents(p):
        return {f.name: f.read_bytes() for f in (p / "raw").iterdir()}

    assert contents(root) == contents(work)
    print(len(contents(root)), "raw files matched")
