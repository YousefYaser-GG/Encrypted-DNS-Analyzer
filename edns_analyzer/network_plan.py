
"""Generate validated execution plans for the local network lab."""

import argparse

from .network_scenarios import resolve_scenarios


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(
        description="Generate a network experiment plan"
    )

    parser.add_argument(
        "--mode",
        choices=["full", "preset", "custom"],
        default="full",
    )

    parser.add_argument("--scenario", default=None)
    parser.add_argument("--rtt", type=float, default=None)
    parser.add_argument("--loss", type=float, default=None)

    args = parser.parse_args(argv)

    try:
        scenarios = resolve_scenarios(
            mode=args.mode,
            scenario=args.scenario,
            added_rtt_ms=args.rtt,
            loss_pct=args.loss,
        )

    except ValueError as error:
        parser.error(str(error))

    for scenario in scenarios:
        print(
            f"{scenario.name} "
            f"{scenario.added_rtt_ms:g} "
            f"{scenario.loss_pct:g}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
