"""Summarize a checked matched run for the report without copying raw data."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gui.evaluation_data import averages, folders, validated  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", help="Saved matched run ID. Defaults to the latest, including incomplete runs.")
    args = p.parse_args(argv)
    runs = folders("matched")
    selected = next((path for path in runs if args.run is None or args.run == path.name), None)
    if selected is None:
        p.error("No matching run. Open Experiment 03 and choose Matched protocols.")
    try:
        meta, stats = validated(selected)
        out = averages(stats).sort_values(["workers", "requested_mode", "protocol", "policy"])
        out.insert(0, "run_id", selected.name)
        for key in ("rounds", "count_per_batch"):
            out[key] = meta[key]
        print(f"{selected.name} · {len(stats)} checked batches · "
              f"{int(stats.successes.sum())}/{int(stats.attempts.sum())} successful")
        if (meta["rounds"], meta["count_per_batch"]) != (4, 100):
            print("This run uses a shorter schedule than the 4 × 100 evaluation.")
        print(out.drop(columns=["run_id", "count_per_batch", "rounds"]).round(3).to_string(index=False))
        folder = ROOT / "results" / "exports"
        folder.mkdir(exist_ok=True)
        target = folder / f"matched_{selected.name}.csv"
        content = out.to_csv(index=False, float_format="%.6f").encode()
        if target.exists():
            if target.read_bytes() != content:
                p.error(f"An export already exists with different content. Review {target.name}.")
        else:
            with target.open("xb") as stream:
                stream.write(content)
        print(f"Comparison saved to {target.relative_to(ROOT)}")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        p.error(f"Comparison withheld. {exc}")


if __name__ == "__main__":
    main()
