from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class ProblemInstance:
    weapon_counts: List[int]
    target_values: List[float]
    kill_prob: List[List[float]]
    max_weapons_per_target: Optional[int] = None
    weapon_costs: Optional[List[float]] = None
    cost_limit: Optional[float] = None

    @property
    def m(self) -> int:
        return len(self.weapon_counts)

    @property
    def n(self) -> int:
        return len(self.target_values)

    def to_dict(self) -> Dict[str, object]:
        data: Dict[str, object] = {
            "weapon_counts": list(self.weapon_counts),
            "target_values": list(self.target_values),
            "kill_prob": [list(row) for row in self.kill_prob],
        }
        if self.max_weapons_per_target is not None:
            data["max_weapons_per_target"] = self.max_weapons_per_target
        if self.weapon_costs is not None:
            data["weapon_costs"] = list(self.weapon_costs)
        if self.cost_limit is not None:
            data["cost_limit"] = self.cost_limit
        return data

    @classmethod
    def from_dict(cls, payload: Dict[str, object]) -> "ProblemInstance":
        if not isinstance(payload, dict):
            raise ValueError("problem must be a JSON object")

        if "weapon_counts" not in payload:
            raise ValueError("missing required field: weapon_counts")
        if "target_values" not in payload:
            raise ValueError("missing required field: target_values")
        if "kill_prob" not in payload:
            raise ValueError("missing required field: kill_prob")

        weapon_counts_raw = payload["weapon_counts"]
        target_values_raw = payload["target_values"]
        kill_prob_raw = payload["kill_prob"]

        if not isinstance(weapon_counts_raw, list) or not weapon_counts_raw:
            raise ValueError("weapon_counts must be a non-empty array")
        if not isinstance(target_values_raw, list) or not target_values_raw:
            raise ValueError("target_values must be a non-empty array")
        if not isinstance(kill_prob_raw, list) or not kill_prob_raw:
            raise ValueError("kill_prob must be a non-empty 2D array")

        weapon_counts = [int(v) for v in weapon_counts_raw]
        if any(v < 0 for v in weapon_counts):
            raise ValueError("weapon_counts must contain non-negative integers")

        target_values = [float(v) for v in target_values_raw]
        if any(v < 0 for v in target_values):
            raise ValueError("target_values must contain non-negative numbers")

        m = len(weapon_counts)
        n = len(target_values)

        if len(kill_prob_raw) != m:
            raise ValueError("kill_prob row count must equal len(weapon_counts)")

        kill_prob: List[List[float]] = []
        for row in kill_prob_raw:
            if not isinstance(row, list) or len(row) != n:
                raise ValueError(
                    "each kill_prob row must be an array with len(target_values) elements"
                )
            converted = [float(v) for v in row]
            if any(v < 0.0 or v > 1.0 for v in converted):
                raise ValueError("kill_prob values must be between 0 and 1")
            kill_prob.append(converted)

        max_weapons_per_target_raw = payload.get("max_weapons_per_target")
        max_weapons_per_target: Optional[int] = None
        if max_weapons_per_target_raw is not None:
            max_weapons_per_target = int(max_weapons_per_target_raw)
            if max_weapons_per_target < 0:
                raise ValueError("max_weapons_per_target must be >= 0")

        weapon_costs_raw = payload.get("weapon_costs")
        weapon_costs: Optional[List[float]] = None
        if weapon_costs_raw is not None:
            if not isinstance(weapon_costs_raw, list) or len(weapon_costs_raw) != m:
                raise ValueError(
                    "weapon_costs must be an array with len(weapon_counts) elements"
                )
            weapon_costs = [float(v) for v in weapon_costs_raw]
            if any(v < 0 for v in weapon_costs):
                raise ValueError("weapon_costs must contain non-negative values")

        cost_limit_raw = payload.get("cost_limit")
        cost_limit: Optional[float] = None
        if cost_limit_raw is not None:
            cost_limit = float(cost_limit_raw)
            if cost_limit < 0:
                raise ValueError("cost_limit must be >= 0")
            if weapon_costs is None:
                raise ValueError("weapon_costs is required when cost_limit is provided")

        return cls(
            weapon_counts=weapon_counts,
            target_values=target_values,
            kill_prob=kill_prob,
            max_weapons_per_target=max_weapons_per_target,
            weapon_costs=weapon_costs,
            cost_limit=cost_limit,
        )


@dataclass
class AlgorithmConfig:
    population_size: int = 250
    max_iterations: int = 20
    tournament_size: float = 0.05
    selection_probability: float = 0.5
    selection_size: float = 0.2
    mutation_probability: float = 0.5
    mutation_method: str = "swap"
    seed: int = 0

    @classmethod
    def from_dict(cls, payload: Optional[Dict[str, object]] = None) -> "AlgorithmConfig":
        payload = payload or {}
        return cls(
            population_size=int(payload.get("population_size", 250)),
            max_iterations=int(payload.get("max_iterations", 20)),
            tournament_size=float(payload.get("tournament_size", 0.05)),
            selection_probability=float(payload.get("selection_probability", 0.5)),
            selection_size=float(payload.get("selection_size", 0.2)),
            mutation_probability=float(payload.get("mutation_probability", 0.5)),
            mutation_method=str(payload.get("mutation_method", "swap")),
            seed=int(payload.get("seed", 0)),
        )


def load_legacy_problem(instance_file: str) -> ProblemInstance:
    with open(instance_file, encoding="utf-8") as file:
        n = int(file.readline())

        values: List[float] = []
        for _ in range(n):
            values.append(float(file.readline()))

        target_weapon_probabilities: List[List[float]] = []
        for _ in range(n):
            row: List[float] = []
            for _ in range(n):
                row.append(float(file.readline()))
            target_weapon_probabilities.append(row)

    # Legacy files are target-major (target x weapon). Convert to weapon-major (weapon x target).
    kill_prob = [
        [target_weapon_probabilities[target][weapon] for target in range(n)]
        for weapon in range(n)
    ]
    return ProblemInstance(
        weapon_counts=[1 for _ in range(n)],
        target_values=values,
        kill_prob=kill_prob,
    )


class Algorithm:
    def __init__(
        self,
        config: AlgorithmConfig,
        problem: ProblemInstance,
        results_dir: str | Path = "results",
    ) -> None:
        self.config = config
        self.problem = problem
        self.results_dir = Path(results_dir)
        random.seed(self.config.seed)

    def _clone_assignment(self, assignment: List[List[int]]) -> List[List[int]]:
        return [list(row) for row in assignment]

    def _empty_assignment(self) -> List[List[int]]:
        return [[0 for _ in range(self.problem.n)] for _ in range(self.problem.m)]

    def _target_total(self, assignment: List[List[int]], target_index: int) -> int:
        return sum(assignment[weapon_index][target_index] for weapon_index in range(self.problem.m))

    def total_cost(self, assignment: List[List[int]]) -> float:
        if self.problem.weapon_costs is None:
            return 0.0
        total = 0.0
        for weapon_index in range(self.problem.m):
            unit_cost = self.problem.weapon_costs[weapon_index]
            total += unit_cost * sum(assignment[weapon_index])
        return total

    def target_kill_probabilities(self, assignment: List[List[int]]) -> List[float]:
        probabilities: List[float] = []
        for target_index in range(self.problem.n):
            survival_probability = 1.0
            for weapon_index in range(self.problem.m):
                p_ij = self.problem.kill_prob[weapon_index][target_index]
                shots = assignment[weapon_index][target_index]
                if shots > 0:
                    survival_probability *= (1.0 - p_ij) ** shots
            probabilities.append(1.0 - survival_probability)
        return probabilities

    def total_expected_value(self, assignment: List[List[int]]) -> float:
        target_probs = self.target_kill_probabilities(assignment)
        return sum(
            self.problem.target_values[target_index] * target_probs[target_index]
            for target_index in range(self.problem.n)
        )

    def constraint_violations(self, assignment: List[List[int]]) -> List[str]:
        violations: List[str] = []

        for weapon_index, available in enumerate(self.problem.weapon_counts):
            assigned = sum(assignment[weapon_index])
            if assigned > available:
                violations.append(
                    f"inventory violation: weapon {weapon_index} assigned {assigned} > {available}"
                )

        cap = self.problem.max_weapons_per_target
        if cap is not None:
            for target_index in range(self.problem.n):
                assigned = self._target_total(assignment, target_index)
                if assigned > cap:
                    violations.append(
                        "max_weapons_per_target violation: "
                        f"target {target_index} assigned {assigned} > {cap}"
                    )

        if self.problem.cost_limit is not None and self.problem.weapon_costs is not None:
            total = self.total_cost(assignment)
            if total > self.problem.cost_limit + 1e-9:
                violations.append(
                    f"cost_limit violation: total cost {total:.6f} > {self.problem.cost_limit:.6f}"
                )

        return violations

    def constraint_penalty(self, assignment: List[List[int]]) -> float:
        penalty = 0.0
        scale = max(1.0, sum(self.problem.target_values))

        for weapon_index, available in enumerate(self.problem.weapon_counts):
            assigned = sum(assignment[weapon_index])
            overflow = max(0, assigned - available)
            penalty += overflow * scale

        cap = self.problem.max_weapons_per_target
        if cap is not None:
            for target_index in range(self.problem.n):
                assigned = self._target_total(assignment, target_index)
                overflow = max(0, assigned - cap)
                penalty += overflow * scale

        if self.problem.cost_limit is not None and self.problem.weapon_costs is not None:
            total = self.total_cost(assignment)
            penalty += max(0.0, total - self.problem.cost_limit)

        return penalty

    def evaluate_assignment(self, assignment: List[List[int]]) -> Dict[str, object]:
        target_probs = self.target_kill_probabilities(assignment)
        total_value = sum(
            self.problem.target_values[target_index] * target_probs[target_index]
            for target_index in range(self.problem.n)
        )
        violations = self.constraint_violations(assignment)
        penalty = self.constraint_penalty(assignment)
        return {
            "target_kill_probs": target_probs,
            "total_expected_value": total_value,
            "constraints_satisfied": len(violations) == 0,
            "constraint_violations": violations,
            "fitness": total_value - penalty,
        }

    def repair_assignment(self, assignment: List[List[int]]) -> List[List[int]]:
        repaired = self._clone_assignment(assignment)

        for weapon_index in range(self.problem.m):
            for target_index in range(self.problem.n):
                value = int(repaired[weapon_index][target_index])
                repaired[weapon_index][target_index] = max(0, value)

        for weapon_index, limit in enumerate(self.problem.weapon_counts):
            while sum(repaired[weapon_index]) > limit:
                positive_targets = [
                    target_index
                    for target_index, count in enumerate(repaired[weapon_index])
                    if count > 0
                ]
                if not positive_targets:
                    break
                target_index = random.choice(positive_targets)
                repaired[weapon_index][target_index] -= 1

        cap = self.problem.max_weapons_per_target
        if cap is not None:
            for target_index in range(self.problem.n):
                while self._target_total(repaired, target_index) > cap:
                    positive_weapons = [
                        weapon_index
                        for weapon_index in range(self.problem.m)
                        if repaired[weapon_index][target_index] > 0
                    ]
                    if not positive_weapons:
                        break
                    weapon_index = random.choice(positive_weapons)
                    repaired[weapon_index][target_index] -= 1

        if self.problem.cost_limit is not None and self.problem.weapon_costs is not None:
            while self.total_cost(repaired) > self.problem.cost_limit + 1e-9:
                candidates = [
                    (weapon_index, target_index, self.problem.weapon_costs[weapon_index])
                    for weapon_index in range(self.problem.m)
                    for target_index in range(self.problem.n)
                    if repaired[weapon_index][target_index] > 0
                ]
                if not candidates:
                    break
                max_cost = max(item[2] for item in candidates)
                expensive = [item for item in candidates if item[2] == max_cost]
                weapon_index, target_index, _ = random.choice(expensive)
                repaired[weapon_index][target_index] -= 1

        return repaired

    def fitness(self, assignment: List[List[int]]) -> float:
        evaluation = self.evaluate_assignment(assignment)
        return float(evaluation["fitness"])

    def generate_initial_population(self) -> List[List[List[int]]]:
        population: List[List[List[int]]] = []
        cap = self.problem.max_weapons_per_target

        for _ in range(self.config.population_size):
            assignment = self._empty_assignment()
            for weapon_index, available in enumerate(self.problem.weapon_counts):
                to_allocate = random.randint(0, available)
                for _ in range(to_allocate):
                    candidates = list(range(self.problem.n))
                    if cap is not None:
                        candidates = [
                            target_index
                            for target_index in candidates
                            if self._target_total(assignment, target_index) < cap
                        ]
                    if not candidates:
                        break
                    target_index = random.choice(candidates)
                    assignment[weapon_index][target_index] += 1

            assignment = self.repair_assignment(assignment)
            population.append(assignment)

        return population

    def select_best_individuals(
        self, population: List[List[List[int]]]
    ) -> List[List[List[int]]]:
        tournament_size = int(math.ceil(self.config.tournament_size * len(population)))
        tournament_size = max(1, tournament_size)

        selected: List[List[List[int]]] = []
        target_size = int(self.config.selection_size * len(population))
        target_size = max(2, target_size)

        while len(selected) < target_size:
            competitors = random.sample(population, tournament_size)
            competitors.sort(key=lambda a: self.fitness(a), reverse=True)
            for competitor in competitors:
                if random.random() < self.config.selection_probability:
                    selected.append(self._clone_assignment(competitor))
                    break
            else:
                selected.append(self._clone_assignment(competitors[0]))

        return selected

    def crossover(self, individuals: List[List[List[int]]]) -> List[List[List[int]]]:
        population: List[List[List[int]]] = []
        if not individuals:
            return population

        for _ in range(self.config.population_size):
            if len(individuals) == 1:
                father = mother = individuals[0]
            else:
                father, mother = random.sample(individuals, 2)

            child = self._empty_assignment()
            for weapon_index in range(self.problem.m):
                point = random.randint(0, self.problem.n)
                child[weapon_index] = (
                    father[weapon_index][:point] + mother[weapon_index][point:]
                )
            population.append(self.repair_assignment(child))

        return population

    def _mutate_random(self, assignment: List[List[int]]) -> None:
        weapon_index = random.randint(0, self.problem.m - 1)
        row_total = sum(assignment[weapon_index])

        actions: List[str] = []
        if row_total < self.problem.weapon_counts[weapon_index]:
            actions.append("add")
        if row_total > 0:
            actions.append("remove")
            actions.append("move")

        if not actions:
            return

        action = random.choice(actions)
        if action == "add":
            candidates = list(range(self.problem.n))
            cap = self.problem.max_weapons_per_target
            if cap is not None:
                candidates = [
                    target_index
                    for target_index in candidates
                    if self._target_total(assignment, target_index) < cap
                ]
            if not candidates:
                return
            target_index = random.choice(candidates)
            assignment[weapon_index][target_index] += 1
        elif action == "remove":
            positive_targets = [
                target_index
                for target_index in range(self.problem.n)
                if assignment[weapon_index][target_index] > 0
            ]
            if not positive_targets:
                return
            target_index = random.choice(positive_targets)
            assignment[weapon_index][target_index] -= 1
        else:
            sources = [
                target_index
                for target_index in range(self.problem.n)
                if assignment[weapon_index][target_index] > 0
            ]
            if not sources:
                return
            source = random.choice(sources)
            destinations = [
                target_index for target_index in range(self.problem.n) if target_index != source
            ]
            cap = self.problem.max_weapons_per_target
            if cap is not None:
                destinations = [
                    target_index
                    for target_index in destinations
                    if self._target_total(assignment, target_index) < cap
                ]
            if not destinations:
                return
            destination = random.choice(destinations)
            assignment[weapon_index][source] -= 1
            assignment[weapon_index][destination] += 1

    def _mutate_swap(self, assignment: List[List[int]]) -> None:
        if self.problem.n <= 1:
            return
        weapon_index = random.randint(0, self.problem.m - 1)
        a = random.randint(0, self.problem.n - 1)
        b = random.randint(0, self.problem.n - 1)
        assignment[weapon_index][a], assignment[weapon_index][b] = (
            assignment[weapon_index][b],
            assignment[weapon_index][a],
        )

    def mutate(self, population: List[List[List[int]]]) -> List[List[List[int]]]:
        mutated_population: List[List[List[int]]] = []
        for individual in population:
            mutated_individual = self._clone_assignment(individual)
            if random.random() <= self.config.mutation_probability:
                if self.config.mutation_method == "random":
                    self._mutate_random(mutated_individual)
                elif self.config.mutation_method == "swap":
                    self._mutate_swap(mutated_individual)
                else:
                    raise ValueError("mutation_method must be 'swap' or 'random'")
                mutated_individual = self.repair_assignment(mutated_individual)

            mutated_population.append(mutated_individual)

        return mutated_population

    def report(self, iteration: int, population: List[List[List[int]]]) -> str:
        fitnesses = [self.fitness(assignment) for assignment in population]
        std = statistics.stdev(fitnesses) if len(fitnesses) > 1 else 0.0
        return "gen: {}, avg: {}, std: {}, max: {}, min: {}".format(
            iteration,
            statistics.mean(fitnesses),
            std,
            max(fitnesses),
            min(fitnesses),
        )

    def _result_filename(self) -> str:
        payload = json.dumps(
            {"config": asdict(self.config), "problem": self.problem.to_dict()},
            sort_keys=True,
            ensure_ascii=False,
        )
        digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]
        return (
            f"json-m{self.problem.m}-n{self.problem.n}-pop{self.config.population_size}"
            f"-iter{self.config.max_iterations}-seed{self.config.seed}-{digest}.txt"
        )

    def write_results(
        self,
        reports: List[str],
        population: List[List[List[int]]],
        result: Dict[str, object],
    ) -> str:
        self.results_dir.mkdir(parents=True, exist_ok=True)
        result_path = self.results_dir / self._result_filename()

        final_population = sorted(
            [(self.fitness(assignment), assignment) for assignment in population],
            reverse=True,
        )

        with open(result_path, "w", encoding="utf-8") as file:
            file.write(str(result["best_fitness"]))
            file.write("\n\n")

            file.write(json.dumps({"config": asdict(self.config)}, ensure_ascii=False))
            file.write("\n")
            file.write(json.dumps({"problem": self.problem.to_dict()}, ensure_ascii=False))
            file.write("\n\n")

            file.write("\n".join(reports))
            file.write("\n\n")

            file.write(
                json.dumps(
                    {
                        "best": {
                            "assignment": result["assignment"],
                            "total_expected_value": result["total_expected_value"],
                            "target_kill_probs": result["target_kill_probs"],
                            "constraints_satisfied": result["constraints_satisfied"],
                            "constraint_violations": result["constraint_violations"],
                        }
                    },
                    ensure_ascii=False,
                )
            )
            file.write("\n\n")

            for score, assignment in final_population:
                file.write(json.dumps({"fitness": score, "assignment": assignment}))
                file.write("\n")

        return str(result_path)

    def run(self, write_results: bool = True) -> Dict[str, object]:
        started = time.perf_counter()

        population = self.generate_initial_population()
        iteration = 0
        reports: List[str] = []

        step = max(1, self.config.max_iterations // 10)
        while iteration < self.config.max_iterations:
            reports.append(self.report(iteration, population))
            for _ in range(step):
                if iteration >= self.config.max_iterations:
                    break
                best_individuals = self.select_best_individuals(population)
                population = self.crossover(best_individuals)
                population = self.mutate(population)
                iteration += 1

        reports.append(self.report(iteration, population))

        final_population = sorted(
            [(self.fitness(assignment), assignment) for assignment in population],
            reverse=True,
        )
        best_fitness, best_assignment = final_population[0]
        evaluation = self.evaluate_assignment(best_assignment)

        result: Dict[str, object] = {
            "best_fitness": best_fitness,
            "best_assignment": best_assignment,
            "assignment": best_assignment,
            "target_kill_probs": evaluation["target_kill_probs"],
            "total_expected_value": evaluation["total_expected_value"],
            "constraints_satisfied": evaluation["constraints_satisfied"],
            "constraint_violations": evaluation["constraint_violations"],
            "reports": reports,
            "population_size": len(population),
            "iterations": iteration,
            "seed": self.config.seed,
            "solve_time_sec": time.perf_counter() - started,
        }

        if write_results:
            result["result_file"] = self.write_results(reports, population, result)

        return result


def summarize_results(results_dir: str | Path, instance: int) -> Dict[str, float]:
    if instance <= 4:
        max_iterations = 20
    elif instance <= 8:
        max_iterations = 125
    else:
        max_iterations = 200

    results_path = Path(results_dir)
    solutions = []
    for result_file in results_path.glob("*.txt"):
        params: Dict[str, str] = {}
        for pair in result_file.stem.split("-"):
            if "=" not in pair:
                continue
            key, value = pair.split("=", 1)
            params[key] = value

        if (
            params.get("max_iterations") == str(max_iterations)
            and params.get("instance_file", "").endswith(f"data_WTA{instance}")
            and int(params.get("seed", "999999")) <= 4
            and params.get("population_size") == str(instance * 250)
            and params.get("mutation_probability") == "0.5"
        ):
            with open(result_file, encoding="utf-8") as file:
                solutions.append(-float(file.readline()))

    if not solutions:
        raise ValueError(f"No matching results for instance {instance}")

    std = statistics.stdev(solutions) if len(solutions) > 1 else 0.0
    return {
        "instance": instance,
        "count": len(solutions),
        "mean": statistics.mean(solutions),
        "stdev": std,
        "max": max(solutions),
        "min": min(solutions),
    }
