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
                        help="salvage (default), trade, mixed, or competition with a second buyer")
    parser.add_argument("--cycles", type=int, default=3, help="attempts per scenario (default 3)")
    parser.add_argument("--starting-cash", type=int, default=9, help="opening coins for A (default 9)")
    parser.add_argument("--stock", type=int, help="initial ore supply (default unlimited)")
    parser.add_argument("--out", type=Path, help="new report directory")
    args = parser.parse_args()
    try:
        runs = compare(args.cycles, stock=args.stock, strategy=args.strategy,
                       starting_cash=args.starting_cash)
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

    print(f"Starting cash for A: {args.starting_cash}")
    print(finding(runs))
    print(f"{'Scenario':<20} {'A':>5} {'Net':>6} {'Shop':>6} {'Treasury':>10} {'Cycles':>11}")
    for s in runs:
        print(f"{s.label:<20} {s.final.agents['A'].cash:>5} {s.net:>+6} "
              f"{s.final.shop:>6} {s.final.treasury:>10} {s.completed:>7}/{args.cycles}")
        if s.progression:
            minimum = (f"blocked by {s.cash_blocker.result} at tick {s.cash_blocker.tick}"
                       if s.cash_blocker else str(s.minimum_cash))
            print(f"  A minimum starting cash: {minimum}. A route: "
                  f"{'completed' if s.route_completed else 'incomplete'}")
            if s.strategy == "competition":
                order = ", ".join(f"{e.actor} {e.result}" for e in s.purchases)
                print(f"  Purchase order: {order}. New blades: A {s.delivered('A')}, "
                      f"B {s.delivered('B')}. B cash: {s.final.agents['B'].cash}")
                continue
            print(f"  Final blade attempt: {s.progression.blades} held, "
                  f"{s.cycles[-1].cash} coins before purchase")
    print((target / "index.html").resolve())


if __name__ == "__main__":
    main()
