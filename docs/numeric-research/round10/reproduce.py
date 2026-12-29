"""Rerun into a temporary directory and compare every table byte for byte."""

import tempfile
from run import *

with tempfile.TemporaryDirectory() as tmp:
    new = Path(tmp)
    run(7, new)
    files = sorted(x.name for x in new.iterdir())
    if files != sorted(x.name for x in (ROOT / "raw").iterdir()):
        raise ValueError("inventory")
    for f in files:
        if (new / f).read_bytes() != (ROOT / "raw" / f).read_bytes():
            raise ValueError(f)
    print(len(files), "files matched")
