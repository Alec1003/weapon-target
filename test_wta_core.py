import unittest
import shutil
from pathlib import Path

from wta_core import Algorithm, AlgorithmConfig, ProblemInstance


class TestWtaCore(unittest.TestCase):
    def test_problem_validation_rejects_invalid_kill_prob_shape(self):
        payload = {
            "weapon_counts": [2, 1],
            "target_values": [10, 20, 15],
            "kill_prob": [[0.7, 0.4, 0.6]],
        }
        with self.assertRaises(ValueError):
            ProblemInstance.from_dict(payload)

    def test_target_kill_probability_independent_formula(self):
        problem = ProblemInstance.from_dict(
            {
                "weapon_counts": [5, 5],
                "target_values": [10],
                "kill_prob": [[0.7], [0.5]],
            }
        )
        config = AlgorithmConfig(population_size=10, max_iterations=5, seed=0)
        algo = Algorithm(config=config, problem=problem)
        assignment = [[2], [1]]
        probs = algo.target_kill_probabilities(assignment)
        expected = 1.0 - ((1.0 - 0.7) ** 2) * ((1.0 - 0.5) ** 1)
        self.assertAlmostEqual(probs[0], expected, places=6)

    def test_constraint_validation_reports_overflow(self):
        problem = ProblemInstance.from_dict(
            {
                "weapon_counts": [1, 1],
                "target_values": [10, 20],
                "kill_prob": [[0.8, 0.5], [0.6, 0.9]],
                "max_weapons_per_target": 1,
                "weapon_costs": [7, 9],
                "cost_limit": 10,
            }
        )
        config = AlgorithmConfig(population_size=10, max_iterations=5, seed=1)
        algo = Algorithm(config=config, problem=problem)
        assignment = [[1, 1], [1, 0]]
        violations = algo.constraint_violations(assignment)
        self.assertTrue(any("inventory" in text for text in violations))
        self.assertTrue(any("max_weapons_per_target" in text for text in violations))
        self.assertTrue(any("cost_limit" in text for text in violations))

    def test_run_returns_required_output_fields(self):
        problem = ProblemInstance.from_dict(
            {
                "weapon_counts": [3, 3],
                "target_values": [10, 20, 15],
                "kill_prob": [[0.7, 0.4, 0.6], [0.5, 0.8, 0.3]],
                "max_weapons_per_target": 3,
            }
        )
        config = AlgorithmConfig(population_size=40, max_iterations=30, seed=2)
        algo = Algorithm(config=config, problem=problem)
        result = algo.run(write_results=False)

        required = {
            "best_fitness",
            "best_assignment",
            "assignment",
            "target_kill_probs",
            "total_expected_value",
            "constraints_satisfied",
            "constraint_violations",
            "reports",
            "population_size",
            "iterations",
            "solve_time_sec",
            "seed",
        }
        self.assertTrue(required.issubset(result.keys()))
        self.assertEqual(len(result["assignment"]), 2)
        self.assertEqual(len(result["assignment"][0]), 3)
        self.assertEqual(len(result["target_kill_probs"]), 3)
        self.assertTrue(all(0.0 <= p <= 1.0 for p in result["target_kill_probs"]))

    def test_run_respects_cost_limit(self):
        problem = ProblemInstance.from_dict(
            {
                "weapon_counts": [5, 5],
                "target_values": [30, 25],
                "kill_prob": [[0.6, 0.5], [0.7, 0.3]],
                "weapon_costs": [8, 10],
                "cost_limit": 20,
            }
        )
        config = AlgorithmConfig(population_size=30, max_iterations=20, seed=3)
        algo = Algorithm(config=config, problem=problem)
        result = algo.run(write_results=False)

        cost = algo.total_cost(result["assignment"])
        self.assertLessEqual(cost, 20 + 1e-9)
        self.assertTrue(result["constraints_satisfied"])

    def test_write_results_file(self):
        problem = ProblemInstance.from_dict(
            {
                "weapon_counts": [3, 2],
                "target_values": [10, 20, 15],
                "kill_prob": [[0.7, 0.4, 0.6], [0.5, 0.8, 0.3]],
            }
        )
        config = AlgorithmConfig(population_size=20, max_iterations=10, seed=1)
        tmpdir = Path("results") / "_test_output"
        if tmpdir.exists():
            shutil.rmtree(tmpdir)
        tmpdir.mkdir(parents=True, exist_ok=True)
        try:
            algo = Algorithm(config=config, problem=problem, results_dir=tmpdir)
            result = algo.run(write_results=True)
            self.assertTrue(Path(result["result_file"]).exists())
        finally:
            if tmpdir.exists():
                shutil.rmtree(tmpdir)


if __name__ == "__main__":
    unittest.main()
