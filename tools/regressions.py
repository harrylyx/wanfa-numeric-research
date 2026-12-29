"""Extract only the R15 comparison cases from a newly rebuilt R14."""

from pathlib import Path
import csv, io, sys

FIXTURE = Path(__file__).with_name("r15-cases.csv")


def extract(folder):
    with (folder / "dev.csv").open() as f:
        entries = {
            (x["panel"], x["team"], x["roles"], x["policy"]): x
            for x in csv.DictReader(f)
        }
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(
        [
            "panel",
            "team",
            "roles",
            "reason",
            "AF_safe",
            "BR_safe",
            "AF_peak",
            "BR_peak",
            "gained_pressure",
            "lost_pressure",
            "AF_ms",
            "BR_ms",
        ]
    )
    for (p, t, a, v), x in sorted(entries.items()):
        if v != "BR":
            continue
        base = entries[p, t, a, "AF"]
        old = x["original_gap"] == "1"
        worse = float(x["safe"]) < float(base["safe"])
        if not (old or worse):
            continue

        def cells(b, c):
            return " ".join(
                str(i / 4)
                for i, (l, r) in enumerate(zip(b["grid"], c["grid"]))
                if l == "C" and r != "C"
            )

        out.writerow(
            [
                p,
                t,
                a,
                "original" if old else "regression",
                base["safe"],
                x["safe"],
                base["top"],
                x["top"],
                cells(x, base),
                cells(base, x),
                base["route"],
                x["route"],
            ]
        )
    return buf.getvalue()


def verify(folder):
    if extract(folder) != FIXTURE.read_text():
        raise SystemExit("R15 regression cases changed")
    print("R15 cases matched")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
