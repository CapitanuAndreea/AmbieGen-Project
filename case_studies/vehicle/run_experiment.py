import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")  # save images without opening windows

ROOT = Path(__file__).resolve().parents[2]
# profile -> (min_len, max_len, min_angle, max_angle), see config.vehicle_env
PROFILES = {"highway": (15, 30, 10, 40), "mountain": (5, 15, 40, 80)}
ALGORITHMS = ("random", "ga", "nsga2")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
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
        parser.error("Place this file in AmbieGen-tool/case_studies/vehicle/.")

    sys.path.insert(0, str(ROOT))
    import config as cf

    min_len, max_len, min_angle, max_angle = PROFILES[args.profile]
    cf.vehicle_env.update(min_len=min_len, max_len=max_len,
                          min_angle=min_angle, max_angle=max_angle)
    cf.ga.update(pop_size=args.population, n_gen=args.generations,
                 test_suite_size=args.suite_size)

    from optimize import main as optimize_main

    result_dir = ROOT / "results" / "vehicle" / args.profile / args.algorithm / f"seed_{args.seed}_p{args.population}_g{args.generations}_t{args.suite_size}"
    try:
        result_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"Result directory already exists: {result_dir}. Preserve or rename it before retrying.")

    metadata = {
        "profile": args.profile,
        "algorithm": args.algorithm,
        "seed": args.seed,
        "vehicle_env": dict(cf.vehicle_env),
        "ga": dict(cf.ga),
        # AmbieGen's VehicleProblem constraint: deviation >= 5 (out["G"] = 5 + fitness)
        "critical_deviation": 5.0,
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
        optimize_main("vehicle", args.algorithm, 1, True, args.seed, False)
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
