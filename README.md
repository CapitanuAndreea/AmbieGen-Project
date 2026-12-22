# Automatic Search-Based Test Case Generation for Autonomous Systems

Course Project — Testing Software Systems

## Overview

This project explores AmbieGen, a search-based framework
for automatic test scenario generation for autonomous systems.

## Acknowledgments

This academic project is based on the open-source framework
AmbieGen, developed by Dmytro Humeniuk, Foutse Khomh,
and Giuliano Antoniol.

Original repository:
https://github.com/swat-lab-optimization/AmbieGen-tool

Original paper:
https://arxiv.org/abs/2301.01234

Our contributions focus on custom case studies, experimental
automation, scenario evaluation, and analysis of results.

This project retains the original MIT License.

## Case Studies

1. Autonomous Warehouse Robot Navigation
2. Autonomous Vehicle Lane Keeping Assist System (LKAS)

## Technologies

- Python 3.10
- AmbieGen
- Pymoo
- NumPy
- Pandas
- Matplotlib
- Shapely

## Installation

Create a virtual environment:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Verify the installation:

```powershell
python optimize.py --help
```

## Robot Case Study

The project-owned robot case study compares Random Search, GA, and NSGA-II on
short and long obstacle profiles. Its 60-run campaign and result interpretation
are documented in [docs/robot/CASE_STUDY.md](docs/robot/CASE_STUDY.md).

Evaluate and analyze the generated experiments:

```powershell
python case_studies/robot/evaluate_scenarios.py
python case_studies/robot/analyze_results.py --population 30 --generations 30 --suite-size 10
```

For the saved-scenario animation and reproduction commands, see
[case_studies/robot/README.md](case_studies/robot/README.md). Campaign results
remain in ignored `results/robot/` directories and are not committed.

## Vehicle Case Study

See `case_studies/vehicle/README.md`.

## References

- https://github.com/swat-lab-optimization/AmbieGen-tool
- https://arxiv.org/abs/2301.01234

The original AmbieGen documentation is available in
README_AMBIEGEN.md.

The original framework is distributed under the MIT License.
