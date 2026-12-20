"""Generate a standalone local Economy Lab report from the source checkout."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from studio.economy.comparison import SAMPLE_SEED, STRATEGIES, TWO_PLAYER, compare, completion_counts
from studio.report import export, export_batches, finding


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", choices=STRATEGIES, default="salvage",
                        help="shared starts both players together; competition adds B at the final purchase")
    parser.add_argument("--cycles", type=int, default=3, help="attempts per scenario (default 3)")
    parser.add_argument("--starting-cash", type=int, default=9, help="opening coins for A (default 9)")
    parser.add_argument("--stock", type=int, help="initial ore supply (default unlimited)")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--sample-seeds", type=int, metavar="N",
                           help="sample N seeds across the full 32-bit range for shared runs")
    selection.add_argument("--seeds", nargs=2, type=int, metavar=("FIRST", "LAST"),
                        help="inclusive seed range for shared runs")
    parser.add_argument("--batches", type=int, default=1,
                        help="repeat shared sampling with separate sampler seeds")
    parser.add_argument("--out", type=Path, help="new report directory")
    args = parser.parse_args()
    try:
        target = args.out or Path("reports/comparison")
        if args.out is None:
            number = 1
            while target.exists():
                number += 1
                target = Path(f"reports/comparison-{number}")
        if args.batches < 1:
            raise ValueError("Batch count must be positive")
        if args.batches > 1 and (args.strategy != "shared" or args.sample_seeds is None):
            raise ValueError("Multiple batches require --strategy shared and --sample-seeds")

        def simulate(index):
            return compare(args.cycles, stock=args.stock, strategy=args.strategy,
                           starting_cash=args.starting_cash,
                           seed_range=tuple(args.seeds) if args.seeds else None,
                           sample_size=args.sample_seeds, sampler_seed=SAMPLE_SEED + index)

        if args.batches > 1:
            export_batches((simulate(i) for i in range(args.batches)), target)
            print((target / "index.html").resolve())
            return
        runs = simulate(0)
        export(runs, target)
    except FileExistsError:
        parser.error("Output already exists. Choose a new directory with --out.")
    except (ValueError, OSError) as error:
        parser.error(str(error))

    print(f"Starting cash for A: {args.starting_cash}")
    print(finding(runs))
    if runs[0].is_sweep:
        print(f"{'Scenario':<16} {'A only':>8} {'B only':>8} {'Both':>8} {'Neither':>8}")
        for row in completion_counts(runs):
            print("{scenario:<16} {a_only:>8} {b_only:>8} {both:>8} {neither:>8}".format(**row))
        print((target / "index.html").resolve())
        return
    cycles_label = "Joint" if args.strategy == "shared" else "Cycles"
    print(f"{'Scenario':<20} {'A':>5} {'Net':>6} {'Shop':>6} {'Treasury':>10} {cycles_label:>11}")
    for s in runs:
        print(f"{s.label:<20} {s.final.agents['A'].cash:>5} {s.net:>+6} "
              f"{s.final.shop:>6} {s.final.treasury:>10} {s.completed:>7}/{args.cycles}")
        if s.progression:
            minimum = (f"blocked by {s.cash_blocker.result} at tick {s.cash_blocker.tick}"
                       if s.cash_blocker else str(s.minimum_cash))
            print(f"  A minimum starting cash: {minimum}. A route: "
                  f"{'completed' if s.route_completed else 'incomplete'}")
            if s.strategy == "shared":
                print(f"  Cycles: A {s.cycles_completed_by('A')}, B {s.cycles_completed_by('B')}. "
                      f"B route: {'completed' if s.b_route_completed else 'incomplete'}")
            if s.strategy in TWO_PLAYER:
                order = ", ".join(f"{e.actor} {e.result}" for e in s.purchases)
                print(f"  Purchase order: {order}. New blades: A {s.delivered('A')}, "
                      f"B {s.delivered('B')}. B cash: {s.final.agents['B'].cash}")
                continue
            print(f"  Final blade attempt: {s.progression.blades} held, "
                  f"{s.cycles[-1].cash} coins before purchase")
    print((target / "index.html").resolve())


if __name__ == "__main__":
    main()
