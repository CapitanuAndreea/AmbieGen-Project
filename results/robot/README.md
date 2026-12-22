# Robot Experiment Results

This directory contains generated output for the warehouse-robot case study.
Raw experiment directories and generated figures are intentionally excluded
from Git; preserve them locally unless they have been backed up.

## Layout

- `<profile>/<algorithm>/<run>/` contains `experiment.json`, the run log,
  generated scenarios, statistics, convergence data, and scenario images.
- `scenario_evaluation.csv` contains one row per replayed scenario.
- `experiment_summary.csv` contains one row per evaluated experiment.
- `analysis/p<population>_g<generations>_t<suite-size>/` contains one row per
  independent run, algorithm/profile summaries, and comparison plots. Analysis
  filters by parameters, so pilot runs are not mixed with the final campaign.

## Regenerate evaluation and analysis

From the repository root, using the existing Python environment:

```powershell
python case_studies/robot/evaluate_scenarios.py
python case_studies/robot/analyze_results.py --population 30 --generations 30 --suite-size 10
```

The final campaign used 10 seeds (42–51) per profile/algorithm combination,
population 30, 30 generations, and suite size 10. Run generation can take
hours, especially for the long-profile Random Search, because the original
sampler retries until it finds a navigable map. Estimate runtime before
starting another campaign.