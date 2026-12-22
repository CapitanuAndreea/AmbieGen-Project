# Robot Case Study: Quick Start

This folder contains the project-owned automation, evaluation, analysis, and
demonstration scripts for the warehouse-robot case study. The original
AmbieGen framework remains in the repository's `ambiegen/` package.

See the full methodology, measured results, limitations, and bibliography in
[`docs/robot/CASE_STUDY.md`](../../docs/robot/CASE_STUDY.md).

## Run and evaluate

From the repository root, using the existing Python 3.10 virtual environment:

```powershell
python case_studies/robot/run_experiment.py --profile short --algorithm nsga2 --seed 42
python case_studies/robot/evaluate_scenarios.py
python case_studies/robot/analyze_results.py --population 30 --generations 30 --suite-size 10
```

The 60-run final campaign (10 seeds per algorithm/profile) has been executed.
To reproduce or resume campaigns with the defaults of population 30,
generations 30, and suite size 10:

```powershell
python case_studies/robot/run_all_experiments.py --dry-run
python case_studies/robot/run_all_experiments.py --resume
```

`--pilot` runs only the small short-profile NSGA-II pilot. Do not start a
campaign without estimating its runtime first. Existing experiment directories
are protected against overwriting.

## Presentation demo

List saved scenarios and animate one by its 1-based list index:

```powershell
python case_studies/robot/demo.py --list
python case_studies/robot/demo.py --select 1
```

Alternatively, choose an experiment directory, run, and scenario explicitly:

```powershell
python case_studies/robot/demo.py --experiment results/robot/short/nsga2/seed_42_p20_g10_t5 --run run0 --scenario 0
```

The animation replays the generated map using the original grid A* planner. It
is not a physical-robot simulation.