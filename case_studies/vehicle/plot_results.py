import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt
import numpy as np

from run_experiment import ALGORITHMS, PROFILES, ROOT

RESULTS = ROOT / "results" / "vehicle"
NAMES = {"random": "Random Search", "ga": "GA", "nsga2": "NSGA-II"}
COLORS = {"random": "#4C72B0", "ga": "#F28E2B", "nsga2": "#59A14F"}


def load_runs(profile, algorithm, suffix):
    """Return the stats of every completed run (one per seed)."""
    runs = []
    for run_dir in sorted((RESULTS / profile / algorithm).glob(f"seed_*_{suffix}")):
        meta = json.loads((run_dir / "experiment.json").read_text(encoding="utf-8"))
        if meta["status"] != "completed":
            continue
        stats = json.loads(next(run_dir.glob("*_stats_*/*-stats.json")).read_text(encoding="utf-8"))
        conv = json.loads(next(run_dir.glob("*_stats_*/*-conv.json")).read_text(encoding="utf-8"))
        fitness = stats["run0"]["fitness"]  # deviation of each test in the suite
        runs.append({
            "fitness": fitness,
            "mean": float(np.mean(fitness)),
            "fail_pct": 100 * sum(f >= meta["critical_deviation"] for f in fitness) / len(fitness),
            "novelty": stats["run0"]["novelty"],  # diversity of the suite (0..1)
            "convergence": conv["run0"],          # {evaluations: best deviation}
            "seconds": meta["elapsed_seconds"],
        })
    return runs


def boxplot(data, ylabel, path):
    fig, axes = plt.subplots(1, len(PROFILES), figsize=(6.6, 2.9), sharey=True)
    for ax, profile in zip(axes, PROFILES):
        box = ax.boxplot([data[profile][a] for a in ALGORITHMS], patch_artist=True, showmeans=True,
                         tick_labels=[NAMES[a] for a in ALGORITHMS])
        for patch, algorithm in zip(box["boxes"], ALGORITHMS):
            patch.set_facecolor(COLORS[algorithm])
            patch.set_alpha(0.7)
        ax.set_title(f"Profil {profile}", fontsize=11)
        ax.yaxis.grid(True, alpha=0.5)
    axes[0].set_ylabel(ylabel)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--generations", type=int, default=10)
    parser.add_argument("--suite-size", type=int, default=5)
    args = parser.parse_args()
    suffix = f"p{args.population}_g{args.generations}_t{args.suite_size}"

    out_dir = RESULTS / "summary"
    out_dir.mkdir(parents=True, exist_ok=True)

    mean_dev = {p: {} for p in PROFILES}
    fail_pct = {p: {} for p in PROFILES}
    novelty = {p: {} for p in PROFILES}
    total_tests = total_fail = 0
    lines = ["| Profile | Algorithm | Runs | Mean deviation | Best deviation | Diversity | FAIL (deviation >= 5) | Time/run (s) |",
             "|---|---|---|---|---|---|---|---|"]
    fig, axes = plt.subplots(1, len(PROFILES), figsize=(6.6, 2.9), sharey=True)

    for ax, profile in zip(axes, PROFILES):
        for algorithm in ALGORITHMS:
            runs = load_runs(profile, algorithm, suffix)
            if not runs:
                raise SystemExit(f"No completed runs for {profile}/{algorithm} with {suffix}.")
            mean_dev[profile][algorithm] = [r["mean"] for r in runs]
            fail_pct[profile][algorithm] = [r["fail_pct"] for r in runs]
            novelty[profile][algorithm] = [r["novelty"] for r in runs]
            n_tests = sum(len(r["fitness"]) for r in runs)
            n_fail = round(sum(r["fail_pct"] * len(r["fitness"]) / 100 for r in runs))
            total_tests += n_tests
            total_fail += n_fail
            lines.append(
                f"| {profile} | {NAMES[algorithm]} | {len(runs)} "
                f"| {np.mean(mean_dev[profile][algorithm]):.2f} "
                f"| {np.mean([max(r['fitness']) for r in runs]):.2f} "
                f"| {np.mean(novelty[profile][algorithm]):.3f} "
                f"| {n_fail}/{n_tests} ({100 * n_fail / n_tests:.0f}%) "
                f"| {np.mean([r['seconds'] for r in runs]):.1f} |")

            # convergence: mean over seeds of the best deviation found so far
            evals = [int(e) for e in runs[0]["convergence"]]
            values = np.array([[r["convergence"][str(e)] for e in evals] for r in runs])
            values = np.maximum.accumulate(values, axis=1)
            ax.plot(evals, values.mean(axis=0), label=NAMES[algorithm], color=COLORS[algorithm], lw=2)
        ax.set_title(f"Profil {profile}", fontsize=11)
        ax.set_xlabel("Evaluations", fontsize=9)
        ax.grid(True, alpha=0.5)
    axes[0].set_ylabel("Best deviation found")
    axes[0].legend()
    fig.tight_layout()
    fig.savefig(out_dir / "convergence.png", dpi=150)
    plt.close(fig)

    boxplot(mean_dev, "Mean deviation of the suite", out_dir / "deviation.png")
    boxplot(fail_pct, "FAIL tests in the suite (%)", out_dir / "fail.png")
    boxplot(novelty, "Test suite diversity", out_dir / "novelty.png")

    header = [f"Budget: population {args.population}, generations {args.generations}, "
              f"test suite size {args.suite_size}",
              f"Total: {total_tests - total_fail}/{total_tests} PASS, {total_fail}/{total_tests} FAIL", ""]
    table = "\n".join(header + lines) + "\n"
    (out_dir / "summary.md").write_text(table, encoding="utf-8")
    print(table)
    print(f"Figures saved in {out_dir}")


if __name__ == "__main__":
    main()
