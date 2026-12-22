"""Animate a previously generated warehouse-robot scenario."""

import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from case_studies.robot.evaluate_scenarios import (  # noqa: E402
    RESULTS_ROOT,
    build_map,
    replay_scenario,
)


def discover_scenarios(results_root):
    discovered = []
    for metadata_path in sorted(results_root.rglob("experiment.json")):
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("status") != "completed":
            continue
        experiment_dir = metadata_path.parent
        matches = sorted(experiment_dir.glob("*_tcs_*/*-tcs.json"))
        if not matches:
            continue
        suites = json.loads(matches[0].read_text(encoding="utf-8"))
        for run_name, suite in suites.items():
            for scenario_id, states in suite.items():
                discovered.append({
                    "experiment_dir": experiment_dir,
                    "metadata": metadata,
                    "run": run_name,
                    "scenario_id": str(scenario_id),
                    "states": states,
                })
    return discovered


def choose_scenario(args, discovered):
    if args.select is not None:
        if args.select < 1 or args.select > len(discovered):
            raise ValueError(f"--select must be between 1 and {len(discovered)}.")
        return discovered[args.select - 1]

    if args.experiment is None:
        raise ValueError("Choose a scenario with --select or --experiment; use --list to browse.")

    experiment_path = args.experiment
    if experiment_path.is_file():
        experiment_path = experiment_path.parent
    match = next(
        (
            scenario for scenario in discovered
            if scenario["experiment_dir"].resolve() == experiment_path.resolve()
            and scenario["run"] == args.run
            and scenario["scenario_id"] == str(args.scenario)
        ),
        None,
    )
    if match is None:
        raise ValueError(
            f"No scenario {args.run}/{args.scenario} found in {experiment_path}."
        )
    return match


def list_scenarios(discovered, results_root):
    for index, scenario in enumerate(discovered, start=1):
        relative = scenario["experiment_dir"].relative_to(results_root)
        metadata = scenario["metadata"]
        print(
            f"{index:4d}. {relative} | {scenario['run']}/{scenario['scenario_id']} "
            f"| {metadata.get('algorithm')} | seed={metadata.get('seed')}"
        )


def show_scenario(scenario, interval):
    metadata = scenario["metadata"]
    _, _, ox, oy = build_map(scenario["states"])
    result = replay_scenario(scenario["states"], metadata.get("operational_budget_m", 100.0))
    path = result["path"]

    fig, ax = plt.subplots(figsize=(9, 8), constrained_layout=True)
    ax.scatter(ox, oy, s=12, marker="s", color="#3B3B3B", label="Obstacles and boundary")
    ax.scatter([1], [1], s=110, marker="o", color="#2CA02C", label="Start")
    ax.scatter([38], [38], s=130, marker="*", color="#1F77B4", label="Goal")

    if path:
        xs, ys = zip(*path)
        ax.plot(xs, ys, color="#E45756", alpha=0.35, linewidth=1.5, label="Planned path")
        route, = ax.plot([], [], color="#E45756", linewidth=2.5)
        robot, = ax.plot([], [], marker="o", markersize=10, color="#FF7F0E", label="Robot")

        def animate(frame):
            route.set_data(xs[:frame + 1], ys[:frame + 1])
            robot.set_data([xs[frame]], [ys[frame]])
            return route, robot

        animation = FuncAnimation(
            fig,
            animate,
            frames=len(path),
            interval=interval,
            blit=True,
            repeat=False,
        )
        fig._robot_animation = animation
    else:
        ax.text(
            0.5,
            0.5,
            "A complete route was not returned by the grid planner.",
            transform=ax.transAxes,
            ha="center",
            va="center",
            bbox={"facecolor": "white", "alpha": 0.9},
        )

    algorithm = metadata.get("algorithm", "unknown")
    profile = metadata.get("profile", "unknown")
    budget = metadata.get("operational_budget_m", 100.0)
    title = (
        f"{profile.title()} profile | {algorithm.upper()} | seed {metadata.get('seed')} "
        f"| scenario {scenario['scenario_id']}\n"
        f"Path: {result['path_length_m']:.2f} m | "
        f"Detour: {result['detour_factor']:.3f} | "
        f"{result['verdict']}: {result['reason']} (budget {budget:g} m)"
    )
    ax.set_title(title, fontsize=11)
    ax.set_xlabel("Grid x (m)")
    ax.set_ylabel("Grid y (m)")
    ax.set_xlim(-1, 40)
    ax.set_ylim(-1, 40)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks(range(0, 40, 5))
    ax.set_yticks(range(0, 40, 5))
    ax.grid(alpha=0.2)
    ax.legend(loc="upper left", fontsize=8)
    fig.text(
        0.5,
        -0.02,
        "Simplified grid-based A* demonstration; diagonal corner contacts are diagnostics, "
        "not physical collision measurements.",
        ha="center",
        fontsize=8,
    )
    plt.show()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, default=RESULTS_ROOT)
    parser.add_argument("--list", action="store_true", help="List completed scenarios and exit.")
    parser.add_argument("--select", type=int, help="Select a 1-based scenario index from --list.")
    parser.add_argument("--experiment", type=Path, help="Experiment directory or experiment.json.")
    parser.add_argument("--run", default="run0")
    parser.add_argument("--scenario", default="0")
    parser.add_argument("--interval", type=int, default=80, help="Animation interval in milliseconds.")
    args = parser.parse_args()

    discovered = discover_scenarios(args.results_root)
    if args.list:
        list_scenarios(discovered, args.results_root)
        return
    try:
        scenario = choose_scenario(args, discovered)
    except ValueError as exc:
        parser.error(str(exc))
    show_scenario(scenario, args.interval)


if __name__ == "__main__":
    main()
