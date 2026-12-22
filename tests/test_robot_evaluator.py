import sys
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ambiegen.utils.a_star import AStarPlanner
from case_studies.robot.evaluate_scenarios import (
    evaluate_experiment,
    replay_scenario,
    validate_grid_path,
)
from ambiegen.utils.robot_map import Map


class RobotEvaluatorTests(unittest.TestCase):
    def test_accessible_map_passes_under_budget(self):
        result = replay_scenario([], budget_m=100.0)
        self.assertEqual(result["reason"], "WITHIN_BUDGET")
        self.assertEqual(result["verdict"], "PASS")
        self.assertGreater(result["path_length_m"], 0.0)

    def test_blocked_map_has_no_complete_path(self):
        states = [[1, 39, 20] for _ in range(39)]
        result = replay_scenario(states, budget_m=100.0)
        self.assertEqual(result["reason"], "NO_COMPLETE_PATH")
        self.assertEqual(result["verdict"], "FAIL")

    def test_exact_budget_is_pass(self):
        accessible = replay_scenario([], budget_m=1000.0)
        result = replay_scenario([], budget_m=accessible["path_length_m"])
        self.assertEqual(result["reason"], "WITHIN_BUDGET")

    def test_path_over_budget_fails(self):
        route = [(1, 1)]
        for _ in range(4):
            route.extend(
                [(x, 1) for x in range(2, 11)]
                + [(10, y) for y in range(2, 11)]
                + [(x, 10) for x in range(9, 0, -1)]
                + [(1, y) for y in range(9, 1, -1)]
            )
        route.extend((coordinate, coordinate) for coordinate in range(2, 39))
        rx = [point[0] for point in reversed(route)]
        ry = [point[1] for point in reversed(route)]
        with patch.object(AStarPlanner, "planning", return_value=(rx, ry, 0.01)):
            result = replay_scenario([], budget_m=100.0)
        self.assertGreater(result["path_length_m"], 100.0)
        self.assertEqual(result["reason"], "DISTANCE_EXCEEDED")
        self.assertEqual(result["verdict"], "FAIL")

    def test_invalid_grid_path_rejected(self):
        states = []
        map_builder = Map(40)
        map_points = map_builder.get_points_from_states(states)
        points = map_builder.get_points_cords(map_points)
        planner = AStarPlanner(
            [point[0] for point in points],
            [point[1] for point in points],
            1.0,
            0.1,
        )
        invalid_path = [(1, 1), (3, 3), (38, 38)]
        valid, corners = validate_grid_path(invalid_path, planner.obstacle_map)
        self.assertFalse(valid)

    def test_incomplete_experiment_metadata_is_skipped(self):
        with tempfile.TemporaryDirectory() as temporary:
            experiment_dir = Path(temporary) / "incomplete"
            experiment_dir.mkdir()
            metadata = experiment_dir / "experiment.json"
            metadata.write_text(json.dumps({"status": "running"}), encoding="utf-8")
            self.assertEqual(evaluate_experiment(metadata), [])


if __name__ == "__main__":
    unittest.main()
