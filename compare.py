"""Generate a standalone local Economy Lab report from the source checkout."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from studio.economy.comparison import STRATEGIES, compare
from studio.report import export, finding


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", choices=STRATEGIES, default="salvage",
                        help="salvage (default), direct trade, or salvage followed by one blade craft")
    parser.add_argument("--cycles", type=int, default=3, help="attempts per scenario (default 3)")
    parser.add_argument("--stock", type=int, help="initial ore supply (default unlimited)")
    parser.add_argument("--out", type=Path, help="new report directory")
    args = parser.parse_args()
    try:
        runs = compare(args.cycles, stock=args.stock, strategy=args.strategy)
        target = args.out or Path("reports/comparison")
        if args.out is None:
            number = 1
            while target.exists():
                number += 1
                target = Path(f"reports/comparison-{number}")
        export(runs, target)
    except FileExistsError:
        parser.error("Output already exists. Choose a new directory with --out.")
    except (ValueError, OSError) as error:
        parser.error(str(error))

    print(finding(runs))
    print(f"{'Scenario':<14} {'A':>5} {'Net':>6} {'Shop':>6} {'Treasury':>10} {'Completed':>11}")
    for s in runs:
        print(f"{s.name:<14} {s.final.agents['A'].cash:>5} {s.net:>+6} "
              f"{s.final.shop:>6} {s.final.treasury:>10} {s.completed:>7}/{args.cycles}")
        if s.progression:
            print(f"  Final blade attempt: {s.progression.blades} held, "
                  f"{s.cycles[-1].cash} coins before purchase")
    print((target / "index.html").resolve())


if __name__ == "__main__":
    main()
