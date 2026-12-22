# Warehouse Robot Navigation Case Study

## Motivation and scope

This case study investigates whether search-based test generation can create
challenging obstacle maps for a simplified autonomous warehouse robot. The
robot plans a route from `(1, 1)` to `(38, 38)` on a 40 by 40 grid using the
original AmbieGen A* planner. This is a grid-planning experiment, not evidence
about a physical robot or a high-fidelity simulator.

The original framework and its copyright and MIT license are retained. The
course-project contributions are the short/long obstacle profiles, reproducible
run automation, operational evaluation, run-level analysis, and presentation
demo. The vehicle/LKAS case study is separate and is not modified here.

## AmbieGen architecture

The original framework connects a problem definition, scenario sampler,
solution evaluator, and search operators to Pymoo algorithms. A robot
individual contains obstacle states; `RobotSolution` rebuilds the map and uses
A* to calculate a path. AmbieGen minimizes objective values, so the robot
fitness is the negative path length. The single-objective GA and Random Search
use that objective; NSGA-II additionally uses the framework's novelty
objective, a Jaccard-distance variant over obstacle states.

## System under test and scenarios

The map is a 40 x 40 grid with 1 m resolution, robot radius 0.1 m, start
`(1, 1)`, and goal `(38, 38)`. A scenario is a list of `[type, length,
position]` states: type `0` is horizontal and type `1` vertical. The original
map builder lays these obstacles into the grid; overlaps and clipping are
possible, so nominal obstacle length is not necessarily the final occupied
cell count.

Two profiles vary only the nominal obstacle-length range:

| Profile | Obstacle length parameters |
| --- | ---: |
| short | 5–10 |
| long | 11–15 |

Other environment settings are held constant. The original default
optimization constraint remains 150 m in `config.py`; the experiment runner
sets it in memory to 1 m so positive path lengths are not excluded by that
search constraint. This optimization constraint is separate from the
operational requirement below.

## Research questions and operational oracle

- **RQ1:** Do evolutionary search algorithms generate more difficult
  navigation scenarios than Random Search?
- **RQ2:** Does NSGA-II generate more diverse scenarios than the single-objective
  GA?
- **RQ3:** How does obstacle length influence the difficulty of scenarios?

The study defines a hypothetical operational budget of 100 m. A scenario
passes only if the returned route has both expected endpoints, consists of
valid grid nodes and adjacent transitions, and is no longer than 100 m. The
evaluator distinguishes `WITHIN_BUDGET`, `DISTANCE_EXCEEDED`,
`NO_COMPLETE_PATH`, and `INVALID_GRID_PATH`. A* returns paths in goal-to-start
order; the evaluator normalizes their direction before checking them. Diagonal
corner contacts are reported as diagnostics, not physical collision claims.

## Experimental methodology

The completed campaign used 10 explicit seeds (42–51) for every
profile/algorithm combination: 2 profiles x 3 algorithms x 10 seeds = 60
independent runs. Every run used population 30, 30 generations, and a selected
test-suite size of 10. Pymoo reports a nominal budget of 900 evaluations per
run. The number of A* calls can be higher because the original random sampler
retries map generation until it finds a path; A* calls are not separately
instrumented in this study.

The evaluator replays each saved scenario using the original `Map` and
`AStarPlanner`, then creates per-scenario and per-run CSV files. Algorithm
comparisons use one aggregate per independent run, not the ten scenarios
within a suite as ten independent experiments. Pilot runs with population 20,
10 generations, and suite size 5 are kept separate from the final analysis.
Legacy runs are not included.

## Results

The table summarizes the 10 independent runs in each cell. Mean path length,
diversity, and violation rate are calculated at run level and then averaged
across the 10 runs. The violation percentage is the mean within-run proportion
of selected scenarios that fail the 100 m requirement.

| Profile | Algorithm | Mean run path length (m) | Mean diversity | Mean violations |
| --- | --- | ---: | ---: | ---: |
| short | Random Search | 60.69 | 0.978 | 0% |
| short | GA | 105.92 | 0.485 | 61% |
| short | NSGA-II | 75.74 | 0.871 | 4% |
| long | Random Search | 84.72 | 0.975 | 14% |
| long | GA | 152.86 | 0.474 | 100% |
| long | NSGA-II | 103.14 | 0.878 | 54% |

These are descriptive results, not formal significance tests. For these
parameters, GA and NSGA-II produced longer paths than Random Search, but
violation rates also show the operational trade-off: the GA's long-profile
suite exceeded the budget in every selected scenario. NSGA-II diversity was
higher than GA diversity in both profiles; Random Search had the highest
reported diversity in this experiment. Moving from short to long obstacle
lengths increased mean path lengths and violation rates for all three
algorithms. The findings do not establish that one algorithm is generally
superior.

The mean execution times per run were 2.74 min (short Random Search), 1.50 min
(short GA), 1.47 min (short NSGA-II), 13.68 min (long Random Search), 2.12 min
(long GA), and 2.12 min (long NSGA-II). The unusually slow long-profile
Random Search is consistent with the original sampler's path-found retry
loop, but retry counts were not measured.

## Reproduction and outputs

Run commands from the repository root with the configured `.venv`:

```powershell
python case_studies/robot/run_all_experiments.py --dry-run
python case_studies/robot/run_all_experiments.py --resume
python case_studies/robot/evaluate_scenarios.py
python case_studies/robot/analyze_results.py --population 30 --generations 30 --suite-size 10
python case_studies/robot/demo.py --list
python case_studies/robot/demo.py --select 1
```

The completed run data is stored under `results/robot/<profile>/<algorithm>/`.
Evaluation CSV files are written to `results/robot/`; analysis CSV files and
publication-resolution PNG plots are written under
`results/robot/analysis/p30_g30_t10/`. Raw experimental output and generated
figures are excluded from Git by the project ignore rules.

## Limitations and threats to validity

- The model is a simplified grid map and A* planner. It does not model robot
  dynamics, sensing, control, continuous geometry, or physical collisions.
- The 100 m budget is an academic operational oracle, not a commercial
  specification.
- Obstacles may overlap or be clipped by the original map builder. Occupancy
  is measured from the resulting interior grid cells.
- Diagonal corner contacts are only a grid-level diagnostic. They do not prove
  that a physical robot collides.
- Random sampling may retry an unbounded number of times until a traversable
  path is found. The campaign exposes this as high run-time variability.
- A fixed set of 10 seeds provides replication but limited statistical power.
  The reported comparisons are descriptive; no significance tests or
  generalization beyond these settings are claimed.
- Selected scenarios in one test suite are correlated outputs from one run;
  run-level statistics are used to avoid treating them as independent runs.

## Bibliography

1. D. Humeniuk, F. Khomh, and G. Antoniol, “AmbieGen: A search-based framework
   for autonomous systems testing,” *Science of Computer Programming*, vol.
   230, 2023. [Original repository](https://github.com/swat-lab-optimization/AmbieGen-tool).
2. AmbieGen paper record: [arXiv:2301.01234](https://arxiv.org/abs/2301.01234).
3. Pymoo, “Multi-objective Optimization in Python,”
   [pymoo.org](https://pymoo.org/).
