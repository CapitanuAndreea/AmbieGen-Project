"""Replay and evaluate generated warehouse-robot scenarios."""

import argparse
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
RESULTS_ROOT = ROOT / "results" / "robot"

from ambiegen.utils.a_star import AStarPlanner
from ambiegen.utils.robot_map import Map


START = (1, 1)
GOAL = (38, 38)
MAP_SIZE = 40
GRID_RESOLUTION = 1.0
ROBOT_RADIUS = 0.1


def _find_single(root, patterns):
    matches = []
    for pattern in patterns:
        matches.extend(root.glob(pattern))
    return sorted(set(matches))[0] if matches else None


def build_map(states, map_size=MAP_SIZE):
    map_builder = Map(map_size)
    map_points = map_builder.get_points_from_states(states)
    points = map_builder.get_points_cords(map_points)
    ox = [point[0] for point in points]
    oy = [point[1] for point in points]
    return map_builder, map_points, ox, oy


def validate_grid_path(path, obstacle_map):
    """Validate normalized, start-to-goal grid nodes and 8-connected transitions."""
    if not path or path[0] != START or path[-1] != GOAL:
        return False, 0

    grid_width = len(obstacle_map)
    grid_height = len(obstacle_map[0]) if grid_width else 0
    corner_contacts = 0
    for index, node in enumerate(path):
        if len(node) != 2 or not all(isinstance(value, (int, float)) for value in node):
            return False, corner_contacts
        x, y = node
        ix, iy = int(round(x)), int(round(y))
        if x != ix or y != iy:
            return False, corner_contacts
        if not (0 <= ix < grid_width and 0 <= iy < grid_height):
            return False, corner_contacts
        if obstacle_map[ix][iy]:
            return False, corner_contacts
        if index:
            previous_x, previous_y = path[index - 1]
            dx = abs(ix - int(round(previous_x)))
            dy = abs(iy - int(round(previous_y)))
            if dx > 1 or dy > 1 or (dx + dy == 0):
                return False, corner_contacts
            if dx == 1 and dy == 1:
                side_a = obstacle_map[ix][int(round(previous_y))]
                side_b = obstacle_map[int(round(previous_x))][iy]
                if side_a or side_b:
                    corner_contacts += 1
    return True, corner_contacts


def replay_scenario(states, budget_m=100.0, map_size=MAP_SIZE):
    _, map_points, ox, oy = build_map(states, map_size)
    planner = AStarPlanner(ox, oy, GRID_RESOLUTION, ROBOT_RADIUS)
    rx, ry, execution_time = planner.planning(
        START[0], START[1], GOAL[0], GOAL[1]
    )

    # A* reconstructs from goal to start. Normalize for endpoint and path checks.
    path = list(zip(rx, ry))

    complete = bool(path) and path[-1] == START and path[0] == GOAL
    if complete:
        path = list(reversed(path))

    reason = None
    corner_contacts = 0
    if not complete:
        reason = "NO_COMPLETE_PATH"
    else:
        path_valid, corner_contacts = validate_grid_path(path, planner.obstacle_map)
        if not path_valid:
            reason = "INVALID_GRID_PATH"

    length = 0.0
    if complete and reason is None:
        length = sum(
            math.hypot(
                path[index][0] - path[index - 1][0],
                path[index][1] - path[index - 1][1],
            )
            for index in range(1, len(path))
        )

    euclidean = math.hypot(GOAL[0] - START[0], GOAL[1] - START[1])
    detour = length / euclidean if euclidean else 0.0

    if reason is None and length > budget_m:
        reason = "DISTANCE_EXCEEDED"
    if reason is None:
        reason = "WITHIN_BUDGET"

    interior = map_points[1:-1, 1:-1]
    occupied = int((interior == 0).sum())
    occupancy_pct = 100.0 * occupied / interior.size

    return {
        "path": path,
        "path_length_m": length,
        "detour_factor": detour,
        "euclidean_start_goal_m": euclidean,
        "interior_obstacle_occupancy_pct": occupancy_pct,
        "corner_contacts": corner_contacts if complete else 0,
        "execution_time_s": execution_time,
        "verdict": "PASS" if reason == "WITHIN_BUDGET" else "FAIL",
        "reason": reason,
    }


def evaluate_experiment(experiment_path, budget_m=100.0):
    experiment_dir = experiment_path.parent
    experiment = json.loads(experiment_path.read_text(encoding="utf-8"))
    if experiment.get("status") != "completed":
        return []

    tcs_path = _find_single(experiment_dir, (
        "*_tcs_*/*.json",
        "*_tcs_*/**/*.json",
    ))
    if tcs_path is None:
        return []

    stats_path = _find_single(experiment_dir, (
        "*_stats_*/*-stats.json",
        "*_stats_*/**/*-stats.json",
    ))
    stats = {}
    if stats_path is not None:
        candidate = json.loads(stats_path.read_text(encoding="utf-8"))
        if "-stats.json" in stats_path.name or "stats" in stats_path.name:
            stats = candidate

    suites = json.loads(tcs_path.read_text(encoding="utf-8"))
    rows = []
    for run_name, suite in suites.items():
        run_stats = stats.get(run_name, {})
        reported_fitness = run_stats.get("fitness", [])
        reported_novelty = run_stats.get("novelty")
        for scenario_id, states in suite.items():
            try:
                result = replay_scenario(states, budget_m)
                error = ""
            except (TypeError, ValueError, IndexError, KeyError) as exc:
                result = {
                    "path_length_m": 0.0,
                    "detour_factor": 0.0,
                    "interior_obstacle_occupancy_pct": 0.0,
                    "corner_contacts": 0,
                    "execution_time_s": 0.0,
                    "verdict": "FAIL",
                    "reason": "INVALID_GRID_PATH",
                }
                error = repr(exc)

            try:
                reported = float(reported_fitness[int(scenario_id)])
            except (IndexError, TypeError, ValueError):
                reported = ""

            rows.append({
                "experiment": str(experiment_dir),
                "profile": experiment.get("profile", ""),
                "algorithm": experiment.get("algorithm", ""),
                "seed": experiment.get("seed", ""),
                "population": experiment.get("ga", {}).get("pop_size", ""),
                "generations": experiment.get("ga", {}).get("n_gen", ""),
                "suite_size": experiment.get("ga", {}).get("test_suite_size", ""),
                "run": run_name,
                "scenario": scenario_id,
                "reported_path_length_m": reported,
                "reported_diversity": reported_novelty if reported_novelty is not None else "",
                "actual_path_length_m": result["path_length_m"],
                "detour_factor": result["detour_factor"],
                "interior_obstacle_occupancy_pct": result["interior_obstacle_occupancy_pct"],
                "corner_contacts": result["corner_contacts"],
                "replay_execution_time_s": result["execution_time_s"],
                "verdict": result["verdict"],
                "reason": result["reason"],
                "error": error,
            })
    return rows


def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def summarize_experiments(scenario_rows):
    grouped = {}
    for row in scenario_rows:
        key = (
            row["experiment"], row["profile"], row["algorithm"], row["seed"],
            row["population"], row["generations"], row["suite_size"],
        )
        grouped.setdefault(key, []).append(row)

    summaries = []
    for key, rows in grouped.items():
        lengths = [row["actual_path_length_m"] for row in rows]
        detours = [row["detour_factor"] for row in rows]
        summaries.append({
            "experiment": key[0],
            "profile": key[1],
            "algorithm": key[2],
            "seed": key[3],
            "population": key[4],
            "generations": key[5],
            "suite_size": key[6],
            "scenario_count": len(rows),
            "pass_count": sum(row["verdict"] == "PASS" for row in rows),
            "fail_count": sum(row["verdict"] == "FAIL" for row in rows),
            "mean_actual_path_length_m": sum(lengths) / len(lengths) if lengths else 0.0,
            "max_actual_path_length_m": max(lengths) if lengths else 0.0,
            "mean_detour_factor": sum(detours) / len(detours) if detours else 0.0,
            "within_budget_count": sum(row["reason"] == "WITHIN_BUDGET" for row in rows),
            "distance_exceeded_count": sum(row["reason"] == "DISTANCE_EXCEEDED" for row in rows),
            "no_complete_path_count": sum(row["reason"] == "NO_COMPLETE_PATH" for row in rows),
            "invalid_grid_path_count": sum(row["reason"] == "INVALID_GRID_PATH" for row in rows),
            "reported_diversity": rows[0]["reported_diversity"],
        })
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results-root",
        type=Path,
        default=RESULTS_ROOT,
    )
    parser.add_argument("--budget", type=float, default=100.0)
    args = parser.parse_args()

    roots = [args.results_root] if args.results_root.is_dir() else []
    experiment_paths = sorted(
        path for root in roots for path in root.rglob("experiment.json")
    )
    scenario_rows = []
    skipped = 0
    for experiment_path in experiment_paths:
        experiment = json.loads(experiment_path.read_text(encoding="utf-8"))
        if experiment.get("status") != "completed":
            skipped += 1
            continue
        rows = evaluate_experiment(experiment_path, args.budget)
        if not rows:
            skipped += 1
        scenario_rows.extend(rows)

    scenario_fields = [
        "experiment", "profile", "algorithm", "seed", "population", "generations",
        "suite_size", "run", "scenario", "reported_path_length_m",
        "reported_diversity", "actual_path_length_m", "detour_factor",
        "interior_obstacle_occupancy_pct", "corner_contacts",
        "replay_execution_time_s", "verdict", "reason", "error",
    ]
    summary_fields = [
        "experiment", "profile", "algorithm", "seed", "population", "generations",
        "suite_size", "scenario_count", "pass_count", "fail_count",
        "mean_actual_path_length_m", "max_actual_path_length_m",
        "mean_detour_factor", "reported_diversity", "within_budget_count",
        "distance_exceeded_count", "no_complete_path_count",
        "invalid_grid_path_count",
    ]
    write_csv(args.results_root / "scenario_evaluation.csv", scenario_rows, scenario_fields)
    summaries = summarize_experiments(scenario_rows)
    write_csv(args.results_root / "experiment_summary.csv", summaries, summary_fields)
    print(
        f"Evaluated {len(scenario_rows)} scenarios across "
        f"{len(summaries)} completed experiments; skipped {skipped}."
    )


if __name__ == "__main__":
    main()
