"""Run one reproducible AmbieGen warehouse-robot experiment.

Place this file in case_studies/robot/ inside AmbieGen-tool.
Requires the configurable min_path_length change in robot_problem.py.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILES = {"short": (5, 10), "long": (11, 15)}
ALGORITHMS = ("random", "ga", "nsga2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--algorithm", choices=ALGORITHMS, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--generations", type=int, default=10)
    parser.add_argument("--suite-size", type=int, default=5)
    args = parser.parse_args()
    if not 0 < args.suite_size <= args.population or args.generations < 1:
        parser.error("Require 0 < suite-size <= population and generations >= 1.")
    if not (ROOT / "optimize.py").is_file():
        parser.error("Place this file in AmbieGen-tool/case_studies/robot/.")

    sys.path.insert(0, str(ROOT))
    import config as cf

    low, high = PROFILES[args.profile]
    cf.robot_env.update(min_len=low, max_len=high, min_path_length=1.0)
    cf.ga.update(pop_size=args.population, n_gen=args.generations,
                 test_suite_size=args.suite_size)

    from optimize import main as optimize_main

    result_dir = ROOT / "results" / "robot" / args.profile / args.algorithm / f"seed_{args.seed}_p{args.population}_g{args.generations}_t{args.suite_size}"
    try:
        result_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"Result directory already exists: {result_dir}. Preserve or rename it before retrying.")

    metadata = {
        "profile": args.profile,
        "algorithm": args.algorithm,
        "seed": args.seed,
        "robot_env": dict(cf.robot_env),
        "ga": dict(cf.ga),
        "operational_budget_m": 100.0,
        "status": "running",
    }
    meta_path = result_dir / "experiment.json"
    def save_metadata():
        meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    save_metadata()
    print(f"Results: {result_dir}", flush=True)
    started = time.perf_counter()
    previous_cwd = Path.cwd()
    try:
        os.chdir(result_dir)
        optimize_main("robot", args.algorithm, 1, True, args.seed, False)
        metadata["status"] = "completed"
    except BaseException as exc:
        metadata["status"] = "failed"
        metadata["error"] = repr(exc)
        raise
    finally:
        os.chdir(previous_cwd)
        metadata["elapsed_seconds"] = time.perf_counter() - started
        save_metadata()


if __name__ == "__main__":
    main()
