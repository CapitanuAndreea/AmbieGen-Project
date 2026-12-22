"""Summarize independent robot experiment runs and create comparison plots."""

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]
RESULTS_ROOT = ROOT / "results" / "robot"
ALGORITHM_ORDER = ("random", "ga", "nsga2")
ALGORITHM_LABELS = {
    "random": "Random Search",
    "ga": "GA",
    "nsga2": "NSGA-II",
}
COLORS = {
    "random": "#4C78A8",
    "ga": "#F58518",
    "nsga2": "#54A24B",
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def numeric_values(rows, field):
    values = []
    for row in rows:
        try:
            value = float(row[field])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(value):
            values.append(value)
    return values


def describe(values):
    if not values:
        return {"mean": "", "median": "", "stdev": "", "max": ""}
    return {
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else 0.0,
        "max": max(values),
    }


def load_run_records(scenario_rows, experiment_rows, population, generations, suite_size):
    scenarios_by_experiment = defaultdict(list)
    for row in scenario_rows:
        if (
            row.get("population") == str(population)
            and row.get("generations") == str(generations)
            and row.get("suite_size") == str(suite_size)
        ):
            scenarios_by_experiment[row["experiment"]].append(row)

    runs = []
    for summary in experiment_rows:
        if (
            summary.get("population") != str(population)
            or summary.get("generations") != str(generations)
            or summary.get("suite_size") != str(suite_size)
        ):
            continue
        experiment = summary["experiment"]
        scenarios = scenarios_by_experiment.get(experiment, [])
        if not scenarios:
            continue

        valid = [
            row for row in scenarios
            if row.get("reason") in ("WITHIN_BUDGET", "DISTANCE_EXCEEDED")
        ]
        lengths = numeric_values(valid, "actual_path_length_m")
        detours = numeric_values(valid, "detour_factor")
        occupancy = numeric_values(scenarios, "interior_obstacle_occupancy_pct")
        failure_rate = (
            100.0 * sum(row.get("verdict") == "FAIL" for row in scenarios) / len(scenarios)
        )

        metadata_path = Path(experiment) / "experiment.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        run = {
            "experiment": experiment,
            "profile": summary["profile"],
            "algorithm": summary["algorithm"],
            "seed": summary["seed"],
            "population": population,
            "generations": generations,
            "suite_size": suite_size,
            "scenario_count": len(scenarios),
            "valid_path_count": len(valid),
            "mean_path_length_m": statistics.mean(lengths) if lengths else "",
            "median_path_length_m": statistics.median(lengths) if lengths else "",
            "stdev_path_length_m": statistics.stdev(lengths) if len(lengths) > 1 else 0.0,
            "max_path_length_m": max(lengths) if lengths else "",
            "mean_detour_factor": statistics.mean(detours) if detours else "",
            "mean_obstacle_occupancy_pct": statistics.mean(occupancy) if occupancy else "",
            "failure_rate_pct": failure_rate,
            "pass_count": sum(row.get("verdict") == "PASS" for row in scenarios),
            "distance_exceeded_count": sum(row.get("reason") == "DISTANCE_EXCEEDED" for row in scenarios),
            "no_complete_path_count": sum(row.get("reason") == "NO_COMPLETE_PATH" for row in scenarios),
            "invalid_grid_path_count": sum(row.get("reason") == "INVALID_GRID_PATH" for row in scenarios),
            "diversity": summary.get("reported_diversity", ""),
            "execution_time_s": metadata.get("elapsed_seconds", ""),
        }
        runs.append(run)
    return runs


def grouped_run_summary(runs):
    groups = defaultdict(list)
    for run in runs:
        groups[(run["profile"], run["algorithm"])].append(run)

    output = []
    metrics = (
        ("mean_path_length_m", "run_mean_path_length_m"),
        ("median_path_length_m", "run_median_path_length_m"),
        ("stdev_path_length_m", "within_run_stdev_path_length_m"),
        ("max_path_length_m", "run_max_path_length_m"),
        ("mean_detour_factor", "run_mean_detour_factor"),
        ("mean_obstacle_occupancy_pct", "run_mean_obstacle_occupancy_pct"),
        ("failure_rate_pct", "run_failure_rate_pct"),
        ("diversity", "run_diversity"),
        ("execution_time_s", "run_execution_time_s"),
    )
    for (profile, algorithm), group in sorted(groups.items()):
        row = {
            "profile": profile,
            "algorithm": algorithm,
            "independent_runs": len(group),
        }
        for field, prefix in metrics:
            stats = describe(numeric_values(group, field))
            for statistic, value in stats.items():
                row[f"{prefix}_{statistic}"] = value
        row["total_scenarios"] = sum(int(run["scenario_count"]) for run in group)
        row["total_pass"] = sum(int(run["pass_count"]) for run in group)
        row["total_distance_exceeded"] = sum(int(run["distance_exceeded_count"]) for run in group)
        row["total_no_complete_path"] = sum(int(run["no_complete_path_count"]) for run in group)
        row["total_invalid_grid_path"] = sum(int(run["invalid_grid_path_count"]) for run in group)
        output.append(row)
    return output


def save_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write to {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_run_boxplots(runs, out_dir, profile):
    metrics = [
        ("mean_path_length_m", "Run mean path length (m)", "path_length_boxplot.png"),
        ("mean_detour_factor", "Run mean detour factor", "detour_factor_boxplot.png"),
        ("failure_rate_pct", "Operational requirement violations (%)", "violation_rate_boxplot.png"),
        ("diversity", "Reported scenario diversity", "diversity_boxplot.png"),
        ("execution_time_s", "Experiment execution time (s)", "execution_time_boxplot.png"),
    ]
    for field, label, filename in metrics:
        fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
        data, labels, colors = [], [], []
        for algorithm in ALGORITHM_ORDER:
            selected = [
                run for run in runs
                if run["profile"] == profile and run["algorithm"] == algorithm
            ]
            values = numeric_values(selected, field)
            if values:
                data.append(values)
                labels.append(ALGORITHM_LABELS[algorithm])
                colors.append(COLORS[algorithm])
        if not data:
            plt.close(fig)
            continue
        box = ax.boxplot(data, tick_labels=labels, patch_artist=True, showmeans=True)
        for patch, color in zip(box["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.65)
        ax.set_title(f"{label} across independent runs ({profile} profile)")
        ax.set_ylabel(label)
        ax.grid(axis="y", alpha=0.25)
        fig.savefig(out_dir / f"{profile}_{filename}", dpi=300)
        plt.close(fig)


def load_convergence(run):
    experiment_dir = Path(run["experiment"])
    matches = sorted(experiment_dir.glob("*_stats_*/*-conv.json"))
    if not matches:
        return {}
    data = json.loads(matches[0].read_text(encoding="utf-8"))
    run_data = data.get("run0", {})
    convergence = {}
    for evaluation, value in run_data.items():
        try:
            convergence[int(evaluation)] = float(value)
        except (TypeError, ValueError):
            continue
    return convergence


def plot_convergence(runs, out_dir, profile):
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    plotted = False
    for algorithm in ALGORITHM_ORDER:
        selected = [
            run for run in runs
            if run["profile"] == profile and run["algorithm"] == algorithm
        ]
        curves = [load_convergence(run) for run in selected]
        curves = [curve for curve in curves if curve]
        if not curves:
            continue
        common_evaluations = sorted(set.intersection(*(set(curve) for curve in curves)))
        if not common_evaluations:
            continue
        averages = [
            statistics.mean(curve[evaluation] for curve in curves)
            for evaluation in common_evaluations
        ]
        ax.plot(
            common_evaluations,
            averages,
            label=ALGORITHM_LABELS[algorithm],
            color=COLORS[algorithm],
            linewidth=2,
        )
        plotted = True
    if plotted:
        ax.set_title(f"Mean best-so-far convergence ({profile} profile)")
        ax.set_xlabel("Objective evaluations")
        ax.set_ylabel("Best path length (m)")
        ax.grid(alpha=0.25)
        ax.legend()
        fig.savefig(out_dir / f"{profile}_convergence.png", dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, default=RESULTS_ROOT)
    parser.add_argument("--population", type=int, default=30)
    parser.add_argument("--generations", type=int, default=30)
    parser.add_argument("--suite-size", type=int, default=10)
    args = parser.parse_args()

    scenario_path = args.results_root / "scenario_evaluation.csv"
    summary_path = args.results_root / "experiment_summary.csv"
    if not scenario_path.is_file() or not summary_path.is_file():
        parser.error("Run evaluate_scenarios.py first to create the evaluation CSV files.")

    scenarios = read_csv(scenario_path)
    experiment_summaries = read_csv(summary_path)
    runs = load_run_records(
        scenarios,
        experiment_summaries,
        args.population,
        args.generations,
        args.suite_size,
    )
    if not runs:
        parser.error("No evaluated experiments match the requested parameters.")

    out_dir = args.results_root / "analysis" / f"p{args.population}_g{args.generations}_t{args.suite_size}"
    out_dir.mkdir(parents=True, exist_ok=True)
    save_csv(out_dir / "run_level_summary.csv", runs)
    grouped = grouped_run_summary(runs)
    save_csv(out_dir / "algorithm_profile_summary.csv", grouped)

    for profile in sorted({run["profile"] for run in runs}):
        plot_run_boxplots(runs, out_dir, profile)
        plot_convergence(runs, out_dir, profile)

    print(
        f"Analyzed {len(runs)} independent runs ({sum(int(run['scenario_count']) for run in runs)} "
        f"scenarios) with parameters p={args.population}, g={args.generations}, "
        f"suite={args.suite_size}. Outputs: {out_dir}"
    )


if __name__ == "__main__":
    main()
