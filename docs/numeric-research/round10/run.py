"""Run only registered phases, in order. Stop at a failed precondition."""

import csv, hashlib, sys, json, importlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify(lock):
    for line in (ROOT / lock).read_text().splitlines():
        h, name = line.split("  ", 1)
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != h:
            raise RuntimeError(name)


def run(stop, directory):
    if not __debug__ or stop not in range(1, 8):
        raise ValueError
    directory.mkdir(exist_ok=True)
    verify("protocol.sha256")
    results = {}
    for i, module in enumerate(
        [
            "foundation",
            "clockwork",
            "archetypes",
            "loadout",
            "matrix",
            "access",
            "transfer",
        ][:stop],
        1,
    ):
        verify(f"step{i}.sha256")
        result = getattr(importlib.import_module(module), f"phase{i}")()
        if isinstance(result, list):
            result = {module: result}
        results[module] = {}
        for name, rows in result.items():
            with (directory / (name + ".csv")).open("w") as f:
                w = csv.DictWriter(f, fieldnames=rows[0])
                w.writeheader()
                w.writerows(rows)
            results[module][name] = len(rows)
        print(module, results[module], flush=True)
    (directory / "completed.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    run(int(sys.argv[1]), Path(sys.argv[2]))
