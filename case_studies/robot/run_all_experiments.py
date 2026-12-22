"""Run the reproducible warehouse-robot experiment matrix."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "case_studies" / "robot" / "run_experiment.py"
PROFILES = ("short", "long")
ALGORITHMS = ("random", "ga", "nsga2")


def experiment_dir(profile, algorithm, seed, population, generations, suite_size):
    name = f"seed_{seed}_p{population}_g{generations}_t{suite_size}"
    return ROOT / "results" / "robot" / profile / algorithm / name


def completed_matching(path):
    experiment = path / "experiment.json"
    if not experiment.is_file():
        return False
    try:
        metadata = json.loads(experiment.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    return metadata.get("status") == "completed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", nargs="+", choices=PROFILES, default=list(PROFILES))
    parser.add_argument("--algorithms", nargs="+", choices=ALGORITHMS, default=list(ALGORITHMS))
    parser.add_argument("--seeds", nargs="+", type=int, default=list(range(42, 52)))
    parser.add_argument("--population", type=int, default=30)
    parser.add_argument("--generations", type=int, default=30)
    parser.add_argument("--suite-size", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=3600, help="Per-run timeout in seconds.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pilot", action="store_true", help="Run only short/nsga2 seed 42, using pilot parameters.")
    args = parser.parse_args()

    if not 0 < args.suite_size <= args.population:
        parser.error("Require 0 < suite-size <= population.")
    if args.generations < 1:
        parser.error("Generations must be at least 1.")

    if args.pilot:
        profiles = ("short",)
        algorithms = ("nsga2",)
        seeds = (42,)
        population = 20
        generations = 10
        suite_size = 5
    else:
        profiles = tuple(args.profiles)
        algorithms = tuple(args.algorithms)
        seeds = tuple(args.seeds)
        population = args.population
        generations = args.generations
        suite_size = args.suite_size

    jobs = [
        (profile, algorithm, seed)
        for profile in profiles
        for algorithm in algorithms
        for seed in seeds
    ]
    nominal_evaluations = population * generations
    print(
        f"Nominal evaluation budget: {nominal_evaluations} "
        f"(population {population} x generations {generations})"
    )
    print("For Pymoo GA/NSGA-II/Random Search, A* calls may exceed this value.")

    completed = 0
    failed = 0
    skipped = 0
    for index, (profile, algorithm, seed) in enumerate(jobs, start=1):
        path = experiment_dir(profile, algorithm, seed, population, generations, suite_size)
        print(
            f"[{index}/{len(jobs)}] profile={profile} algorithm={algorithm} seed={seed}",
            flush=True,
        )
        if args.resume and completed_matching(path):
            print(f"  SKIP completed: {path}", flush=True)
            skipped += 1
            continue
        if args.dry_run:
            print(f"  DRY-RUN would use: {path}", flush=True)
            continue

        command = [
            sys.executable,
            str(RUNNER),
            "--profile", profile,
            "--algorithm", algorithm,
            "--seed", str(seed),
            "--population", str(population),
            "--generations", str(generations),
            "--suite-size", str(suite_size),
        ]
        try:
            subprocess.run(
                command,
                cwd=ROOT,
                check=True,
                timeout=args.timeout,
            )
            completed += 1
        except subprocess.TimeoutExpired:
            print(f"  FAILED timeout after {args.timeout} seconds", flush=True)
            failed += 1
        except subprocess.CalledProcessError as exc:
            print(f"  FAILED exit code {exc.returncode}", flush=True)
            failed += 1

    print(
        f"Summary: completed={completed}, failed={failed}, "
        f"skipped={skipped}, total={len(jobs)}"
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
