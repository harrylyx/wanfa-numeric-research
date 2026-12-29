"""Read-only replay in an isolated, temporary research tree."""

from pathlib import Path
import shutil, sys, tempfile, subprocess

ROOT = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    work = Path(d) / "round11"
    work.mkdir()
    (work / "raw").mkdir()
    (work.parent / "round10").symlink_to(
        ROOT.parent / "round10", target_is_directory=True
    )
    for pattern in ["*.py", "*.cpp", "*.sha256", "*.md"]:
        for file in ROOT.glob(pattern):
            shutil.copyfile(file, work / file.name)

    def run(*args):
        subprocess.run([sys.executable, "-B", *args], check=True, cwd=work)

    run("gear.py")
    run("search.py")
    run("validate.py", "dev")
    run("-m", "unittest", "test_structure")
    # The original verbose log contains runtime in seconds. Verify its
    # registered bytes separately from the fresh pass/fail assertion.
    shutil.copyfile(ROOT / "raw/tests.log", work / "raw/tests.log")
    run("validate.py", "transfer")
    run("audit11.py")
    files = sorted(f.name for f in (ROOT / "raw").iterdir())
    assert files == sorted(f.name for f in (work / "raw").iterdir())
    for f in files:
        if f != "tests.log":
            assert (ROOT / "raw" / f).read_bytes() == (work / "raw" / f).read_bytes(), f
    print(len(files) - 1, "data files matched")
